"""Unit, reconciliation, chart, and navigation tests for the Streamlit dashboard."""

from __future__ import annotations

import datetime as dt
import io
from pathlib import Path
from unittest.mock import MagicMock, patch

import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq
import pytest
import requests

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
from src.optimize_dataset import export_clean_parquet, optimize_sales_dataframe, validate_csv_vs_parquet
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


def test_oracle_first_fallback_sanitizes_secrets(tmp_path: Path) -> None:
    config_dir = tmp_path / "config"
    config_dir.mkdir(parents=True)
    (config_dir / "config.yaml").write_text(
        "paths:\n"
        "  processed_file: data/processed/sales_clean.csv\n"
        "  processed_parquet_file: data/processed/sales_clean.parquet\n",
        encoding="utf-8",
    )
    csv_path = tmp_path / "data" / "processed" / "sales_clean.csv"
    csv_path.parent.mkdir(parents=True)
    _sample_sales_df().to_csv(csv_path, index=False)

    with (
        patch("dashboard.data_loader._oracle_credentials_configured", return_value=True),
        patch("dashboard.data_loader._load_sales_from_oracle", return_value=_sample_sales_df()),
    ):
        df_ora, meta_ora = load_sales_dataset.__wrapped__(root_str=str(tmp_path), prefer_oracle=True)
        assert meta_ora.is_oracle
        assert meta_ora.detail_source == "VW_SALES_DETAIL"
        assert len(df_ora) == 5

    with (
        patch("dashboard.data_loader._oracle_credentials_configured", return_value=True),
        patch(
            "dashboard.data_loader._load_sales_from_oracle",
            side_effect=ConnectionError("secret-password-must-not-leak"),
        ),
        patch("dashboard.data_loader.get_remote_parquet_url", return_value=None),
    ):
        df_fb, meta_fb = load_sales_dataset.__wrapped__(root_str=str(tmp_path), prefer_oracle=True)
        assert not meta_fb.is_oracle
        assert meta_fb.fallback_reason is not None
        assert "secret-password-must-not-leak" not in meta_fb.fallback_reason
        assert len(df_fb) == 5


