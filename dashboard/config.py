"""Central configuration, design tokens, schemas, and path helpers for the dashboard."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

from src.utils import get_project_root, load_config, resolve_path


@dataclass(frozen=True)
class ThemePalette:
    """Enterprise UI color palette and typography tokens."""

    background: str = "#F5F7FB"
    sidebar_bg: str = "#142D4E"
    primary: str = "#2878B5"
    secondary: str = "#20A39E"
    card_bg: str = "#FFFFFF"
    text: str = "#253247"
    muted_text: str = "#718096"
    border: str = "#E5EAF1"
    accent_amber: str = "#D97706"
    accent_danger: str = "#C0392B"
    font_family: str = "Inter, 'Segoe UI', sans-serif"
    chart_sequence: tuple[str, ...] = (
        "#2878B5",
        "#20A39E",
        "#142D4E",
        "#4A90E2",
        "#0F766E",
        "#D97706",
        "#C0392B",
        "#64748B",
    )


THEME = ThemePalette()

ORACLE_VIEWS: tuple[str, ...] = (
    "VW_SALES_DETAIL",
    "VW_KPI_SUMMARY",
    "VW_MONTHLY_TREND",
    "VW_TOP_PRODUCTS",
    "VW_REGION_PERFORMANCE",
    "VW_CATEGORY_PERFORMANCE",
    "VW_CUSTOMER_SEGMENTS",
)

# Canonical column set normalized identically across Oracle VW_SALES_DETAIL and sales_clean.csv
SALES_REQUIRED_COLUMNS: tuple[str, ...] = (
    "order_id",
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
    "sales_amount",
    "is_return_flag",
)

REJECTS_REQUIRED_COLUMNS: tuple[str, ...] = (
    "source_row_id",
    "reject_reason",
    "sales_amount",
)

SQL_SNAPSHOT_FILES: dict[str, str] = {
    "kpi_summary": "kpi_summary.csv",
    "monthly_trend": "monthly_trend.csv",
    "region_performance": "region_performance.csv",
    "region_country_rollup": "region_country_rollup.csv",
    "regional_ranking_by_year": "regional_ranking_by_year.csv",
    "category_performance": "category_performance.csv",
    "top_10_products_by_sales": "top_10_products_by_sales.csv",
    "top_10_products_by_units": "top_10_products_by_units.csv",
    "customer_quartiles_summary": "customer_quartiles_summary.csv",
    "customer_cohorts": "customer_cohorts.csv",
}

UNKNOWN_CUSTOMER_ID = "UNKNOWN"
PLACEHOLDER_CATEGORIES = frozenset({"General Retail"})
PLACEHOLDER_SUBCATEGORIES = frozenset({"Unspecified"})
PLACEHOLDER_SEGMENTS = frozenset({"Unknown"})
REMOTE_PARQUET_URL_ENV = "SALES_PARQUET_URL"
REMOTE_PARQUET_TIMEOUT_SEC = 30

NAV_PAGES: tuple[dict[str, str], ...] = (
    {"id": "overview", "label": "Executive Overview"},
    {"id": "sales_trends", "label": "Sales Trends"},
    {"id": "regional_analysis", "label": "Regional Analysis"},
    {"id": "product_analysis", "label": "Product Analysis"},
    {"id": "customer_analysis", "label": "Customer Analysis"},
    {"id": "data_quality", "label": "Data Quality & Insights"},
)


def get_dashboard_paths(root: Path | None = None) -> dict[str, Path]:
    """Resolve all data and report paths from config/config.yaml without hardcoding."""
    base = root or get_project_root()
    cfg: dict[str, Any] = load_config(base / "config" / "config.yaml")
    paths_cfg = cfg.get("paths", {})
    return {
        "root": base,
        "clean_csv": resolve_path(paths_cfg.get("processed_file", "data/processed/sales_clean.csv"), root=base),
        "clean_parquet": resolve_path(
            paths_cfg.get("processed_parquet_file", "data/processed/sales_clean.parquet"), root=base
        ),
        "rejects_csv": resolve_path(paths_cfg.get("quarantine_file", "data/quarantine/rejects.csv"), root=base),
        "cleaning_summary": resolve_path(
            paths_cfg.get("cleaning_summary_file", "reports/cleaning_summary.json"), root=base
        ),
        "baseline": resolve_path(paths_cfg.get("baseline_file", "reports/baseline.json"), root=base),
        "sql_outputs_dir": resolve_path(paths_cfg.get("sql_outputs_dir", "reports/sql_outputs"), root=base),
        "reconciliation_report": resolve_path("reports/reconciliation_report.md", root=base),
        "powerbi_values": resolve_path(
            paths_cfg.get("powerbi_values_file", "reports/powerbi_values.json"), root=base
        ),
        "business_insights": resolve_path("reports/business_insights.md", root=base),
    }
