"""Cross-system reconciliation across Raw CSV, Clean CSV, Oracle DB, and Power BI."""

from __future__ import annotations

import argparse
import json
import sys
from datetime import UTC, datetime
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path
from typing import Any

import oracledb
import pandas as pd

from src.oracle_loader import get_oracle_connection
from src.utils import load_config, load_env, resolve_path, setup_logger

logger = setup_logger(__name__)

RECON_INSERT_SQL = """
INSERT INTO RECON_RESULT (
    load_batch_id, check_scope, check_name, bucket_key,
    source_stage, target_stage, source_row_count, target_row_count,
    source_total_sales, target_total_sales, diff_amount, diff_pct, status
) VALUES (
    :1, :2, :3, :4,
    :5, :6, :7, :8,
    :9, :10, :11, :12, :13
)
""".strip()


def _to_decimal(val: Any, quant: str = "0.01") -> Decimal:
    """Convert numeric/string input to quantized Decimal without float drift."""
    if val is None or (isinstance(val, float) and pd.isna(val)):
        return Decimal("0.00")
    return Decimal(str(val)).quantize(Decimal(quant), rounding=ROUND_HALF_UP)


def _sum_decimal(series: pd.Series, quant: str = "0.01") -> Decimal:
    """Sum a pandas Series exactly using Decimal."""
    total = Decimal(0)
    q = Decimal(quant)
    for val in series.dropna():
        total += Decimal(str(val)).quantize(q, rounding=ROUND_HALF_UP)
    return total.quantize(q, rounding=ROUND_HALF_UP)


def _load_json(path: Path) -> dict[str, Any]:
    if not path.exists():
        raise FileNotFoundError(f"Required JSON artifact not found: {path}")
    with path.open("r", encoding="utf-8") as handle:
        return json.load(handle)


def collect_clean_csv_metrics(clean_path: Path) -> dict[str, Any]:
    """Compute overall, region-wise, and month-wise metrics from data/processed/sales_clean.csv."""
    if not clean_path.exists():
        raise FileNotFoundError(f"Cleaned CSV not found: {clean_path}")

    df = pd.read_csv(
        clean_path,
        dtype={"order_id": "string", "region": "string", "year_month": "string"},
        low_memory=False,
    )
    dates = pd.to_datetime(df["order_date"], errors="coerce")
    overall = {
        "row_count": len(df),
        "total_sales": _sum_decimal(df["sales_amount"]),
        "total_quantity": _sum_decimal(df["quantity"]),
        "distinct_orders": int(df["order_id"].nunique(dropna=True)),
        "min_date": dates.min().strftime("%Y-%m-%d") if not dates.dropna().empty else None,
        "max_date": dates.max().strftime("%Y-%m-%d") if not dates.dropna().empty else None,
    }

    by_region: dict[str, dict[str, Any]] = {}
    for region, grp in df.groupby("region", sort=True):
        by_region[str(region)] = {
            "row_count": len(grp),
            "total_sales": _sum_decimal(grp["sales_amount"]),
            "total_quantity": _sum_decimal(grp["quantity"]),
            "distinct_orders": int(grp["order_id"].nunique(dropna=True)),
        }

    by_month: dict[str, dict[str, Any]] = {}
    for ym, grp in df.groupby("year_month", sort=True):
        by_month[str(ym)] = {
            "row_count": len(grp),
            "total_sales": _sum_decimal(grp["sales_amount"]),
            "total_quantity": _sum_decimal(grp["quantity"]),
            "distinct_orders": int(grp["order_id"].nunique(dropna=True)),
        }

    return {"overall": overall, "by_region": by_region, "by_month": by_month}


def collect_rejects_csv_metrics(rejects_path: Path) -> dict[str, Any]:
    """Compute exact row count and sales total from data/quarantine/rejects.csv."""
    if not rejects_path.exists():
        raise FileNotFoundError(f"Quarantine CSV not found: {rejects_path}")
    df = pd.read_csv(rejects_path, low_memory=False)
    return {
        "row_count": len(df),
        "total_sales": _sum_decimal(df["sales_amount"]) if not df.empty else Decimal("0.00"),
    }


