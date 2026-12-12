"""Cached multi-tier loader: Oracle VW_SALES_DETAIL -> Remote Parquet -> Local Parquet -> Local CSV."""

from __future__ import annotations

import io
import json
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

import pandas as pd
import pyarrow.parquet as pq
import requests

try:
    import streamlit as st
except ImportError:  # Allows importing calculations/loaders when Streamlit is unavailable
    st = None  # type: ignore[assignment]

from dashboard.config import (
    REJECTS_REQUIRED_COLUMNS,
    REMOTE_PARQUET_TIMEOUT_SEC,
    REMOTE_PARQUET_URL_ENV,
    SALES_REQUIRED_COLUMNS,
    SQL_SNAPSHOT_FILES,
    get_dashboard_paths,
)
from src.oracle_loader import get_oracle_connection
from src.utils import load_env

_DASHBOARD_USE_COLS: tuple[str, ...] = (
    "order_id",
    "order_line_no",
    "order_date",
    "year",
    "month",
    "year_month",
    "product_id",
    "product_name",
    "category",
    "sub_category",
    "customer_id",
    "segment",
    "region",
    "country",
    "quantity",
    "unit_price",
    "discount",
    "sales_amount",
    "is_return_flag",
)

_PARQUET_MAGIC = b"PAR1"


class DataSourceError(RuntimeError):
    """Raised when neither Oracle views nor Parquet/CSV fallbacks can be loaded cleanly."""


@dataclass(frozen=True)
class SourceMetadata:
    """Sanitized status metadata describing which verified source backs the dashboard."""

    source_mode: str
    detail_source: str
    is_oracle: bool
    fallback_reason: str | None = None


def _cache_data(**kwargs: Any):
    """Apply @st.cache_data when Streamlit is available, else return the function directly."""
    if st is not None:
        return st.cache_data(**kwargs)
    return lambda func: func


def _clean_text_series(series: pd.Series, default_fill: str | None = None) -> pd.Series:
    """Preserve categorical efficiency while trimming whitespace and substituting missing defaults."""
    if isinstance(series.dtype, pd.CategoricalDtype):
        renamed = series.cat.rename_categories(lambda x: str(x).strip())
        if default_fill is not None and (renamed.isna().any() or "" in renamed.cat.categories or "nan" in renamed.cat.categories):
            renamed = renamed.astype("string").fillna(default_fill).replace({"": default_fill, "nan": default_fill})
        return renamed
    cleaned = series.fillna("").astype(str).str.strip()
    if default_fill is not None:
        cleaned = cleaned.replace({"": default_fill, "nan": default_fill})
    return cleaned


def normalize_sales_schema(df: pd.DataFrame) -> pd.DataFrame:
    """Validate and coerce order-line data to canonical column names and lossless dtypes."""
    if df is None:
        raise DataSourceError("Loaded sales dataset is None.")

    normalized = df.copy()
    normalized.columns = [str(col).strip().lower() for col in normalized.columns]

    # Align Oracle VW_SALES_DETAIL column names with sales_clean.csv / Parquet
    rename_map: dict[str, str] = {}
    if "full_date" in normalized.columns and "order_date" not in normalized.columns:
        rename_map["full_date"] = "order_date"
    if "month_no" in normalized.columns and "month" not in normalized.columns:
        rename_map["month_no"] = "month"
    if rename_map:
        normalized = normalized.rename(columns=rename_map)

    missing_cols = [col for col in SALES_REQUIRED_COLUMNS if col not in normalized.columns]
    if missing_cols:
        raise DataSourceError(f"Sales data missing required columns: {', '.join(missing_cols)}")

    if not pd.api.types.is_datetime64_any_dtype(normalized["order_date"]):
        normalized["order_date"] = pd.to_datetime(normalized["order_date"], errors="coerce")
    if not normalized.empty and normalized["order_date"].isna().all():
        raise DataSourceError("Column 'order_date' could not be parsed into valid dates.")

    for numeric_col in ("year", "month", "quantity", "unit_price", "sales_amount", "is_return_flag"):
        if not pd.api.types.is_numeric_dtype(normalized[numeric_col]):
            normalized[numeric_col] = pd.to_numeric(normalized[numeric_col], errors="coerce")

    if not normalized.empty and normalized["sales_amount"].isna().all():
        raise DataSourceError("Column 'sales_amount' contains no valid numeric values.")

    for text_col, fallback in (
        ("order_id", None),
        ("year_month", None),
        ("product_id", None),
        ("product_name", "Unknown Product"),
        ("category", None),
        ("sub_category", None),
        ("customer_id", "UNKNOWN"),
        ("segment", None),
        ("region", None),
        ("country", None),
    ):
        normalized[text_col] = _clean_text_series(normalized[text_col], default_fill=fallback)

    normalized["is_return_flag"] = normalized["is_return_flag"].fillna(0).astype("int8")
    if normalized["year"].isna().any():
        normalized["year"] = normalized["year"].fillna(normalized["order_date"].dt.year)
    if normalized["month"].isna().any():
        normalized["month"] = normalized["month"].fillna(normalized["order_date"].dt.month)
    return normalized