def test_data_loader_priority_remote_parquet_local_parquet_and_csv(tmp_path: Path) -> None:
    config_dir = tmp_path / "config"
    config_dir.mkdir(parents=True)
    (config_dir / "config.yaml").write_text(
        "paths:\n"
        "  processed_file: data/processed/sales_clean.csv\n"
        "  processed_parquet_file: data/processed/sales_clean.parquet\n",
        encoding="utf-8",
    )

    sample = _sample_sales_df()
    # Add columns needed by optimize_sales_dataframe
    opt_input = sample.copy()
    opt_input["source_row_id"] = range(1, len(opt_input) + 1)
    opt_input["discount"] = 0.0
    opt_input["is_outlier_flag"] = 0
    opt_input["customer_name"] = pd.NA
    opt_input["state"] = pd.NA
    opt_input["city"] = pd.NA
    opt_input["postal_code"] = pd.NA
    opt_input["profit"] = pd.NA
    opt_input["order_id"] = ["00536365", "536366", "C536367", "536368", "536369"]  # leading zero check

    csv_path = tmp_path / "data" / "processed" / "sales_clean.csv"
    pq_path = tmp_path / "data" / "processed" / "sales_clean.parquet"
    csv_path.parent.mkdir(parents=True)
    opt_input.to_csv(csv_path, index=False)

    # Export & validate Parquet preservation (leading zero order_id, dtypes, nulls, metrics)
    stats = export_clean_parquet(csv_path, pq_path)
    assert stats["csv_rows"] == stats["parquet_rows"] == 5
    reconciled = validate_csv_vs_parquet(csv_path, pq_path)
    assert reconciled["reconciliation_status"] == "PASS"

    # Priority 3: Local Parquet preferred over CSV when Oracle/Remote unconfigured
    with (
        patch("dashboard.data_loader._oracle_credentials_configured", return_value=False),
        patch("dashboard.data_loader.get_remote_parquet_url", return_value=None),
    ):
        df_pq, meta_pq = load_sales_dataset.__wrapped__(root_str=str(tmp_path))
        assert "Local Parquet" in meta_pq.source_mode
        assert df_pq["order_id"].iloc[0] == "00536365"

    # Priority 4: Local CSV fallback when prefer_parquet=False or Parquet missing/corrupt
    pq_path.write_bytes(b"NOT_A_VALID_PARQUET_FILE")
    with (
        patch("dashboard.data_loader._oracle_credentials_configured", return_value=False),
        patch("dashboard.data_loader.get_remote_parquet_url", return_value=None),
    ):
        df_csv, meta_csv = load_sales_dataset.__wrapped__(root_str=str(tmp_path))
        assert "Local CSV" in meta_csv.source_mode
        assert meta_csv.fallback_reason is not None

    # Priority 2: Valid Remote Parquet overrides Local Parquet & strips query tokens from UI metadata
    buf = io.BytesIO()
    pq.write_table(pa.Table.from_pandas(optimize_sales_dataframe(opt_input), preserve_index=False), buf, compression="snappy")
    mock_resp = MagicMock()
    mock_resp.content = buf.getvalue()
    mock_resp.raise_for_status.return_value = None

    with (
        patch("dashboard.data_loader._oracle_credentials_configured", return_value=False),
        patch("dashboard.data_loader.get_remote_parquet_url", return_value="https://example.com/sales_clean.parquet?token=SUPERSECRET"),
        patch("dashboard.data_loader.requests.get", return_value=mock_resp),
    ):
        df_rem, meta_rem = load_sales_dataset.__wrapped__(root_str=str(tmp_path))
        assert "Remote Parquet" in meta_rem.source_mode
        assert meta_rem.detail_source == "example.com/sales_clean.parquet"
        assert "SUPERSECRET" not in meta_rem.detail_source
        assert len(df_rem) == 5

    # Remote network timeout / HTTP 404 / invalid Parquet bytes -> graceful CSV fallback without leaking secret URL
    pq_path.unlink(missing_ok=True)
    for exc in (
        requests.Timeout("https://example.com/sales_clean.parquet?token=SUPERSECRET"),
        requests.HTTPError("404 Not Found for https://example.com/?token=SUPERSECRET"),
    ):
        with (
            patch("dashboard.data_loader._oracle_credentials_configured", return_value=False),
            patch("dashboard.data_loader.get_remote_parquet_url", return_value="https://example.com/sales_clean.parquet?token=SUPERSECRET"),
            patch("dashboard.data_loader.requests.get", side_effect=exc),
        ):
            df_fb, meta_fb = load_sales_dataset.__wrapped__(root_str=str(tmp_path))
            assert "Local CSV" in meta_fb.source_mode
            assert "SUPERSECRET" not in (meta_fb.fallback_reason or "")
            assert len(df_fb) == 5

    # Invalid remote Parquet magic bytes -> handled safely
    bad_resp = MagicMock()
    bad_resp.content = b"<html>404</html>"
    bad_resp.raise_for_status.return_value = None
    with (
        patch("dashboard.data_loader._oracle_credentials_configured", return_value=False),
        patch("dashboard.data_loader.get_remote_parquet_url", return_value="https://example.com/bad.parquet?token=SECRET"),
        patch("dashboard.data_loader.requests.get", return_value=bad_resp),
    ):
        df_bad_fb, meta_bad_fb = load_sales_dataset.__wrapped__(root_str=str(tmp_path))
        assert "Local CSV" in meta_bad_fb.source_mode
        assert "SECRET" not in (meta_bad_fb.fallback_reason or "")

    # Missing all local files + failed remote -> sanitized DataSourceError
    csv_path.unlink()
    with (
        patch("dashboard.data_loader._oracle_credentials_configured", return_value=False),
        patch("dashboard.data_loader.get_remote_parquet_url", return_value=None),
    ):
        with pytest.raises(DataSourceError):
            load_sales_dataset.__wrapped__(root_str=str(tmp_path))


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