def collect_oracle_metrics(conn: oracledb.Connection) -> dict[str, dict[str, Any]]:
    """Query overall, region-wise, and month-wise metrics from STG_SALES_RAW and FACT_SALES."""
    overall_stg_sql = """
        SELECT COUNT(*) AS row_count,
               TO_CHAR(ROUND(NVL(SUM(sales_amount), 0), 2), 'FM999999999999990.00') AS total_sales,
               TO_CHAR(ROUND(NVL(SUM(quantity), 0), 2), 'FM999999999999990.00') AS total_quantity,
               COUNT(DISTINCT order_id) AS distinct_orders,
               TO_CHAR(MIN(TRUNC(order_date)), 'YYYY-MM-DD') AS min_date,
               TO_CHAR(MAX(TRUNC(order_date)), 'YYYY-MM-DD') AS max_date,
               MAX(load_batch_id) AS load_batch_id
          FROM STG_SALES_RAW
    """.strip()

    overall_fact_sql = """
        SELECT COUNT(*) AS row_count,
               TO_CHAR(ROUND(NVL(SUM(f.sales_amount), 0), 2), 'FM999999999999990.00') AS total_sales,
               TO_CHAR(ROUND(NVL(SUM(f.quantity), 0), 2), 'FM999999999999990.00') AS total_quantity,
               COUNT(DISTINCT f.order_id) AS distinct_orders,
               TO_CHAR(MIN(d.full_date), 'YYYY-MM-DD') AS min_date,
               TO_CHAR(MAX(d.full_date), 'YYYY-MM-DD') AS max_date,
               MAX(f.load_batch_id) AS load_batch_id
          FROM FACT_SALES f
          JOIN DIM_DATE d ON f.date_key = d.date_key
    """.strip()

    stg_region_sql = """
        SELECT region,
               COUNT(*) AS row_count,
               TO_CHAR(ROUND(NVL(SUM(sales_amount), 0), 2), 'FM999999999999990.00') AS total_sales,
               TO_CHAR(ROUND(NVL(SUM(quantity), 0), 2), 'FM999999999999990.00') AS total_quantity,
               COUNT(DISTINCT order_id) AS distinct_orders
          FROM STG_SALES_RAW
         GROUP BY region
         ORDER BY region
    """.strip()

    fact_region_sql = """
        SELECT r.region,
               COUNT(*) AS row_count,
               TO_CHAR(ROUND(NVL(SUM(f.sales_amount), 0), 2), 'FM999999999999990.00') AS total_sales,
               TO_CHAR(ROUND(NVL(SUM(f.quantity), 0), 2), 'FM999999999999990.00') AS total_quantity,
               COUNT(DISTINCT f.order_id) AS distinct_orders
          FROM FACT_SALES f
          JOIN DIM_REGION r ON f.region_key = r.region_key
         GROUP BY r.region
         ORDER BY r.region
    """.strip()

    stg_month_sql = """
        SELECT year_month,
               COUNT(*) AS row_count,
               TO_CHAR(ROUND(NVL(SUM(sales_amount), 0), 2), 'FM999999999999990.00') AS total_sales,
               TO_CHAR(ROUND(NVL(SUM(quantity), 0), 2), 'FM999999999999990.00') AS total_quantity,
               COUNT(DISTINCT order_id) AS distinct_orders
          FROM STG_SALES_RAW
         GROUP BY year_month
         ORDER BY year_month
    """.strip()

    fact_month_sql = """
        SELECT d.year_month,
               COUNT(*) AS row_count,
               TO_CHAR(ROUND(NVL(SUM(f.sales_amount), 0), 2), 'FM999999999999990.00') AS total_sales,
               TO_CHAR(ROUND(NVL(SUM(f.quantity), 0), 2), 'FM999999999999990.00') AS total_quantity,
               COUNT(DISTINCT f.order_id) AS distinct_orders
          FROM FACT_SALES f
          JOIN DIM_DATE d ON f.date_key = d.date_key
         GROUP BY d.year_month
         ORDER BY d.year_month
    """.strip()

    def _fetch_overall(cursor: oracledb.Cursor, sql: str) -> dict[str, Any]:
        cursor.execute(sql)
        row = cursor.fetchone()
        return {
            "row_count": int(row[0]),
            "total_sales": _to_decimal(row[1]),
            "total_quantity": _to_decimal(row[2]),
            "distinct_orders": int(row[3]),
            "min_date": row[4],
            "max_date": row[5],
            "load_batch_id": row[6],
        }

    def _fetch_buckets(cursor: oracledb.Cursor, sql: str) -> dict[str, dict[str, Any]]:
        cursor.execute(sql)
        out: dict[str, dict[str, Any]] = {}
        for row in cursor.fetchall():
            out[str(row[0])] = {
                "row_count": int(row[1]),
                "total_sales": _to_decimal(row[2]),
                "total_quantity": _to_decimal(row[3]),
                "distinct_orders": int(row[4]),
            }
        return out

    with conn.cursor() as cursor:
        stg_overall = _fetch_overall(cursor, overall_stg_sql)
        fact_overall = _fetch_overall(cursor, overall_fact_sql)
        stg_regions = _fetch_buckets(cursor, stg_region_sql)
        fact_regions = _fetch_buckets(cursor, fact_region_sql)
        stg_months = _fetch_buckets(cursor, stg_month_sql)
        fact_months = _fetch_buckets(cursor, fact_month_sql)

    return {
        "oracle_stg": {
            "overall": stg_overall,
            "by_region": stg_regions,
            "by_month": stg_months,
        },
        "oracle_fact": {
            "overall": fact_overall,
            "by_region": fact_regions,
            "by_month": fact_months,
        },
    }


