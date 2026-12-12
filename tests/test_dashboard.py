"""Unit, reconciliation, chart, and navigation tests for the Streamlit dashboard."""

from __future__ import annotations

import datetime as dt
from pathlib import Path
from unittest.mock import patch

import pandas as pd
import pytest

from dashboard.calculations import (
    compute_country_performance,
    compute_customer_analysis,
    compute_kpis,
    compute_monthly_trend,
    compute_product_rankings,
    compute_regional_performance,
    compute_returns_summary,
    compute_sales_composition,
    filter_sales_data,
    get_peak_and_lowest_months,
    parse_reconciliation_status,
)
from dashboard.components import (
    format_number,
    format_percent,
    make_donut_chart,
    make_horizontal_bar_chart,
    make_line_chart,
    make_vertical_bar_chart,
)
from dashboard.config import NAV_PAGES
from dashboard.data_loader import (
    DataSourceError,
    SourceMetadata,
    load_quality_artifacts,
    load_sales_dataset,
    load_sql_snapshots,
    normalize_sales_schema,
)
from dashboard.pages.product_analysis import _make_volume_vs_revenue_scatter
from src.utils import get_project_root


def _sample_sales_df() -> pd.DataFrame:
    """Create a representative synthetic order-line DataFrame (including returns and UNKNOWN customers)."""
    return normalize_sales_schema(
        pd.DataFrame(
            [
                {
                    "order_id": "536365",
                    "order_line_no": 1,
                    "order_date": "2010-12-01 08:26:00",
                    "year": 2010,
                    "month": 12,
                    "year_month": "2010-12",
                    "product_id": "85123A",
                    "product_name": "WHITE HANGING HEART",
                    "category": "General Retail",
                    "sub_category": "Unspecified",
                    "customer_id": "17850",
                    "segment": "Unknown",
                    "region": "United Kingdom",
                    "country": "United Kingdom",
                    "quantity": 6,
                    "unit_price": 2.55,
                    "sales_amount": 15.30,
                    "is_return_flag": 0,
                },
                {
                    "order_id": "536366",
                    "order_line_no": 1,
                    "order_date": "2011-01-15 10:00:00",
                    "year": 2011,
                    "month": 1,
                    "year_month": "2011-01",
                    "product_id": "22423",
                    "product_name": "REGENCY CAKESTAND",
                    "category": "General Retail",
                    "sub_category": "Unspecified",
                    "customer_id": "",  # missing -> UNKNOWN
                    "segment": "Unknown",
                    "region": "Europe",
                    "country": "Germany",
                    "quantity": 10,
                    "unit_price": 10.00,
                    "sales_amount": 100.00,
                    "is_return_flag": 0,
                },
                {
                    "order_id": "C536367",
                    "order_line_no": 1,
                    "order_date": "2011-01-20 12:00:00",
                    "year": 2011,
                    "month": 1,
                    "year_month": "2011-01",
                    "product_id": "22423",
                    "product_name": "REGENCY CAKESTAND",
                    "category": "General Retail",
                    "sub_category": "Unspecified",
                    "customer_id": "13047",
                    "segment": "Unknown",
                    "region": "Europe",
                    "country": "France",
                    "quantity": -2,
                    "unit_price": 10.00,
                    "sales_amount": -20.00,
                    "is_return_flag": 1,
                },
                {
                    "order_id": "536368",
                    "order_line_no": 1,
                    "order_date": "2011-02-05 09:30:00",
                    "year": 2011,
                    "month": 2,
                    "year_month": "2011-02",
                    "product_id": "22197",
                    "product_name": "POPCORN HOLDER",
                    "category": "General Retail",
                    "sub_category": "Unspecified",
                    "customer_id": "12583",
                    "segment": "Unknown",
                    "region": "Asia-Pacific",
                    "country": "Australia",
                    "quantity": 20,
                    "unit_price": 1.50,
                    "sales_amount": 30.00,
                    "is_return_flag": 0,
                },
                {
                    "order_id": "536369",
                    "order_line_no": 1,
                    "order_date": "2011-02-10 14:15:00",
                    "year": 2011,
                    "month": 2,
                    "year_month": "2011-02",
                    "product_id": "84077",
                    "product_name": "WORLD WAR 2 GLIDERS",
                    "category": "General Retail",
                    "sub_category": "Unspecified",
                    "customer_id": "15000",
                    "segment": "Unknown",
                    "region": "United Kingdom",
                    "country": "United Kingdom",
                    "quantity": 50,
                    "unit_price": 0.50,
                    "sales_amount": 25.00,
                    "is_return_flag": 0,
                },
            ]
        )
    )