def test_cloud_local_parquet_only_mode_without_csv_or_rejects(tmp_path: Path) -> None:
    """Simulate Streamlit Community Cloud: only config + sales_clean.parquet + reports exist."""
    config_dir = tmp_path / "config"
    config_dir.mkdir(parents=True)
    (config_dir / "config.yaml").write_text(
        "paths:\n"
        "  processed_file: data/processed/sales_clean.csv\n"
        "  processed_parquet_file: data/processed/sales_clean.parquet\n"
        "  quarantine_file: data/quarantine/rejects.csv\n",
        encoding="utf-8",
    )
    pq_path = tmp_path / "data" / "processed" / "sales_clean.parquet"
    pq_path.parent.mkdir(parents=True)
    opt_input = _sample_sales_df().copy()
    opt_input["source_row_id"] = range(1, len(opt_input) + 1)
    opt_input["discount"] = 0.0
    opt_input["is_outlier_flag"] = 0
    opt_input["customer_name"] = pd.NA
    opt_input["state"] = pd.NA
    opt_input["city"] = pd.NA
    opt_input["postal_code"] = pd.NA
    opt_input["profit"] = pd.NA
    pq.write_table(pa.Table.from_pandas(optimize_sales_dataframe(opt_input), preserve_index=False), pq_path, compression="snappy")

    with (
        patch("dashboard.data_loader._oracle_credentials_configured", return_value=False),
        patch("dashboard.data_loader.get_remote_parquet_url", return_value=None),
    ):
        df, meta = load_sales_dataset.__wrapped__(root_str=str(tmp_path), prefer_oracle=True)
        assert not meta.is_oracle
        assert meta.detail_source == "data/processed/sales_clean.parquet"
        assert len(df) == 5
        quality = load_quality_artifacts.__wrapped__(root_str=str(tmp_path))
        assert quality["rejects_df"].empty


def test_reconciliation_report_parser_and_sql_snapshots_exist() -> None:
    quality = load_quality_artifacts()
    summary = parse_reconciliation_status(quality["reconciliation_md"])
    assert summary["pass_count"] >= 31
    assert summary["fail_count"] == 0
    assert summary["csv_oracle_status"] == "PASS"


def test_dashboard_reconciles_with_verified_sql_outputs() -> None:
    """Compare dynamic dashboard calculations on Parquet & CSV against Phase 7 Oracle SQL CSVs."""
    root = get_project_root()
    clean_csv = root / "data" / "processed" / "sales_clean.csv"
    clean_pq = root / "data" / "processed" / "sales_clean.parquet"
    if not clean_csv.exists():
        pytest.skip("data/processed/sales_clean.csv not generated in clean-clone/CI environment")

    # Verify both Local Parquet (if built) and Local CSV reconcile 1:1
    modes_to_check = [(False, "data/processed/sales_clean.csv")]
    if clean_pq.exists():
        modes_to_check.insert(0, (True, "data/processed/sales_clean.parquet"))

    snapshots = load_sql_snapshots(root_str=str(root))
    sql_kpi = snapshots["kpi_summary"].iloc[0]
    sql_monthly = snapshots["monthly_trend"]
    sql_region = snapshots["region_performance"]
    sql_top_sales = snapshots["top_10_products_by_sales"]
    sql_top_units = snapshots["top_10_products_by_units"]

    for prefer_pq, expected_source in modes_to_check:
        df, meta = load_sales_dataset.__wrapped__(
            root_str=str(root),
            prefer_oracle=False,
            prefer_remote=False,
            prefer_parquet=prefer_pq,
        )
        assert meta.detail_source == expected_source

        # 1. Core KPI parity
        kpis = compute_kpis(df)
        assert kpis["row_count"] == int(sql_kpi["total_lines"]) == 534129
        assert kpis["total_sales"] == pytest.approx(float(sql_kpi["total_sales"]), abs=0.01)
        assert kpis["total_orders"] == int(sql_kpi["total_orders"]) == 23796
        assert kpis["units_sold"] == int(sql_kpi["units_sold"]) == 5296860
        assert kpis["unique_customers"] == int(sql_kpi["unique_customers"]) == 4371
        assert kpis["return_lines"] == int(sql_kpi["return_lines"]) == 9251

        # 2. Monthly sales parity (including filtered category observed=True check)
        monthly = compute_monthly_trend(df)
        assert list(monthly["year_month"]) == list(sql_monthly["year_month"])
        for got, exp in zip(monthly["total_sales"], sql_monthly["total_sales"]):
            assert got == pytest.approx(float(exp), abs=0.05)

        filtered_eu = filter_sales_data(df, regions=["Europe"])
        reg_eu = compute_regional_performance(filtered_eu)
        assert list(reg_eu["region"]) == ["Europe"]

        # 3. Region-wise sales parity
        region = compute_regional_performance(df)
        assert list(region["region"]) == list(sql_region["region"])
        for got, exp in zip(region["total_sales"], sql_region["total_sales"]):
            assert got == pytest.approx(float(exp), abs=0.05)

        # 4. Top 10 products parity (sales & units)
        prods = compute_product_rankings(df, top_n=10)
        assert list(prods["by_sales"]["product_id"]) == list(sql_top_sales["product_id"].astype(str))
        assert list(prods["by_units"]["product_id"]) == list(sql_top_units["product_id"].astype(str))