def evaluate_sales_check(
    *,
    check_scope: str,
    check_name: str,
    bucket_key: str | None,
    source_stage: str,
    target_stage: str,
    source_rows: int | None,
    target_rows: int | None,
    source_sales: Decimal | None,
    target_sales: Decimal | None,
    tolerance_fraction: Decimal,
    require_exact_rows: bool = True,
    extra_detail: str = "",
) -> dict[str, Any]:
    """Evaluate a row-count and Decimal sales-tolerance check."""
    if source_sales is None or target_sales is None or (require_exact_rows and (source_rows is None or target_rows is None)):
        return {
            "check_scope": check_scope,
            "check_name": check_name,
            "bucket_key": bucket_key,
            "source_stage": source_stage,
            "target_stage": target_stage,
            "source_row_count": source_rows,
            "target_row_count": target_rows,
            "source_total_sales": source_sales,
            "target_total_sales": target_sales,
            "diff_amount": None,
            "diff_pct": None,
            "status": "PENDING",
            "detail": extra_detail or "Target values not yet populated.",
        }

    diff_amount = (target_sales - source_sales).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    abs_diff = abs(diff_amount)
    if source_sales != 0:
        rel_diff = abs_diff / abs(source_sales)
        diff_pct = (rel_diff * Decimal(100)).quantize(Decimal("0.000001"), rounding=ROUND_HALF_UP)
    else:
        rel_diff = Decimal(0) if abs_diff == 0 else Decimal(1)
        diff_pct = Decimal("0.000000") if abs_diff == 0 else Decimal("100.000000")

    rows_ok = True if not require_exact_rows else (source_rows == target_rows)
    sales_ok = rel_diff <= tolerance_fraction
    status = "PASS" if (rows_ok and sales_ok) else "FAIL"

    reasons: list[str] = []
    if not rows_ok:
        reasons.append(f"Row count mismatch ({source_rows} vs {target_rows})")
    if not sales_ok:
        tol_pct = (tolerance_fraction * Decimal(100)).quantize(Decimal("0.0001"))
        reasons.append(f"Sales diff {diff_pct}% exceeds {tol_pct}% tolerance")
    if extra_detail:
        reasons.append(extra_detail)

    return {
        "check_scope": check_scope,
        "check_name": check_name,
        "bucket_key": bucket_key,
        "source_stage": source_stage,
        "target_stage": target_stage,
        "source_row_count": source_rows,
        "target_row_count": target_rows,
        "source_total_sales": source_sales,
        "target_total_sales": target_sales,
        "diff_amount": diff_amount,
        "diff_pct": diff_pct,
        "status": status,
        "detail": "; ".join(reasons) if reasons else "Exact match within tolerance",
    }


def evaluate_exact_metric_check(
    *,
    check_scope: str,
    check_name: str,
    source_stage: str,
    target_stage: str,
    expected: Any,
    actual: Any,
) -> dict[str, Any]:
    """Evaluate exact parity for quantity, distinct orders, or min/max dates."""
    if expected is None or actual is None:
        return {
            "check_scope": check_scope,
            "check_name": check_name,
            "bucket_key": None,
            "source_stage": source_stage,
            "target_stage": target_stage,
            "expected": expected,
            "actual": actual,
            "status": "PENDING",
            "detail": "Target value not yet populated.",
        }

    matched = expected == actual
    return {
        "check_scope": check_scope,
        "check_name": check_name,
        "bucket_key": None,
        "source_stage": source_stage,
        "target_stage": target_stage,
        "expected": expected,
        "actual": actual,
        "status": "PASS" if matched else "FAIL",
        "detail": "Exact match" if matched else f"Mismatch: expected {expected}, got {actual}",
    }


def _reconcile_buckets(
    *,
    check_scope: str,
    source_stage: str,
    target_stage: str,
    source_buckets: dict[str, dict[str, Any]],
    target_buckets: dict[str, dict[str, Any]],
    tolerance_fraction: Decimal,
) -> list[dict[str, Any]]:
    """Reconcile every region or month bucket between two stages."""
    all_keys = sorted(set(source_buckets.keys()) | set(target_buckets.keys()))
    checks: list[dict[str, Any]] = []
    for key in all_keys:
        src = source_buckets.get(key)
        tgt = target_buckets.get(key)
        src_rows = src["row_count"] if src else 0
        tgt_rows = tgt["row_count"] if tgt else 0
        src_sales = src["total_sales"] if src else Decimal("0.00")
        tgt_sales = tgt["total_sales"] if tgt else Decimal("0.00")
        extra = ""
        if src is None:
            extra = f"Bucket '{key}' missing from {source_stage}"
        elif tgt is None:
            extra = f"Bucket '{key}' missing from {target_stage}"
        checks.append(
            evaluate_sales_check(
                check_scope=check_scope,
                check_name=f"{check_scope}:{key}",
                bucket_key=key,
                source_stage=source_stage,
                target_stage=target_stage,
                source_rows=src_rows,
                target_rows=tgt_rows,
                source_sales=src_sales,
                target_sales=tgt_sales,
                tolerance_fraction=tolerance_fraction,
                require_exact_rows=True,
                extra_detail=extra,
            )
        )
    return checks


