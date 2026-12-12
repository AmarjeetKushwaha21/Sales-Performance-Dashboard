"""Lossless schema optimization, Parquet export, and CSV-vs-Parquet reconciliation."""

from __future__ import annotations

import argparse
from decimal import Decimal
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq

from dashboard.calculations import (
    compute_kpis,
    compute_monthly_trend,
    compute_product_rankings,
    compute_regional_performance,
)
from dashboard.data_loader import normalize_sales_schema
from src.utils import load_config, resolve_path, setup_logger

logger = setup_logger(__name__)

# Columns whose string values have <= 40 unique entries benefit safely from categorical storage
CATEGORY_COLUMNS = ("year_month", "category", "sub_category", "segment", "region", "country")
STRING_COLUMNS = ("order_id", "product_id", "product_name", "customer_id", "customer_name", "state", "city", "postal_code")
FLOAT64_COLUMNS = ("unit_price", "discount", "sales_amount", "profit")


def _safe_int_cast(series: pd.Series, target_dtype: str) -> pd.Series:
    """Cast a non-null integral numeric series to target_dtype only if 100% lossless."""
    numeric = pd.to_numeric(series, errors="raise")
    if numeric.isna().any():
        raise ValueError(f"Unexpected null values in integer column '{series.name}'.")
    if not np.all(np.equal(np.mod(numeric.to_numpy(dtype=np.float64), 1), 0)):
        raise ValueError(f"Non-integer values detected in '{series.name}'; refusing int downcast.")
    info = np.iinfo(np.dtype(target_dtype))
    if numeric.min() < info.min or numeric.max() > info.max:
        raise ValueError(f"Values in '{series.name}' exceed bounds of {target_dtype}.")
    return numeric.astype(target_dtype)


def optimize_sales_dataframe(df: pd.DataFrame) -> pd.DataFrame:
    """Apply verified lossless dtype optimizations while preserving every column and value."""
    opt = df.copy()

    # Exact string identifiers & all-null descriptive attributes
    for col in STRING_COLUMNS:
        if col in opt.columns:
            opt[col] = opt[col].astype("string")

    # Exact timestamp conversion (preserving original seconds precision)
    parsed_dates = pd.to_datetime(opt["order_date"], format="%Y-%m-%d %H:%M:%S", errors="coerce")
    if parsed_dates.isna().any() and not opt["order_date"].isna().all():
        parsed_dates = pd.to_datetime(opt["order_date"], errors="raise")
    opt["order_date"] = parsed_dates

    # Proven integer bounds -> compact signed integers
    opt["source_row_id"] = _safe_int_cast(opt["source_row_id"], "int32")
    opt["order_line_no"] = _safe_int_cast(opt["order_line_no"], "int16")
    opt["year"] = _safe_int_cast(opt["year"], "int16")
    opt["month"] = _safe_int_cast(opt["month"], "int8")
    opt["quantity"] = _safe_int_cast(opt["quantity"], "int32")
    opt["is_return_flag"] = _safe_int_cast(opt["is_return_flag"], "int8")
    opt["is_outlier_flag"] = _safe_int_cast(opt["is_outlier_flag"], "int8")

    # Retain float64 for monetary precision & all-null profit
    for col in FLOAT64_COLUMNS:
        if col in opt.columns:
            opt[col] = pd.to_numeric(opt[col], errors="raise").astype("float64")

    # Low-cardinality categorical text attributes
    for col in CATEGORY_COLUMNS:
        if col in opt.columns:
            opt[col] = opt[col].astype("string").astype("category")

    return opt


def read_clean_csv_exact(csv_path: Path) -> pd.DataFrame:
    """Read sales_clean.csv preserving exact identifier strings without numeric coercion."""
    return pd.read_csv(
        csv_path,
        dtype={col: "string" for col in STRING_COLUMNS + CATEGORY_COLUMNS},
        low_memory=False,
    )


def export_clean_parquet(csv_path: Path, parquet_path: Path) -> dict[str, Any]:
    """Read cleaned CSV, optimize types losslessly, and write Snappy-compressed Parquet."""
    if not csv_path.exists():
        raise FileNotFoundError(f"Cleaned CSV not found: {csv_path}")

    raw_df = read_clean_csv_exact(csv_path)
    optimized_df = optimize_sales_dataframe(raw_df)

    parquet_path.parent.mkdir(parents=True, exist_ok=True)
    table = pa.Table.from_pandas(optimized_df, preserve_index=False)
    pq.write_table(
        table,
        parquet_path,
        compression="snappy",
        use_dictionary=True,
    )

    csv_bytes = csv_path.stat().st_size
    parquet_bytes = parquet_path.stat().st_size
    saved_bytes = csv_bytes - parquet_bytes
    compression_pct = ((csv_bytes - parquet_bytes) / csv_bytes) * 100.0 if csv_bytes > 0 else 0.0

    return {
        "csv_path": str(csv_path),
        "parquet_path": str(parquet_path),
        "csv_bytes": csv_bytes,
        "parquet_bytes": parquet_bytes,
        "saved_bytes": saved_bytes,
        "compression_pct": round(compression_pct, 2),
        "csv_rows": len(raw_df),
        "parquet_rows": pq.read_metadata(parquet_path).num_rows,
        "csv_mem_mb": round(raw_df.memory_usage(deep=True).sum() / (1024 * 1024), 2),
        "parquet_mem_mb": round(optimized_df.memory_usage(deep=True).sum() / (1024 * 1024), 2),
    }