def test_normalize_schema_supports_oracle_and_missing_values() -> None:
    oracle_like = pd.DataFrame(
        [
            {
                "order_id": "1001",
                "full_date": "2011-05-10",
                "year": 2011,
                "month_no": 5,
                "year_month": "2011-05",
                "product_id": "SKU1",
                "product_name": None,
                "category": "General Retail",
                "sub_category": "Unspecified",
                "customer_id": None,
                "segment": "Unknown",
                "region": "Europe",
                "country": "Germany",
                "quantity": 3,
                "unit_price": 4.0,
                "sales_amount": 12.0,
                "is_return_flag": None,
            }
        ]
    )
    normalized = normalize_sales_schema(oracle_like)
    assert "order_date" in normalized.columns
    assert "month" in normalized.columns
    assert normalized.loc[0, "customer_id"] == "UNKNOWN"
    assert normalized.loc[0, "product_name"] == "Unknown Product"
    assert int(normalized.loc[0, "is_return_flag"]) == 0


def test_data_loader_oracle_fallback_and_missing_source_error(tmp_path: Path) -> None:
    # Missing CSV and no Oracle creds -> explicit DataSourceError
    config_dir = tmp_path / "config"
    config_dir.mkdir(parents=True)
    (config_dir / "config.yaml").write_text(
        "paths:\n  processed_file: data/processed/missing.csv\n",
        encoding="utf-8",
    )
    with patch("dashboard.data_loader._oracle_credentials_configured", return_value=False):
        with pytest.raises(DataSourceError):
            load_sales_dataset.__wrapped__(root_str=str(tmp_path), prefer_oracle=True)

    # Valid CSV fallback when Oracle raises connection error -> sanitized metadata without secrets
    csv_path = tmp_path / "data" / "processed" / "sales_clean.csv"
    csv_path.parent.mkdir(parents=True)
    _sample_sales_df().to_csv(csv_path, index=False)
    (config_dir / "config.yaml").write_text(
        "paths:\n  processed_file: data/processed/sales_clean.csv\n",
        encoding="utf-8",
    )
    with (
        patch("dashboard.data_loader._oracle_credentials_configured", return_value=True),
        patch(
            "dashboard.data_loader._load_sales_from_oracle",
            side_effect=ConnectionError("secret-password-must-not-leak"),
        ),
    ):
        df, meta = load_sales_dataset.__wrapped__(root_str=str(tmp_path), prefer_oracle=True)
        assert len(df) == 5
        assert not meta.is_oracle
        assert meta.fallback_reason is not None
        assert "secret-password-must-not-leak" not in meta.fallback_reason


def test_kpi_filtering_and_empty_dataset_handling() -> None:
    df = _sample_sales_df()
    kpis = compute_kpis(df)
    assert kpis["row_count"] == 5
    assert kpis["total_sales"] == pytest.approx(150.30, abs=1e-6)
    assert kpis["total_orders"] == 5
    assert kpis["units_sold"] == 84
    assert kpis["unique_customers"] == 4  # excludes UNKNOWN on order 536366
    assert kpis["return_lines"] == 1
    assert kpis["return_rate_pct"] == pytest.approx(20.0, abs=1e-3)
    assert kpis["return_sales_amount"] == pytest.approx(-20.0, abs=1e-6)

    europe_no_ret = filter_sales_data(
        df,
        start_date=dt.date(2011, 1, 1),
        end_date=dt.date(2011, 1, 31),
        regions=["Europe"],
        exclude_returns=True,
    )
    assert len(europe_no_ret) == 1
    assert float(europe_no_ret["sales_amount"].iloc[0]) == pytest.approx(100.0)

    empty = filter_sales_data(df, regions=["NonExistentRegion"])
    assert empty.empty
    empty_kpis = compute_kpis(empty)
    assert empty_kpis["row_count"] == 0
    assert empty_kpis["total_sales"] == 0.0
    assert empty_kpis["avg_order_value"] is None
    assert compute_monthly_trend(empty).empty
    assert get_peak_and_lowest_months(compute_monthly_trend(empty))["peak"] is None
    assert compute_regional_performance(empty).empty
    assert compute_country_performance(empty).empty
    assert compute_product_rankings(empty)["total_skus"] == 0
    assert compute_customer_analysis(empty)["unique_customers"] == 0
    assert compute_returns_summary(empty)["return_lines"] == 0


def test_charts_and_formatters_work_cleanly() -> None:
    df = _sample_sales_df()
    monthly = compute_monthly_trend(df)
    reg = compute_regional_performance(df)
    prods = compute_product_rankings(df, top_n=5)
    comp = compute_sales_composition(df)

    assert format_number(12345.678, 2) == "12,345.68"
    assert format_number(None) == "N/A"
    assert format_percent(12.345, 2, signed=True) == "+12.35%"
    assert format_percent(None) == "N/A"

    fig_line = make_line_chart(
        monthly, "year_month", "total_sales", "Monthly Sales", "Net Sales", secondary_y_col="moving_avg_3m_sales"
    )
    fig_hbar = make_horizontal_bar_chart(reg, "region", "total_sales", "Regions", "Net Sales")
    fig_vbar = make_vertical_bar_chart(monthly.dropna(subset=["mom_growth_pct"]), "year_month", "mom_growth_pct", "MoM", "%")
    fig_donut = make_donut_chart(comp["composition_df"], "component", "sales_amount", "Composition")
    fig_scatter = _make_volume_vs_revenue_scatter(prods["all_products"])

    assert len(fig_line.data) == 2
    assert len(fig_hbar.data) == 1
    assert len(fig_vbar.data) == 1
    assert len(fig_donut.data) == 1
    assert len(fig_scatter.data) == 1