def evaluate_all_reconciliation_checks(
    *,
    baseline: dict[str, Any],
    cleaning_summary: dict[str, Any],
    clean_csv: dict[str, Any],
    rejects_csv: dict[str, Any],
    oracle_stg: dict[str, Any],
    oracle_fact: dict[str, Any],
    powerbi_values: dict[str, Any],
    tolerance_fraction: Decimal,
) -> dict[str, Any]:
    """Run all bridge, CSV<->Oracle, region, month, and Power BI checks."""
    sales_checks: list[dict[str, Any]] = []
    attribute_checks: list[dict[str, Any]] = []

    # 1. Raw CSV -> Clean CSV + Rejects exact bridge
    raw_rows = int(baseline["raw_row_count"])
    raw_sales = _to_decimal(baseline["raw_total_sales"])
    adjustments = _to_decimal(cleaning_summary.get("adjustments", "0.00"))
    bridge_rows = clean_csv["overall"]["row_count"] + rejects_csv["row_count"]
    bridge_sales = (clean_csv["overall"]["total_sales"] + rejects_csv["total_sales"] + adjustments).quantize(
        Decimal("0.01"), rounding=ROUND_HALF_UP
    )
    bridge_check = evaluate_sales_check(
        check_scope="BRIDGE",
        check_name="RAW_TO_CLEAN_PLUS_REJECTS",
        bucket_key="ALL",
        source_stage="RAW_CSV",
        target_stage="CLEAN_PLUS_REJECTS",
        source_rows=raw_rows,
        target_rows=bridge_rows,
        source_sales=raw_sales,
        target_sales=bridge_sales,
        tolerance_fraction=Decimal(0),
        require_exact_rows=True,
        extra_detail=(
            f"clean={clean_csv['overall']['row_count']}, rejects={rejects_csv['row_count']}, adjustments={adjustments}"
        ),
    )
    sales_checks.append(bridge_check)

    # 2. Clean CSV vs Oracle STG and FACT (Overall)
    for target_label, target_data in (
        ("ORACLE_STG", oracle_stg),
        ("ORACLE_FACT", oracle_fact),
    ):
        src_ov = clean_csv["overall"]
        tgt_ov = target_data["overall"]
        sales_checks.append(
            evaluate_sales_check(
                check_scope="OVERALL",
                check_name=f"CLEAN_CSV_VS_{target_label}",
                bucket_key="ALL",
                source_stage="CLEAN_CSV",
                target_stage=target_label,
                source_rows=src_ov["row_count"],
                target_rows=tgt_ov["row_count"],
                source_sales=src_ov["total_sales"],
                target_sales=tgt_ov["total_sales"],
                tolerance_fraction=tolerance_fraction,
                require_exact_rows=True,
            )
        )
        for metric_key, metric_label in (
            ("total_quantity", "TOTAL_QUANTITY"),
            ("distinct_orders", "DISTINCT_ORDERS"),
            ("min_date", "MIN_DATE"),
            ("max_date", "MAX_DATE"),
        ):
            attribute_checks.append(
                evaluate_exact_metric_check(
                    check_scope="OVERALL_ATTR",
                    check_name=f"{metric_label}:CLEAN_CSV_VS_{target_label}",
                    source_stage="CLEAN_CSV",
                    target_stage=target_label,
                    expected=src_ov[metric_key],
                    actual=tgt_ov[metric_key],
                )
            )

    # Oracle STG vs Oracle FACT direct check
    sales_checks.append(
        evaluate_sales_check(
            check_scope="OVERALL",
            check_name="ORACLE_STG_VS_ORACLE_FACT",
            bucket_key="ALL",
            source_stage="ORACLE_STG",
            target_stage="ORACLE_FACT",
            source_rows=oracle_stg["overall"]["row_count"],
            target_rows=oracle_fact["overall"]["row_count"],
            source_sales=oracle_stg["overall"]["total_sales"],
            target_sales=oracle_fact["overall"]["total_sales"],
            tolerance_fraction=tolerance_fraction,
            require_exact_rows=True,
        )
    )

    # 3. Region-wise reconciliation (Clean CSV vs Oracle FACT)
    sales_checks.extend(
        _reconcile_buckets(
            check_scope="BY_REGION",
            source_stage="CLEAN_CSV",
            target_stage="ORACLE_FACT",
            source_buckets=clean_csv["by_region"],
            target_buckets=oracle_fact["by_region"],
            tolerance_fraction=tolerance_fraction,
        )
    )

    # 4. Month-wise reconciliation (Clean CSV vs Oracle FACT)
    sales_checks.extend(
        _reconcile_buckets(
            check_scope="BY_MONTH",
            source_stage="CLEAN_CSV",
            target_stage="ORACLE_FACT",
            source_buckets=clean_csv["by_month"],
            target_buckets=oracle_fact["by_month"],
            tolerance_fraction=tolerance_fraction,
        )
    )

    # 5. Power BI reconciliation (PENDING if values are null/unpopulated)
    pbi_overall = powerbi_values.get("overall", {})
    fact_ov = oracle_fact["overall"]
    pbi_rows = pbi_overall.get("row_count")
    pbi_sales_raw = pbi_overall.get("total_sales")
    pbi_sales = _to_decimal(pbi_sales_raw) if pbi_sales_raw is not None else None
    sales_checks.append(
        evaluate_sales_check(
            check_scope="POWERBI_OVERALL",
            check_name="ORACLE_FACT_VS_POWERBI",
            bucket_key="ALL",
            source_stage="ORACLE_FACT",
            target_stage="POWER_BI",
            source_rows=fact_ov["row_count"],
            target_rows=int(pbi_rows) if pbi_rows is not None else None,
            source_sales=fact_ov["total_sales"],
            target_sales=pbi_sales,
            tolerance_fraction=tolerance_fraction,
            require_exact_rows=True,
        )
    )

    for metric_key, metric_label in (
        ("total_quantity", "POWERBI_TOTAL_QUANTITY"),
        ("distinct_orders", "POWERBI_DISTINCT_ORDERS"),
        ("min_date", "POWERBI_MIN_DATE"),
        ("max_date", "POWERBI_MAX_DATE"),
    ):
        pbi_val = pbi_overall.get(metric_key)
        if metric_key == "total_quantity" and pbi_val is not None:
            pbi_val = _to_decimal(pbi_val)
        elif metric_key == "distinct_orders" and pbi_val is not None:
            pbi_val = int(pbi_val)
        attribute_checks.append(
            evaluate_exact_metric_check(
                check_scope="POWERBI_ATTR",
                check_name=metric_label,
                source_stage="ORACLE_FACT",
                target_stage="POWER_BI",
                expected=fact_ov[metric_key],
                actual=pbi_val,
            )
        )

    pbi_regions = powerbi_values.get("by_region", {})
    for region, fact_bucket in sorted(oracle_fact["by_region"].items()):
        pbi_reg_val = pbi_regions.get(region)
        sales_checks.append(
            evaluate_sales_check(
                check_scope="POWERBI_BY_REGION",
                check_name=f"POWERBI_REGION:{region}",
                bucket_key=region,
                source_stage="ORACLE_FACT",
                target_stage="POWER_BI",
                source_rows=fact_bucket["row_count"],
                target_rows=None,
                source_sales=fact_bucket["total_sales"],
                target_sales=_to_decimal(pbi_reg_val) if pbi_reg_val is not None else None,
                tolerance_fraction=tolerance_fraction,
                require_exact_rows=False,
            )
        )

    pbi_months = powerbi_values.get("by_month", {})
    for ym, fact_bucket in sorted(oracle_fact["by_month"].items()):
        pbi_mon_val = pbi_months.get(ym)
        sales_checks.append(
            evaluate_sales_check(
                check_scope="POWERBI_BY_MONTH",
                check_name=f"POWERBI_MONTH:{ym}",
                bucket_key=ym,
                source_stage="ORACLE_FACT",
                target_stage="POWER_BI",
                source_rows=fact_bucket["row_count"],
                target_rows=None,
                source_sales=fact_bucket["total_sales"],
                target_sales=_to_decimal(pbi_mon_val) if pbi_mon_val is not None else None,
                tolerance_fraction=tolerance_fraction,
                require_exact_rows=False,
            )
        )

    all_statuses = [c["status"] for c in sales_checks + attribute_checks]
    fail_count = sum(1 for s in all_statuses if s == "FAIL")
    pending_count = sum(1 for s in all_statuses if s == "PENDING")
    pass_count = sum(1 for s in all_statuses if s == "PASS")

    return {
        "generated_at_utc": datetime.now(UTC).isoformat(),
        "load_batch_id": oracle_fact["overall"].get("load_batch_id") or oracle_stg["overall"].get("load_batch_id"),
        "tolerance_pct": str((tolerance_fraction * Decimal(100)).quantize(Decimal("0.0001"))),
        "sales_checks": sales_checks,
        "attribute_checks": attribute_checks,
        "summary_counts": {
            "pass": pass_count,
            "fail": fail_count,
            "pending": pending_count,
            "total": len(all_statuses),
        },
        "passed": fail_count == 0,
    }


