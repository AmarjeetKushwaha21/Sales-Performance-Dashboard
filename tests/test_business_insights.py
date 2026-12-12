"""Validation tests verifying Phase 10 insights match real SQL output CSVs."""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from src.utils import get_project_root

EXPECTED_SQL_OUTPUTS: dict[str, tuple[str, ...]] = {
    "kpi_summary.csv": ("total_lines", "total_sales", "total_orders", "units_sold", "avg_order_value", "unique_customers", "return_lines", "return_rate_pct", "return_sales_amount"),
    "top_10_products_by_sales.csv": ("product_id", "product_name", "total_orders", "units_sold", "total_sales", "sales_rank"),
    "top_10_products_by_units.csv": ("product_id", "product_name", "total_orders", "units_sold", "total_sales", "units_rank"),
    "monthly_trend.csv": ("year", "month_no", "year_month", "total_orders", "units_sold", "total_sales", "mom_growth_pct", "running_total_sales", "moving_avg_3m_sales"),
    "region_performance.csv": ("region", "total_orders", "units_sold", "total_sales", "avg_order_value", "region_share_pct", "region_rank"),
    "region_country_rollup.csv": ("region", "country", "total_orders", "units_sold", "total_sales"),
    "regional_ranking_by_year.csv": ("year", "region", "total_sales", "regional_year_rank", "year_region_share_pct"),
    "category_performance.csv": ("category", "sub_category", "total_sales", "category_share_pct"),
    "customer_quartiles_summary.csv": ("spend_quartile", "customer_count", "total_orders", "quartile_total_sales"),
    "customer_cohorts.csv": ("cohort_month", "cohort_customers", "total_orders", "total_sales"),
}


def _reports_dir() -> Path:
    return get_project_root() / "reports"


def test_all_sql_output_csvs_exist_with_required_columns() -> None:
    sql_dir = _reports_dir() / "sql_outputs"
    for fname, required_cols in EXPECTED_SQL_OUTPUTS.items():
        path = sql_dir / fname
        assert path.exists(), f"Missing SQL output CSV: {fname}"
        df = pd.read_csv(path)
        assert not df.empty, f"SQL output CSV is empty: {fname}"
        for col in required_cols:
            assert col in df.columns, f"Missing column '{col}' in {fname}"


def test_insight_reports_exist_and_match_sql_numbers() -> None:
    reports = _reports_dir()
    sql_dir = reports / "sql_outputs"

    kpi = pd.read_csv(sql_dir / "kpi_summary.csv").iloc[0]
    top_sales = pd.read_csv(sql_dir / "top_10_products_by_sales.csv")
    top_units = pd.read_csv(sql_dir / "top_10_products_by_units.csv")
    monthly = pd.read_csv(sql_dir / "monthly_trend.csv")
    region = pd.read_csv(sql_dir / "region_performance.csv")
    quartiles = pd.read_csv(sql_dir / "customer_quartiles_summary.csv")
    cohorts = pd.read_csv(sql_dir / "customer_cohorts.csv")

    report_files = (
        "business_insights.md",
        "executive_summary.md",
        "insights_traceability.md",
        "insights_summary.md",
    )
    texts = {}
    for fname in report_files:
        path = reports / fname
        assert path.exists(), f"Missing Phase 10 report: {fname}"
        content = path.read_text(encoding="utf-8")
        assert "₹" not in content
        assert "INR" not in content
        texts[fname] = content

    peak_month = monthly.loc[monthly["total_sales"].idxmax()]
    q1_row = quartiles.loc[quartiles["spend_quartile"] == 1].iloc[0]
    dec10_cohort = cohorts.loc[cohorts["cohort_month"] == "2010-12"].iloc[0]

    expected_tokens = [
        f"{float(kpi['total_sales']):,.2f}",
        f"{int(kpi['total_orders']):,}",
        f"{int(kpi['units_sold']):,}",
        f"{float(kpi['avg_order_value']):,.2f}",
        f"{int(kpi['unique_customers']):,}",
        f"{int(kpi['return_lines']):,}",
        f"{float(kpi['return_sales_amount']):,.2f}",
        str(top_sales.iloc[0]["product_id"]),
        f"{float(top_sales.iloc[0]['total_sales']):,.2f}",
        str(top_sales.iloc[1]["product_id"]),
        str(top_units.iloc[0]["product_id"]),
        str(peak_month["year_month"]),
        f"{float(peak_month['total_sales']):,.2f}",
        str(region.iloc[0]["region"]),
        f"{float(region.iloc[0]['total_sales']):,.2f}",
        f"{float(q1_row['quartile_total_sales']):,.2f}",
    ]

    for fname in ("business_insights.md", "executive_summary.md", "insights_traceability.md", "insights_summary.md"):
        for token in expected_tokens:
            assert token in texts[fname], f"Expected verified value '{token}' missing from {fname}"

    # Verify cohort value in business_insights, traceability, and insights_summary
    cohort_token = f"{float(dec10_cohort['total_sales']):,.2f}"
    for fname in ("business_insights.md", "insights_traceability.md", "insights_summary.md"):
        assert cohort_token in texts[fname]