def test_dashboard_navigation_and_pages_via_apptest() -> None:
    from streamlit.testing.v1 import AppTest

    sample_df = _sample_sales_df()
    meta = SourceMetadata(
        source_mode="CSV Fallback (Test Fixture)",
        detail_source="tests/fixture",
        is_oracle=False,
    )
    snapshots = load_sql_snapshots()
    quality_artifacts = load_quality_artifacts()

    with (
        patch("dashboard.app.load_sales_dataset", return_value=(sample_df, meta)),
        patch("dashboard.app.load_sql_snapshots", return_value=snapshots),
        patch("dashboard.app.load_quality_artifacts", return_value=quality_artifacts),
    ):
        at = AppTest.from_file(str(get_project_root() / "dashboard" / "app.py"), default_timeout=20)
        at.run()
        assert not at.exception

        for page in NAV_PAGES:
            at.sidebar.radio[0].set_value(page["label"]).run()
            assert not at.exception, f"Exception on page {page['label']}: {at.exception}"

        # Exercise sidebar region filter + return exclusion + Clear Filters callback
        at.sidebar.multiselect[0].select("Europe").run()
        assert not at.exception
        at.sidebar.checkbox[0].check().run()
        assert not at.exception
        at.sidebar.button[0].click().run()
        assert not at.exception


def test_streamlit_no_duplicate_nav_configuration() -> None:
    root = get_project_root()
    toml_text = (root / ".streamlit" / "config.toml").read_text(encoding="utf-8")
    css_text = (root / "dashboard" / "assets" / "style.css").read_text(encoding="utf-8")
    assert "showSidebarNavigation = false" in toml_text
    assert '[data-testid="stSidebarNav"]' in css_text


def test_reconciliation_report_parser_and_sql_snapshots_exist() -> None:
    quality = load_quality_artifacts()
    summary = parse_reconciliation_status(quality["reconciliation_md"])
    assert summary["pass_count"] >= 31
    assert summary["fail_count"] == 0
    assert summary["csv_oracle_status"] == "PASS"


def test_dashboard_reconciles_with_verified_sql_outputs() -> None:
    """Compare dynamic dashboard calculations on sales_clean.csv against Phase 7 Oracle SQL CSVs."""
    root = get_project_root()
    clean_path = root / "data" / "processed" / "sales_clean.csv"
    if not clean_path.exists():
        pytest.skip("data/processed/sales_clean.csv not generated in clean-clone/CI environment")

    df, meta = load_sales_dataset(root_str=str(root), prefer_oracle=False)
    assert meta.detail_source == "data/processed/sales_clean.csv"

    snapshots = load_sql_snapshots(root_str=str(root))
    sql_kpi = snapshots["kpi_summary"].iloc[0]
    sql_monthly = snapshots["monthly_trend"]
    sql_region = snapshots["region_performance"]
    sql_top_sales = snapshots["top_10_products_by_sales"]
    sql_top_units = snapshots["top_10_products_by_units"]

    # 1. Core KPI parity
    kpis = compute_kpis(df)
    assert kpis["row_count"] == int(sql_kpi["total_lines"]) == 534129
    assert kpis["total_sales"] == pytest.approx(float(sql_kpi["total_sales"]), abs=0.01)
    assert kpis["total_orders"] == int(sql_kpi["total_orders"]) == 23796
    assert kpis["units_sold"] == int(sql_kpi["units_sold"]) == 5296860
    assert kpis["unique_customers"] == int(sql_kpi["unique_customers"]) == 4371
    assert kpis["return_lines"] == int(sql_kpi["return_lines"]) == 9251

    # 2. Monthly sales parity
    monthly = compute_monthly_trend(df)
    assert list(monthly["year_month"]) == list(sql_monthly["year_month"])
    for got, exp in zip(monthly["total_sales"], sql_monthly["total_sales"]):
        assert got == pytest.approx(float(exp), abs=0.05)

    # 3. Region-wise sales parity
    region = compute_regional_performance(df)
    assert list(region["region"]) == list(sql_region["region"])
    for got, exp in zip(region["total_sales"], sql_region["total_sales"]):
        assert got == pytest.approx(float(exp), abs=0.05)

    # 4. Top 10 products parity (sales & units)
    prods = compute_product_rankings(df, top_n=10)
    assert list(prods["by_sales"]["product_id"]) == list(sql_top_sales["product_id"].astype(str))
    assert list(prods["by_units"]["product_id"]) == list(sql_top_units["product_id"].astype(str))
