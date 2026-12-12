"""Unit and validation tests comparing Phase 7 Oracle SQL outputs against pandas."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from src.oracle_loader import split_sql_statements
from src.sql_analysis import (
    REQUIRED_VIEWS,
    query_to_dataframe,
    run_analysis_queries,
    verify_views,
)
from src.utils import get_project_root


def _compute_top_10_products_pandas(clean_df: pd.DataFrame, sort_by: str = "total_sales") -> pd.DataFrame:
    """Independently compute Top 10 products from sales_clean.csv."""
    grouped = (
        clean_df.groupby("product_id", as_index=False)
        .agg(
            total_orders=("order_id", "nunique"),
            units_sold=("quantity", "sum"),
            total_sales=("sales_amount", "sum"),
        )
    )
    grouped["total_sales"] = grouped["total_sales"].round(2)
    grouped = grouped.sort_values(by=[sort_by, "product_id"], ascending=[False, True]).head(10).reset_index(drop=True)
    return grouped


def _compute_monthly_trend_pandas(clean_df: pd.DataFrame) -> pd.DataFrame:
    """Independently compute monthly trend metrics from sales_clean.csv."""
    monthly = (
        clean_df.groupby(["year", "month", "year_month"], as_index=False)
        .agg(
            line_count=("order_id", "count"),
            total_orders=("order_id", "nunique"),
            units_sold=("quantity", "sum"),
            total_sales=("sales_amount", "sum"),
        )
        .sort_values(by=["year", "month"], ascending=[True, True])
        .reset_index(drop=True)
    )
    monthly["total_sales"] = monthly["total_sales"].round(2)
    monthly["avg_order_value"] = (monthly["total_sales"] / monthly["total_orders"]).round(2)
    monthly["prev_month_sales"] = monthly["total_sales"].shift(1)
    monthly["mom_growth_pct"] = np.where(
        monthly["prev_month_sales"].notna() & (monthly["prev_month_sales"] != 0),
        ((monthly["total_sales"] - monthly["prev_month_sales"]) / monthly["prev_month_sales"].abs()) * 100.0,
        np.nan,
    )
    monthly["mom_growth_pct"] = monthly["mom_growth_pct"].round(4)
    monthly["running_total_sales"] = monthly["total_sales"].cumsum().round(2)
    monthly["moving_avg_3m_sales"] = monthly["total_sales"].rolling(window=3, min_periods=1).mean().round(2)
    return monthly


def _load_clean_csv(clean_path: Path) -> pd.DataFrame:
    return pd.read_csv(
        clean_path,
        dtype={"order_id": "string", "product_id": "string", "year_month": "string"},
        low_memory=False,
    )


def test_sql_analysis_and_views_structure() -> None:
    sql_dir = get_project_root() / "sql"
    analysis_sql = (sql_dir / "05_analysis_queries.sql").read_text(encoding="utf-8")
    views_sql = (sql_dir / "06_views.sql").read_text(encoding="utf-8")

    analysis_stmts = split_sql_statements(analysis_sql)
    views_stmts = split_sql_statements(views_sql)
    assert len(analysis_stmts) >= 11
    assert len(views_stmts) == len(REQUIRED_VIEWS)

    upper_analysis = analysis_sql.upper()
    for token in (
        "LEFT JOIN",
        "ROLLUP",
        "HAVING",
        "RANK() OVER",
        "DENSE_RANK() OVER",
        "FETCH FIRST 10 ROWS ONLY",
        "LAG(",
        "SUM(",
        "NTILE(4)",
        "ROW_NUMBER() OVER",
        "RATIO_TO_REPORT(",
    ):
        assert token in upper_analysis

    upper_views = views_sql.upper()
    for view_name in REQUIRED_VIEWS:
        assert f"CREATE OR REPLACE VIEW {view_name}" in upper_views


def test_top_10_products_sql_matches_pandas() -> None:
    root = get_project_root()
    clean_path = root / "data" / "processed" / "sales_clean.csv"
    sql_sales_path = root / "reports" / "sql_outputs" / "top_10_products_by_sales.csv"
    sql_units_path = root / "reports" / "sql_outputs" / "top_10_products_by_units.csv"

    if not clean_path.exists() or not sql_sales_path.exists():
        pytest.skip("Clean CSV or exported SQL snapshots not present in this environment.")

    clean_df = _load_clean_csv(clean_path)

    # 1. Top 10 by net sales
    sql_top_sales = pd.read_csv(sql_sales_path, dtype={"product_id": "string"})
    pd_top_sales = _compute_top_10_products_pandas(clean_df, sort_by="total_sales")

    assert len(sql_top_sales) == 10
    assert list(sql_top_sales["product_id"]) == list(pd_top_sales["product_id"])
    assert list(sql_top_sales["total_orders"]) == list(pd_top_sales["total_orders"])
    assert np.allclose(sql_top_sales["units_sold"], pd_top_sales["units_sold"], atol=1e-6)
    assert np.allclose(sql_top_sales["total_sales"], pd_top_sales["total_sales"], atol=0.02)

    # 2. Top 10 by units sold
    sql_top_units = pd.read_csv(sql_units_path, dtype={"product_id": "string"})
    pd_top_units = _compute_top_10_products_pandas(clean_df, sort_by="units_sold")

    assert len(sql_top_units) == 10
    assert list(sql_top_units["product_id"]) == list(pd_top_units["product_id"])
    assert np.allclose(sql_top_units["units_sold"], pd_top_units["units_sold"], atol=1e-6)
    assert np.allclose(sql_top_units["total_sales"], pd_top_units["total_sales"], atol=0.02)


def test_monthly_trend_sql_matches_pandas() -> None:
    root = get_project_root()
    clean_path = root / "data" / "processed" / "sales_clean.csv"
    sql_monthly_path = root / "reports" / "sql_outputs" / "monthly_trend.csv"

    if not clean_path.exists() or not sql_monthly_path.exists():
        pytest.skip("Clean CSV or exported SQL monthly snapshot not present in this environment.")

    clean_df = _load_clean_csv(clean_path)
    sql_monthly = pd.read_csv(sql_monthly_path, dtype={"year_month": "string"})
    pd_monthly = _compute_monthly_trend_pandas(clean_df)

    assert len(sql_monthly) == len(pd_monthly)
    assert list(sql_monthly["year_month"]) == list(pd_monthly["year_month"])
    assert list(sql_monthly["line_count"]) == list(pd_monthly["line_count"])
    assert list(sql_monthly["total_orders"]) == list(pd_monthly["total_orders"])
    assert np.allclose(sql_monthly["units_sold"], pd_monthly["units_sold"], atol=1e-6)
    assert np.allclose(sql_monthly["total_sales"], pd_monthly["total_sales"], atol=0.02)
    assert np.allclose(sql_monthly["avg_order_value"], pd_monthly["avg_order_value"], atol=0.02)
    assert np.allclose(sql_monthly["running_total_sales"], pd_monthly["running_total_sales"], atol=0.05)
    assert np.allclose(sql_monthly["moving_avg_3m_sales"], pd_monthly["moving_avg_3m_sales"], atol=0.05)

    # First month has NaN MoM growth; remaining months match within 0.01 percentage points
    assert pd.isna(sql_monthly["mom_growth_pct"].iloc[0])
    assert pd.isna(pd_monthly["mom_growth_pct"].iloc[0])
    assert np.allclose(
        sql_monthly["mom_growth_pct"].iloc[1:],
        pd_monthly["mom_growth_pct"].iloc[1:],
        atol=0.01,
    )


@pytest.mark.integration
def test_oracle_views_and_queries_live_integration() -> None:
    """Verify all 7 Oracle views and analysis queries execute live and match pandas."""
    from src.oracle_loader import get_oracle_connection

    clean_path = get_project_root() / "data" / "processed" / "sales_clean.csv"
    clean_df = _load_clean_csv(clean_path)

    with get_oracle_connection(as_system=False) as conn:
        view_counts = verify_views(conn)
        assert set(view_counts.keys()) == set(REQUIRED_VIEWS)
        assert view_counts["VW_SALES_DETAIL"] == len(clean_df)
        assert view_counts["VW_KPI_SUMMARY"] == 1

        query_results = run_analysis_queries(conn)
        assert len(query_results) >= 11

        sql_top10 = query_to_dataframe(
            conn,
            "SELECT product_id, total_orders, units_sold, total_sales "
            "FROM VW_TOP_PRODUCTS WHERE sales_rank <= 10 ORDER BY sales_rank ASC, product_id ASC "
            "FETCH FIRST 10 ROWS ONLY",
        )
        sql_monthly = query_to_dataframe(
            conn,
            "SELECT year_month, line_count, total_orders, units_sold, total_sales, "
            "mom_growth_pct, running_total_sales, moving_avg_3m_sales "
            "FROM VW_MONTHLY_TREND ORDER BY year ASC, month_no ASC",
        )

    pd_top10 = _compute_top_10_products_pandas(clean_df, sort_by="total_sales")
    pd_monthly = _compute_monthly_trend_pandas(clean_df)

    assert list(sql_top10["product_id"].astype("string")) == list(pd_top10["product_id"])
    assert np.allclose(sql_top10["total_sales"], pd_top10["total_sales"], atol=0.02)
    assert list(sql_monthly["year_month"].astype("string")) == list(pd_monthly["year_month"])
    assert np.allclose(sql_monthly["total_sales"], pd_monthly["total_sales"], atol=0.02)