def validate_csv_vs_parquet(csv_path: Path, parquet_path: Path) -> dict[str, Any]:
    """Perform exhaustive data and business metric reconciliation between CSV and Parquet."""
    csv_raw = read_clean_csv_exact(csv_path)
    pq_raw = pd.read_parquet(parquet_path, engine="pyarrow")

    # 1. Shape & exact column ordering
    assert list(csv_raw.columns) == list(pq_raw.columns), "Column names or order mismatch!"
    assert len(csv_raw) == len(pq_raw), f"Row count mismatch: CSV={len(csv_raw)} vs Parquet={len(pq_raw)}"

    # 2. Per-column null count parity
    null_mismatches: dict[str, tuple[int, int]] = {}
    for col in csv_raw.columns:
        c_nulls = int(csv_raw[col].isna().sum())
        p_nulls = int(pq_raw[col].isna().sum())
        if c_nulls != p_nulls:
            null_mismatches[col] = (c_nulls, p_nulls)
    assert not null_mismatches, f"Null count mismatches: {null_mismatches}"

    # 3. Exact numeric precision & date string parity
    assert np.array_equal(csv_raw["sales_amount"].to_numpy(), pq_raw["sales_amount"].to_numpy()), "sales_amount mismatch"
    assert np.array_equal(csv_raw["unit_price"].to_numpy(), pq_raw["unit_price"].to_numpy()), "unit_price mismatch"
    assert np.array_equal(csv_raw["quantity"].to_numpy(), pq_raw["quantity"].to_numpy()), "quantity mismatch"
    assert np.array_equal(csv_raw["is_return_flag"].to_numpy(), pq_raw["is_return_flag"].to_numpy()), "return flag mismatch"
    assert (
        csv_raw["order_date"].astype(str) == pq_raw["order_date"].dt.strftime("%Y-%m-%d %H:%M:%S")
    ).all(), "order_date timestamp mismatch"
    assert (csv_raw["order_id"].fillna("") == pq_raw["order_id"].astype(str).fillna("")).all(), "order_id mismatch"
    assert (csv_raw["product_id"].fillna("") == pq_raw["product_id"].astype(str).fillna("")).all(), "product_id mismatch"
    assert (csv_raw["customer_id"].fillna("") == pq_raw["customer_id"].astype(str).fillna("")).all(), "customer_id mismatch"

    # 4. Exact business KPI reconciliation via dashboard calculations
    csv_norm = normalize_sales_schema(csv_raw)
    pq_norm = normalize_sales_schema(pq_raw)
    csv_kpi = compute_kpis(csv_norm)
    pq_kpi = compute_kpis(pq_norm)
    assert csv_kpi == pq_kpi, f"KPI mismatch: CSV={csv_kpi} vs Parquet={pq_kpi}"

    # Decimal sum sanity
    csv_dec = sum(Decimal(str(x)) for x in csv_raw["sales_amount"])
    pq_dec = sum(Decimal(str(x)) for x in pq_raw["sales_amount"])
    assert csv_dec == pq_dec, f"Decimal sales sum mismatch: {csv_dec} vs {pq_dec}"

    # Monthly, regional, and top-10 product parity
    csv_m = compute_monthly_trend(csv_norm)
    pq_m = compute_monthly_trend(pq_norm)
    assert list(csv_m["year_month"]) == list(pq_m["year_month"])
    assert np.allclose(csv_m["total_sales"], pq_m["total_sales"], atol=1e-6)

    csv_r = compute_regional_performance(csv_norm)
    pq_r = compute_regional_performance(pq_norm)
    assert list(csv_r["region"]) == list(pq_r["region"])
    assert np.allclose(csv_r["total_sales"], pq_r["total_sales"], atol=1e-6)

    csv_p = compute_product_rankings(csv_norm, top_n=10)
    pq_p = compute_product_rankings(pq_norm, top_n=10)
    assert list(csv_p["by_sales"]["product_id"]) == list(pq_p["by_sales"]["product_id"])
    assert list(csv_p["by_units"]["product_id"]) == list(pq_p["by_units"]["product_id"])

    return {
        "reconciliation_status": "PASS",
        "rows_verified": len(pq_raw),
        "columns_verified": len(pq_raw.columns),
        "kpis": pq_kpi,
        "monthly_months": len(pq_m),
        "regions": len(pq_r),
        "top_10_sales_ids": list(pq_p["by_sales"]["product_id"]),
        "top_10_units_ids": list(pq_p["by_units"]["product_id"]),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Optimize sales_clean.csv to Snappy Parquet and verify.")
    parser.add_argument("--config", default=None, help="Optional path to config.yaml")
    args = parser.parse_args()
    cfg = load_config(args.config)
    paths = cfg.get("paths", {})
    csv_path = resolve_path(paths.get("processed_file", "data/processed/sales_clean.csv"))
    parquet_path = resolve_path(paths.get("processed_parquet_file", "data/processed/sales_clean.parquet"))

    stats = export_clean_parquet(csv_path, parquet_path)
    logger.info("Exported Parquet: %s", stats)
    validation = validate_csv_vs_parquet(csv_path, parquet_path)
    logger.info("CSV <-> Parquet reconciliation: %s", validation["reconciliation_status"])
    print("EXPORT_STATS:", stats)
    print("VALIDATION:", validation)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