def _oracle_credentials_configured(root: Path) -> bool:
    """Check whether Oracle connection credentials appear configured in environment."""
    load_env(root=root)
    return bool(os.getenv("ORACLE_PASSWORD", "").strip())


def get_remote_parquet_url(root: Path | None = None) -> str | None:
    """Read optional remote Parquet dataset URL from environment or Streamlit secrets."""
    if root is not None:
        load_env(root=root)
    env_url = os.getenv(REMOTE_PARQUET_URL_ENV, "").strip()
    if env_url:
        return env_url

    if st is not None:
        try:
            secrets = st.secrets
            direct = secrets.get(REMOTE_PARQUET_URL_ENV)
            if isinstance(direct, str) and direct.strip():
                return direct.strip()
            data_sec = secrets.get("data")
            if isinstance(data_sec, dict):
                nested = data_sec.get("parquet_url")
                if isinstance(nested, str) and nested.strip():
                    return nested.strip()
        except Exception:
            return None
    return None


def _sanitize_remote_location(url: str) -> str:
    """Return host + filename without query params, tokens, or credentials."""
    parsed = urlparse(url)
    host = parsed.netloc.split("@")[-1] if parsed.netloc else "remote-host"
    filename = Path(parsed.path).name or "dataset.parquet"
    return f"{host}/{filename}"


def _load_sales_from_oracle(root: Path) -> pd.DataFrame:
    """Query VW_SALES_DETAIL from Oracle SALES_DW using existing thin-mode helper."""
    sql = """
        SELECT order_id, order_line_no, full_date, year, month_no, year_month,
               product_id, product_name, category, sub_category,
               customer_id, segment, region, country,
               quantity, unit_price, discount, sales_amount, is_return_flag
          FROM VW_SALES_DETAIL
    """.strip()
    load_env(root=root)
    with get_oracle_connection(as_system=False) as conn:
        with conn.cursor() as cursor:
            cursor.arraysize = 10000
            cursor.execute(sql)
            cols = [desc[0].lower() for desc in cursor.description]
            rows = cursor.fetchall()
    return normalize_sales_schema(pd.DataFrame(rows, columns=cols))


def _load_sales_from_parquet_bytes(payload: bytes) -> pd.DataFrame:
    """Validate Parquet payload bytes and return normalized DataFrame."""
    if not payload or len(payload) < 12:
        raise DataSourceError("Downloaded remote Parquet payload is empty or truncated.")
    if not (payload.startswith(_PARQUET_MAGIC) and payload.endswith(_PARQUET_MAGIC)):
        raise DataSourceError("Downloaded remote file is not a valid Parquet binary (missing PAR1 header/footer).")

    buf = io.BytesIO(payload)
    schema = pq.read_schema(buf)
    available = set(schema.names)
    selected_cols = [c for c in _DASHBOARD_USE_COLS if c in available]
    buf.seek(0)
    df = pd.read_parquet(buf, columns=selected_cols or None, engine="pyarrow")
    return normalize_sales_schema(df)


def _load_sales_from_remote_parquet(url: str, timeout: int = REMOTE_PARQUET_TIMEOUT_SEC) -> pd.DataFrame:
    """Download, validate, and normalize a remote Parquet dataset securely."""
    parsed = urlparse(url)
    if parsed.scheme not in {"https", "http"} or not parsed.netloc:
        raise DataSourceError("Configured remote Parquet URL must use http:// or https://.")

    response = requests.get(url, timeout=timeout)
    response.raise_for_status()
    return _load_sales_from_parquet_bytes(response.content)


def _load_sales_from_local_parquet(parquet_path: Path) -> pd.DataFrame:
    """Read verified local Parquet dataset with column projection and schema validation."""
    if not parquet_path.exists():
        raise FileNotFoundError(f"Local Parquet not found: {parquet_path}")
    schema = pq.read_schema(parquet_path)
    available = set(schema.names)
    selected_cols = [c for c in _DASHBOARD_USE_COLS if c in available]
    df = pd.read_parquet(parquet_path, columns=selected_cols or None, engine="pyarrow")
    return normalize_sales_schema(df)


def _load_sales_from_csv(clean_path: Path) -> pd.DataFrame:
    """Read verified cleaned CSV with memory-conscious column selection and validation."""
    if not clean_path.exists():
        raise DataSourceError(
            f"Cleaned CSV file not found at {clean_path}. Run 'python -m src.pipeline --stage clean' first."
        )

    dtypes = {
        "order_id": "string",
        "product_id": "string",
        "product_name": "string",
        "category": "string",
        "sub_category": "string",
        "customer_id": "string",
        "segment": "string",
        "region": "string",
        "country": "string",
        "year_month": "string",
    }
    use_set = set(_DASHBOARD_USE_COLS)
    df = pd.read_csv(
        clean_path,
        usecols=lambda c: c in use_set,
        dtype=dtypes,
        low_memory=False,
    )
    return normalize_sales_schema(df)


def _relative_label(path: Path, root: Path) -> str:
    return path.relative_to(root).as_posix() if path.is_relative_to(root) else str(path)