def write_recon_results_to_oracle(
    conn: oracledb.Connection,
    load_batch_id: str | None,
    sales_checks: list[dict[str, Any]],
) -> int:
    """Persist reconciliation check rows into Oracle RECON_RESULT without truncating tables."""
    rows: list[tuple[Any, ...]] = []
    for chk in sales_checks:
        diff_pct_val = (
            min(chk["diff_pct"], Decimal("9999.999999"))
            if chk["diff_pct"] is not None
            else None
        )
        rows.append(
            (
                load_batch_id,
                chk["check_scope"],
                chk["check_name"],
                chk["bucket_key"],
                chk["source_stage"],
                chk["target_stage"],
                chk["source_row_count"],
                chk["target_row_count"],
                float(chk["source_total_sales"]) if chk["source_total_sales"] is not None else None,
                float(chk["target_total_sales"]) if chk["target_total_sales"] is not None else None,
                float(chk["diff_amount"]) if chk["diff_amount"] is not None else None,
                float(diff_pct_val) if diff_pct_val is not None else None,
                chk["status"],
            )
        )

    with conn.cursor() as cursor:
        cursor.executemany(RECON_INSERT_SQL, rows)
    conn.commit()
    logger.info("Inserted %d reconciliation rows into Oracle RECON_RESULT.", len(rows))
    return len(rows)


