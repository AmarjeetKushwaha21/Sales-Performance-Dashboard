"""Automated consistency checks for the Phase 9 Power BI Build Kit."""

from __future__ import annotations

import json
import re
from pathlib import Path

from src.sql_analysis import REQUIRED_VIEWS
from src.utils import get_project_root


def _powerbi_dir() -> Path:
    return get_project_root() / "powerbi"


def _parse_dax_measure_names(dax_text: str) -> set[str]:
    names: set[str] = set()
    for line in dax_text.splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("//"):
            continue
        match = re.match(r"^([A-Za-z0-9 %()_-]+?)\s*=\s*$", stripped)
        if match:
            names.add(match.group(1).strip())
    return names


def test_powerbi_kit_files_and_valid_theme_json() -> None:
    pbi = _powerbi_dir()
    expected_files = (
        "README_powerbi.md",
        "data_model.md",
        "measures.dax",
        "report_layout_spec.md",
        "theme.json",
        "build_checklist.md",
        "screenshot_checklist.md",
        "queries_oracle.pq",
        "queries_csv_fallback.pq",
    )
    for fname in expected_files:
        assert (pbi / fname).exists(), f"Missing Power BI kit file: {fname}"

    theme = json.loads((pbi / "theme.json").read_text(encoding="utf-8"))
    assert len(theme["dataColors"]) >= 6
    assert theme["background"].upper() == "#FFFFFF"
    for corporate_hex in ("#17365D", "#2878B5", "#20A39E"):
        assert corporate_hex in [c.upper() for c in theme["dataColors"]]
    for key in ("background", "foreground", "good", "neutral", "bad", "textClasses"):
        assert key in theme


def test_every_kpi_and_layout_measure_exists_in_dax() -> None:
    pbi = _powerbi_dir()
    dax_text = (pbi / "measures.dax").read_text(encoding="utf-8")
    layout_text = (pbi / "report_layout_spec.md").read_text(encoding="utf-8")
    dax_measures = _parse_dax_measure_names(dax_text)

    required_measures = {
        "Total Sales",
        "Total Orders",
        "Units Sold",
        "Avg Order Value",
        "Unique Customers",
        "Sales LY",
        "Sales MoM %",
        "Region Share %",
        "Return Rate %",
        "Row Count (Recon)",
        "Total Sales (Recon)",
    }
    assert required_measures.issubset(dax_measures)

    # Every [Measure] referenced in report_layout_spec.md (excluding Table[Col] references) must exist
    referenced = set(re.findall(r"(?<![A-Za-z0-9_])\[([A-Za-z0-9 %()_-]+)\]", layout_text))
    missing = referenced - dax_measures
    assert not missing, f"Measures in report_layout_spec.md missing from measures.dax: {missing}"


def test_dax_references_only_real_oracle_columns_and_excludes_profit_or_inr() -> None:
    pbi = _powerbi_dir()
    dax_text = (pbi / "measures.dax").read_text(encoding="utf-8")

    # Verify no Profit Margin DAX measure or INR currency assumption
    dax_measures = _parse_dax_measure_names(dax_text)
    assert "Profit Margin %" not in dax_measures
    for fname in ("README_powerbi.md", "data_model.md", "measures.dax", "report_layout_spec.md"):
        content = (pbi / fname).read_text(encoding="utf-8")
        assert "₹" not in content

    allowed_columns = {
        "VW_SALES_DETAIL": {
            "sales_key", "order_id", "order_line_no", "date_key", "full_date",
            "year", "quarter", "month_no", "month_name", "year_month",
            "week_of_year", "day_of_week", "is_weekend", "product_key",
            "product_id", "product_name", "category", "sub_category",
            "customer_key", "customer_id", "customer_name", "segment",
            "region_key", "region", "country", "state", "city", "postal_code",
            "quantity", "unit_price", "discount", "sales_amount", "profit",
            "is_return_flag", "source_row_id", "load_batch_id",
        },
        "DIM_DATE": {
            "date_key", "full_date", "year", "quarter", "month_no",
            "month_name", "year_month", "week_of_year", "day_of_week", "is_weekend",
        },
        "DQ_REJECTS": {
            "reject_id", "source_row_id", "reject_reason", "order_id",
            "order_date", "sales_amount", "product_id", "product_name",
            "quantity", "unit_price", "customer_id", "country", "region",
            "segment", "category", "sub_category", "discount", "load_batch_id", "loaded_at",
        },
    }

    for table, col in re.findall(r"([A-Z_]+)\[([a-z0-9_]+)\]", dax_text):
        assert table in allowed_columns, f"Unexpected table in DAX: {table}"
        assert col in allowed_columns[table], f"Non-existent column {table}[{col}] in DAX"


def test_all_seven_views_documented_and_powerbi_values_still_pending() -> None:
    pbi = _powerbi_dir()
    readme = (pbi / "README_powerbi.md").read_text(encoding="utf-8")
    model = (pbi / "data_model.md").read_text(encoding="utf-8")

    for view_name in REQUIRED_VIEWS:
        assert view_name in readme, f"{view_name} missing from README_powerbi.md"
        assert view_name in model, f"{view_name} missing from data_model.md"

    pbi_values = json.loads(
        (get_project_root() / "reports" / "powerbi_values.json").read_text(encoding="utf-8")
    )
    assert pbi_values["status"] == "PENDING"
    assert all(v is None for v in pbi_values["overall"].values())
