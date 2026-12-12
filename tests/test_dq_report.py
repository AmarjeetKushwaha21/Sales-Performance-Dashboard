"""Unit tests for Phase 4 Data Quality report, scorecard, masking, and charts."""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
import yaml

from src.cleaning import clean_dataframe
from src.profiling import _mask_personal_value, generate_dq_report
from src.utils import load_column_mapping, load_config


def test_mask_personal_value() -> None:
    assert _mask_personal_value("17908") == "***08"
    assert _mask_personal_value("12") == "***"
    assert _mask_personal_value("UNKNOWN") == "UNKNOWN"
    assert _mask_personal_value(pd.NA) == ""
    assert _mask_personal_value("John Doe", full_mask=True) == "***"


def test_generate_dq_report_end_to_end(tmp_path: Path) -> None:
    cfg = load_config()
    mapping = load_column_mapping()

    raw = pd.DataFrame(
        {
            "InvoiceNo": ["536365", "536365", "C536379", "536368"],
            "StockCode": ["P1", "P1", "P2", "P3"],
            "Description": ["Item A", "Item A", None, "Item C"],
            "Quantity": [2, 2, -1, 3],
            "InvoiceDate": [
                "12/1/2010 8:26",
                "12/1/2010 8:26",
                "12/1/2010 9:41",
                "12/2/2010 10:00",
            ],
            "UnitPrice": [5.0, 5.0, 10.0, 0.0],
            "CustomerID": [17908.0, 17908.0, None, 14527.0],
            "Country": ["United Kingdom", "United Kingdom", "Germany", "Unspecified"],
        }
    )

    clean_df, rejected_df, summary = clean_dataframe(raw, cfg, mapping)
    summary["source_file"] = "sample.csv"
    summary["encoding_used"] = "utf-8"

    clean_csv = tmp_path / "sales_clean.csv"
    rejects_csv = tmp_path / "rejects.csv"
    clean_df.to_csv(clean_csv, index=False)
    rejected_df.to_csv(rejects_csv, index=False)

    profiling_json = tmp_path / "profiling_raw.json"
    profiling_payload = {
        "source_file": "sample.csv",
        "encoding_used": "utf-8",
        "row_count": 4,
        "column_count": 8,
        "columns": [
            {"column": "InvoiceNo", "dtype": "str", "null_count": 0, "null_pct": 0.0, "distinct_non_null": 3},
            {"column": "StockCode", "dtype": "str", "null_count": 0, "null_pct": 0.0, "distinct_non_null": 3},
            {"column": "Description", "dtype": "str", "null_count": 1, "null_pct": 25.0, "distinct_non_null": 2},
            {"column": "Quantity", "dtype": "int64", "null_count": 0, "null_pct": 0.0, "distinct_non_null": 3},
            {"column": "InvoiceDate", "dtype": "str", "null_count": 0, "null_pct": 0.0, "distinct_non_null": 3},
            {"column": "UnitPrice", "dtype": "float64", "null_count": 0, "null_pct": 0.0, "distinct_non_null": 3},
            {"column": "CustomerID", "dtype": "float64", "null_count": 1, "null_pct": 25.0, "distinct_non_null": 2},
            {"column": "Country", "dtype": "str", "null_count": 0, "null_pct": 0.0, "distinct_non_null": 3},
        ],
        "duplicates": {"exact_duplicate_rows_extra": 1},
        "numeric_summary": {
            "Quantity": {"negative_count": 1},
            "UnitPrice": {"negative_count": 0, "zero_count": 1},
        },
        "date_summary": {"InvoiceDate": {"combined_unparseable_count": 0}},
        "categorical_summary": {"Country": {"distinct_count": 3}},
    }
    profiling_json.write_text(json.dumps(profiling_payload), encoding="utf-8")

    baseline_json = tmp_path / "baseline.json"
    baseline_json.write_text(
        json.dumps({"source_file": "sample.csv", "encoding_used": "utf-8", "raw_row_count": 4, "raw_total_sales": summary["raw_total_sales"]}),
        encoding="utf-8",
    )

    summary_json = tmp_path / "cleaning_summary.json"
    summary_json.write_text(json.dumps(summary), encoding="utf-8")

    figures_dir = tmp_path / "figures"
    report_md = tmp_path / "data_quality_report.md"

    cfg["paths"]["processed_file"] = str(clean_csv)
    cfg["paths"]["quarantine_file"] = str(rejects_csv)
    cfg["paths"]["profiling_json_file"] = str(profiling_json)
    cfg["paths"]["baseline_file"] = str(baseline_json)
    cfg["paths"]["cleaning_summary_file"] = str(summary_json)
    cfg["paths"]["figures_dir"] = str(figures_dir)
    cfg["paths"]["dq_report_file"] = str(report_md)

    cfg_file = tmp_path / "config.yaml"
    cfg_file.write_text(yaml.safe_dump(cfg), encoding="utf-8")

    out_path = generate_dq_report(config_path=cfg_file)
    assert out_path.exists()
    content = out_path.read_text(encoding="utf-8")
    assert "Data Quality Scorecard" in content
    assert "DUP_EXACT" in content
    assert "BAD_AMOUNT" in content
    assert "***08" in content
    assert "17908" not in content

    for chart_name in (
        "null_percentage_by_column.png",
        "rejects_by_reason.png",
        "sales_before_vs_after.png",
        "dq_scorecard.png",
    ):
        assert (figures_dir / chart_name).exists()
