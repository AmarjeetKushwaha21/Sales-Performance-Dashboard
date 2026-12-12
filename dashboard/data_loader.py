"""Cached Oracle-first / CSV-fallback data loaders with schema & dtype validation."""

from __future__ import annotations

import json
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pandas as pd

try:
    import streamlit as st
except ImportError:  # Allows importing calculations/loaders when Streamlit is unavailable
    st = None  # type: ignore[assignment]

from dashboard.config import (
    REJECTS_REQUIRED_COLUMNS,
    SALES_REQUIRED_COLUMNS,
    SQL_SNAPSHOT_FILES,
    get_dashboard_paths,
)
from src.oracle_loader import get_oracle_connection
from src.utils import load_env


class DataSourceError(RuntimeError):
    """Raised when neither Oracle views nor verified fallback CSV files can be loaded."""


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


def normalize_sales_schema(df: pd.DataFrame) -> pd.DataFrame:
    """Validate and coerce order-line data to canonical column names and dtypes."""
    if df is None:
        raise DataSourceError("Loaded sales dataset is None.")

    normalized = df.copy()
    normalized.columns = [str(col).strip().lower() for col in normalized.columns]

    # Align Oracle VW_SALES_DETAIL column names with sales_clean.csv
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

    normalized["order_date"] = pd.to_datetime(normalized["order_date"], errors="coerce")
    if not normalized.empty and normalized["order_date"].isna().all():
        raise DataSourceError("Column 'order_date' could not be parsed into valid dates.")

    for numeric_col in ("year", "month", "quantity", "unit_price", "sales_amount", "is_return_flag"):
        normalized[numeric_col] = pd.to_numeric(normalized[numeric_col], errors="coerce")

    if not normalized.empty and normalized["sales_amount"].isna().all():
        raise DataSourceError("Column 'sales_amount' contains no valid numeric values.")

    for text_col in (
        "order_id",
        "year_month",
        "product_id",
        "product_name",
        "category",
        "sub_category",
        "customer_id",
        "segment",
        "region",
        "country",
    ):
        normalized[text_col] = normalized[text_col].fillna("").astype(str).str.strip()

    normalized["customer_id"] = normalized["customer_id"].replace({"": "UNKNOWN", "nan": "UNKNOWN"})
    normalized["product_name"] = normalized["product_name"].replace({"": "Unknown Product", "nan": "Unknown Product"})
    normalized["is_return_flag"] = normalized["is_return_flag"].fillna(0).astype(int)
    normalized["year"] = normalized["year"].fillna(normalized["order_date"].dt.year).astype("Int64")
    normalized["month"] = normalized["month"].fillna(normalized["order_date"].dt.month).astype("Int64")
    return normalized


def _oracle_credentials_configured(root: Path) -> bool:
    """Check whether Oracle connection credentials appear configured in environment."""
    load_env(root=root)
    return bool(os.getenv("ORACLE_PASSWORD", "").strip())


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


def _load_sales_from_csv(clean_path: Path) -> pd.DataFrame:
    """Read verified cleaned CSV with memory-conscious column selection and validation."""
    if not clean_path.exists():
        raise DataSourceError(
            f"Cleaned CSV file not found at {clean_path}. Run 'python -m src.pipeline --stage clean' first."
        )

    use_cols = [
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
    ]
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
    df = pd.read_csv(
        clean_path,
        usecols=lambda c: c in set(use_cols),
        dtype=dtypes,
        low_memory=False,
    )
    return normalize_sales_schema(df)


@_cache_data(show_spinner=False, ttl=3600)
def load_sales_dataset(
    root_str: str | None = None,
    prefer_oracle: bool = True,
) -> tuple[pd.DataFrame, SourceMetadata]:
    """Load validated order-line sales data from Oracle VW_SALES_DETAIL or CSV fallback."""
    root = Path(root_str) if root_str else None
    paths = get_dashboard_paths(root=root)
    fallback_reason: str | None = None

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
            # Never expose raw connection strings, usernames, or secrets in UI metadata
            fallback_reason = f"Oracle unavailable ({type(exc).__name__}); using verified CSV fallback."
    elif prefer_oracle:
        fallback_reason = "Oracle password not configured in .env; using verified CSV fallback."

    try:
        csv_df = _load_sales_from_csv(paths["clean_csv"])
        return (
            csv_df,
            SourceMetadata(
                source_mode="CSV Fallback (Verified Local Data)",
                detail_source=paths["clean_csv"].relative_to(paths["root"]).as_posix()
                if paths["clean_csv"].is_relative_to(paths["root"])
                else str(paths["clean_csv"]),
                is_oracle=False,
                fallback_reason=fallback_reason,
            ),
        )
    except Exception as csv_exc:
        raise DataSourceError(
            f"Unable to load verified sales data from Oracle or CSV fallback: {csv_exc}"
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