@_cache_data(show_spinner=False, ttl=3600)
def load_sales_dataset(
    root_str: str | None = None,
    prefer_oracle: bool = True,
    prefer_remote: bool = True,
    prefer_parquet: bool = True,
) -> tuple[pd.DataFrame, SourceMetadata]:
    """Load validated sales data: Oracle -> Remote Parquet -> Local Parquet -> Local CSV."""
    root = Path(root_str) if root_str else None
    paths = get_dashboard_paths(root=root)
    notes: list[str] = []

    # 1. Oracle Database (when configured and reachable)
    if prefer_oracle and _oracle_credentials_configured(paths["root"]):
        try:
            oracle_df = _load_sales_from_oracle(paths["root"])
            return (
                oracle_df,
                SourceMetadata(
                    source_mode="Oracle Database (SALES_DW)",
                    detail_source="VW_SALES_DETAIL",
                    is_oracle=True,
                ),
            )
        except Exception as exc:
            notes.append(f"Oracle unavailable ({type(exc).__name__})")
    elif prefer_oracle:
        notes.append("Oracle not configured in environment")

    # 2. Remote Parquet (when configured via env / Streamlit Secrets)
    remote_url = get_remote_parquet_url(paths["root"]) if prefer_remote else None
    if remote_url:
        try:
            remote_df = _load_sales_from_remote_parquet(remote_url)
            return (
                remote_df,
                SourceMetadata(
                    source_mode="Remote Parquet (Cloud Dataset)",
                    detail_source=_sanitize_remote_location(remote_url),
                    is_oracle=False,
                    fallback_reason="; ".join(notes) if notes else None,
                ),
            )
        except Exception as exc:
            notes.append(f"Remote Parquet unavailable ({type(exc).__name__})")

    # 3. Local Parquet (optimized Snappy format)
    parquet_path = paths["clean_parquet"]
    if prefer_parquet and parquet_path.exists():
        try:
            pq_df = _load_sales_from_local_parquet(parquet_path)
            return (
                pq_df,
                SourceMetadata(
                    source_mode="Local Parquet (Optimized Data)",
                    detail_source=_relative_label(parquet_path, paths["root"]),
                    is_oracle=False,
                    fallback_reason="; ".join(notes) if notes else None,
                ),
            )
        except Exception as exc:
            notes.append(f"Local Parquet unreadable ({type(exc).__name__})")

    # 4. Local CSV fallback
    try:
        csv_df = _load_sales_from_csv(paths["clean_csv"])
        return (
            csv_df,
            SourceMetadata(
                source_mode="Local CSV Fallback (Verified Data)",
                detail_source=_relative_label(paths["clean_csv"], paths["root"]),
                is_oracle=False,
                fallback_reason="; ".join(notes) if notes else None,
            ),
        )
    except Exception as csv_exc:
        notes.append(f"Local CSV unavailable ({type(csv_exc).__name__})")
        raise DataSourceError(
            "Unable to load verified sales data from any configured source ("
            + "; ".join(notes)
            + ")."
        ) from csv_exc


@_cache_data(show_spinner=False, ttl=3600)
def load_sql_snapshots(root_str: str | None = None) -> dict[str, pd.DataFrame]:
    """Load Phase 7 CSV snapshots from reports/sql_outputs/ if available."""
    root = Path(root_str) if root_str else None
    paths = get_dashboard_paths(root=root)
    out_dir = paths["sql_outputs_dir"]
    snapshots: dict[str, pd.DataFrame] = {}

    for key, filename in SQL_SNAPSHOT_FILES.items():
        path = out_dir / filename
        if path.exists():
            snapshots[key] = pd.read_csv(path, low_memory=False)
        else:
            snapshots[key] = pd.DataFrame()
    return snapshots


def _read_json_safe(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {}
    with path.open("r", encoding="utf-8") as handle:
        data = json.load(handle)
    return data if isinstance(data, dict) else {}


@_cache_data(show_spinner=False, ttl=3600)
def load_quality_artifacts(root_str: str | None = None) -> dict[str, Any]:
    """Load data quality summaries, quarantine rejects, and reconciliation artifacts."""
    root = Path(root_str) if root_str else None
    paths = get_dashboard_paths(root=root)

    rejects_df = pd.DataFrame()
    if paths["rejects_csv"].exists():
        raw_rejects = pd.read_csv(paths["rejects_csv"], low_memory=False)
        raw_rejects.columns = [str(c).strip().lower() for c in raw_rejects.columns]
        if all(col in raw_rejects.columns for col in REJECTS_REQUIRED_COLUMNS):
            raw_rejects["sales_amount"] = pd.to_numeric(raw_rejects["sales_amount"], errors="coerce").fillna(0.0)
            rejects_df = raw_rejects

    recon_text = ""
    if paths["reconciliation_report"].exists():
        recon_text = paths["reconciliation_report"].read_text(encoding="utf-8")

    return {
        "cleaning_summary": _read_json_safe(paths["cleaning_summary"]),
        "baseline": _read_json_safe(paths["baseline"]),
        "powerbi_values": _read_json_safe(paths["powerbi_values"]),
        "rejects_df": rejects_df,
        "reconciliation_md": recon_text,
    }