def render_reconciliation_markdown(
    *,
    baseline: dict[str, Any],
    cleaning_summary: dict[str, Any],
    clean_csv: dict[str, Any],
    rejects_csv: dict[str, Any],
    oracle_stg: dict[str, Any],
    oracle_fact: dict[str, Any],
    powerbi_values: dict[str, Any],
    eval_result: dict[str, Any],
) -> str:
    """Render reports/reconciliation_report.md with PASS/FAIL/PENDING details."""
    counts = eval_result["summary_counts"]
    pbi_checks = [c for c in eval_result["sales_checks"] if c["source_stage"] == "ORACLE_FACT" and c["target_stage"] == "POWER_BI"]
    pbi_status = "PENDING" if any(c["status"] == "PENDING" for c in pbi_checks) else ("PASS" if all(c["status"] == "PASS" for c in pbi_checks) else "FAIL")
    csv_oracle_checks = [c for c in eval_result["sales_checks"] if c["target_stage"] != "POWER_BI"] + [
        c for c in eval_result["attribute_checks"] if c["target_stage"] != "POWER_BI"
    ]
    csv_oracle_status = "PASS" if all(c["status"] == "PASS" for c in csv_oracle_checks) else "FAIL"

    pbi_ov = powerbi_values.get("overall", {})

    lines: list[str] = [
        "# Cross-System Reconciliation Report",
        "",
        f"- **Generated at (UTC)**: `{eval_result['generated_at_utc']}`",
        f"- **Oracle Load Batch ID**: `{eval_result['load_batch_id']}`",
        f"- **Sales Tolerance**: `<= {eval_result['tolerance_pct']}%`",
        f"- **CSV <-> Oracle Status**: **{csv_oracle_status}**",
        f"- **Power BI Status**: **{pbi_status}**",
        f"- **Checks Summary**: `PASS = {counts['pass']}`, `FAIL = {counts['fail']}`, `PENDING = {counts['pending']}` (Total = `{counts['total']}`)",
        "",
        "---",
        "",
        "## 1. Stage Metrics Overview",
        "",
        "| Stage | Row Count | Total Sales | Total Quantity | Distinct Orders | Min Date | Max Date |",
        "|---|---:|---:|---:|---:|---|---|",
        f"| **A. Raw CSV (`baseline.json`)** | {int(baseline['raw_row_count']):,} | {baseline['raw_total_sales']} | {_to_decimal(baseline.get('raw_total_quantity'))} | _N/A (not in baseline)_ | _N/A_ | _N/A_ |",
        f"| **A2. Quarantine (`rejects.csv`)** | {rejects_csv['row_count']:,} | {rejects_csv['total_sales']} | — | — | — | — |",
        f"| **B. Clean CSV (`sales_clean.csv`)** | {clean_csv['overall']['row_count']:,} | {clean_csv['overall']['total_sales']} | {clean_csv['overall']['total_quantity']} | {clean_csv['overall']['distinct_orders']:,} | {clean_csv['overall']['min_date']} | {clean_csv['overall']['max_date']} |",
        f"| **C1. Oracle `STG_SALES_RAW`** | {oracle_stg['overall']['row_count']:,} | {oracle_stg['overall']['total_sales']} | {oracle_stg['overall']['total_quantity']} | {oracle_stg['overall']['distinct_orders']:,} | {oracle_stg['overall']['min_date']} | {oracle_stg['overall']['max_date']} |",
        f"| **C2. Oracle `FACT_SALES`** | {oracle_fact['overall']['row_count']:,} | {oracle_fact['overall']['total_sales']} | {oracle_fact['overall']['total_quantity']} | {oracle_fact['overall']['distinct_orders']:,} | {oracle_fact['overall']['min_date']} | {oracle_fact['overall']['max_date']} |",
        f"| **D. Power BI (`powerbi_values.json`)** | {pbi_ov.get('row_count') if pbi_ov.get('row_count') is not None else '_PENDING_'} | {pbi_ov.get('total_sales') if pbi_ov.get('total_sales') is not None else '_PENDING_'} | {pbi_ov.get('total_quantity') if pbi_ov.get('total_quantity') is not None else '_PENDING_'} | {pbi_ov.get('distinct_orders') if pbi_ov.get('distinct_orders') is not None else '_PENDING_'} | {pbi_ov.get('min_date') or '_PENDING_'} | {pbi_ov.get('max_date') or '_PENDING_'} |",
        "",
        "---",
        "",
        "## 2. Raw-to-Clean Bridge & Overall CSV <-> Oracle Checks",
        "",
        "| Check | Source -> Target | Expected Rows | Actual Rows | Expected Sales | Actual Sales | Diff Amount | Diff % | Status |",
        "|---|---|---:|---:|---:|---:|---:|---:|---|",
    ]

    for chk in eval_result["sales_checks"]:
        if chk["check_scope"] not in ("BRIDGE", "OVERALL"):
            continue
        lines.append(
            f"| `{chk['check_name']}` | `{chk['source_stage']}` -> `{chk['target_stage']}` | "
            f"{chk['source_row_count']:,} | {chk['target_row_count']:,} | "
            f"{chk['source_total_sales']} | {chk['target_total_sales']} | "
            f"{chk['diff_amount']} | {chk['diff_pct']}% | **{chk['status']}** |"
        )

    lines.extend(
        [
            "",
            "### Additional Overall Metric Checks (Quantity, Distinct Orders, Date Bounds)",
            "",
            "| Check | Source -> Target | Expected | Actual | Status |",
            "|---|---|---|---|---|",
        ]
    )
    for chk in eval_result["attribute_checks"]:
        if chk["check_scope"] != "OVERALL_ATTR":
            continue
        lines.append(
            f"| `{chk['check_name']}` | `{chk['source_stage']}` -> `{chk['target_stage']}` | "
            f"`{chk['expected']}` | `{chk['actual']}` | **{chk['status']}** |"
        )

    lines.extend(
        [
            "",
            "---",
            "",
            "## 3. Region-Wise Reconciliation (`CLEAN_CSV` vs `ORACLE_FACT`)",
            "",
            "| Region | Clean CSV Rows | Oracle FACT Rows | Clean CSV Sales | Oracle FACT Sales | Diff Amount | Diff % | Status |",
            "|---|---:|---:|---:|---:|---:|---:|---|",
        ]
    )
    for chk in eval_result["sales_checks"]:
        if chk["check_scope"] != "BY_REGION":
            continue
        lines.append(
            f"| `{chk['bucket_key']}` | {chk['source_row_count']:,} | {chk['target_row_count']:,} | "
            f"{chk['source_total_sales']} | {chk['target_total_sales']} | "
            f"{chk['diff_amount']} | {chk['diff_pct']}% | **{chk['status']}** |"
        )

    lines.extend(
        [
            "",
            "---",
            "",
            "## 4. Month-Wise Reconciliation (`CLEAN_CSV` vs `ORACLE_FACT`)",
            "",
            "| Year-Month | Clean CSV Rows | Oracle FACT Rows | Clean CSV Sales | Oracle FACT Sales | Diff Amount | Diff % | Status |",
            "|---|---:|---:|---:|---:|---:|---:|---|",
        ]
    )
    for chk in eval_result["sales_checks"]:
        if chk["check_scope"] != "BY_MONTH":
            continue
        lines.append(
            f"| `{chk['bucket_key']}` | {chk['source_row_count']:,} | {chk['target_row_count']:,} | "
            f"{chk['source_total_sales']} | {chk['target_total_sales']} | "
            f"{chk['diff_amount']} | {chk['diff_pct']}% | **{chk['status']}** |"
        )

    lines.extend(
        [
            "",
            "---",
            "",
            "## 5. Power BI Reconciliation (`ORACLE_FACT` vs `POWER_BI`)",
            "",
            "> Populate [`reports/powerbi_values.json`](powerbi_values.json) after building `powerbi/SalesPerformance.pbix` in Phase 9, then re-run `python -m src.pipeline --stage recon`.",
            "",
            "| Check | Scope | Expected (`FACT_SALES`) | Actual (`Power BI`) | Diff Amount | Diff % | Status |",
            "|---|---|---:|---:|---:|---:|---|",
        ]
    )
    for chk in eval_result["sales_checks"]:
        if not chk["check_scope"].startswith("POWERBI_"):
            continue
        exp_str = f"{chk['source_total_sales']}" if chk["bucket_key"] != "ALL" else f"{chk['source_row_count']:,} rows / {chk['source_total_sales']}"
        act_str = (
            "_PENDING_"
            if chk["status"] == "PENDING"
            else (
                f"{chk['target_total_sales']}"
                if chk["bucket_key"] != "ALL"
                else f"{chk['target_row_count']:,} rows / {chk['target_total_sales']}"
            )
        )
        diff_amt_str = "_N/A_" if chk["diff_amount"] is None else str(chk["diff_amount"])
        diff_pct_str = "_N/A_" if chk["diff_pct"] is None else f"{chk['diff_pct']}%"
        lines.append(
            f"| `{chk['check_name']}` | `{chk['check_scope']}` | {exp_str} | {act_str} | {diff_amt_str} | {diff_pct_str} | **{chk['status']}** |"
        )
    for chk in eval_result["attribute_checks"]:
        if chk["check_scope"] != "POWERBI_ATTR":
            continue
        act_val = "_PENDING_" if chk["status"] == "PENDING" else f"`{chk['actual']}`"
        lines.append(
            f"| `{chk['check_name']}` | `{chk['check_scope']}` | `{chk['expected']}` | {act_val} | _N/A_ | _N/A_ | **{chk['status']}** |"
        )

    lines.extend(["", "---", "", "## 6. Failures & Exceptions", ""])
    failures = [
        c
        for c in eval_result["sales_checks"] + eval_result["attribute_checks"]
        if c["status"] == "FAIL"
    ]
    if not failures:
        lines.append("None — all evaluated CSV and Oracle reconciliation checks **PASSED**.")
    else:
        for fail in failures:
            lines.append(f"- **`{fail['check_name']}`** ({fail['check_scope']}): {fail['detail']}")

    lines.append("")
    lines.append(
        f"_Bridge adjustment note: `cleaning_summary.json` reports `adjustments = {cleaning_summary.get('adjustments', '0.00')}`._"
    )
    return "\n".join(lines) + "\n"


def run_reconcile(
    config_path: str | Path | None = None,
    conn: oracledb.Connection | None = None,
    write_db: bool = True,
) -> tuple[dict[str, Any], bool]:
    """Execute full Phase 8 reconciliation, write report MD and Oracle RECON_RESULT rows."""
    load_env()
    config = load_config(config_path)
    paths_cfg = config.get("paths", {})
    recon_cfg = config.get("reconciliation", {})

    tolerance_fraction = Decimal(str(recon_cfg.get("sales_tolerance_pct", 0.001)))

    baseline = _load_json(resolve_path(paths_cfg.get("baseline_file", "reports/baseline.json")))
    cleaning_summary = _load_json(resolve_path(paths_cfg.get("cleaning_summary_file", "reports/cleaning_summary.json")))
    powerbi_path = resolve_path(paths_cfg.get("powerbi_values_file", "reports/powerbi_values.json"))
    powerbi_values = _load_json(powerbi_path) if powerbi_path.exists() else {"status": "PENDING", "overall": {}, "by_region": {}, "by_month": {}}

    clean_csv = collect_clean_csv_metrics(resolve_path(paths_cfg.get("processed_file", "data/processed/sales_clean.csv")))
    rejects_csv = collect_rejects_csv_metrics(resolve_path(paths_cfg.get("quarantine_file", "data/quarantine/rejects.csv")))

    own_conn = conn is None
    active_conn = conn or get_oracle_connection(as_system=False)
    try:
        oracle_data = collect_oracle_metrics(active_conn)
        eval_result = evaluate_all_reconciliation_checks(
            baseline=baseline,
            cleaning_summary=cleaning_summary,
            clean_csv=clean_csv,
            rejects_csv=rejects_csv,
            oracle_stg=oracle_data["oracle_stg"],
            oracle_fact=oracle_data["oracle_fact"],
            powerbi_values=powerbi_values,
            tolerance_fraction=tolerance_fraction,
        )

        if write_db:
            write_recon_results_to_oracle(
                active_conn,
                load_batch_id=eval_result["load_batch_id"],
                sales_checks=eval_result["sales_checks"],
            )
    finally:
        if own_conn:
            active_conn.close()

    report_md = render_reconciliation_markdown(
        baseline=baseline,
        cleaning_summary=cleaning_summary,
        clean_csv=clean_csv,
        rejects_csv=rejects_csv,
        oracle_stg=oracle_data["oracle_stg"],
        oracle_fact=oracle_data["oracle_fact"],
        powerbi_values=powerbi_values,
        eval_result=eval_result,
    )
    report_path = resolve_path(paths_cfg.get("recon_report_file", "reports/reconciliation_report.md"))
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(report_md, encoding="utf-8")

    counts = eval_result["summary_counts"]
    logger.info(
        "Reconciliation complete: report=%s | PASS=%d, FAIL=%d, PENDING=%d",
        report_path,
        counts["pass"],
        counts["fail"],
        counts["pending"],
    )
    return eval_result, bool(eval_result["passed"])


def main() -> int:
    """CLI entrypoint for Phase 8 reconciliation; exits non-zero if any check FAILS."""
    parser = argparse.ArgumentParser(description="Run cross-system reconciliation checks.")
    parser.add_argument("--config", default=None, help="Optional path to config.yaml")
    parser.add_argument("--no-db-write", action="store_true", help="Skip inserting into Oracle RECON_RESULT")
    args = parser.parse_args()

    _, passed = run_reconcile(config_path=args.config, write_db=not args.no_db_write)
    if not passed:
        logger.error("Reconciliation FAILED! See reports/reconciliation_report.md for details.")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
