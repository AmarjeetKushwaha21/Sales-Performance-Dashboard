"""Unit and integration tests for Phase 8 cross-system reconciliation."""

from __future__ import annotations

import copy
import json
from decimal import Decimal
from pathlib import Path
from unittest.mock import MagicMock, patch

import pandas as pd
import pytest
import yaml

from src.oracle_loader import split_sql_statements
from src.reconcile import (
    evaluate_all_reconciliation_checks,
    evaluate_sales_check,
    run_reconcile,
)
from src.reconcile import main as reconcile_main
from src.utils import get_project_root, load_config


def _sample_stage_inputs() -> dict:
    baseline = {
        "raw_row_count": 5,
        "raw_total_sales": "110.00",
        "raw_total_quantity": 11.0,
    }
    cleaning_summary = {
        "adjustments": "0.00",
    }
    clean_csv = {
        "overall": {
            "row_count": 4,
            "total_sales": Decimal("100.00"),
            "total_quantity": Decimal("10.00"),
            "distinct_orders": 2,
            "min_date": "2011-01-01",
            "max_date": "2011-02-01",
        },
        "by_region": {
            "United Kingdom": {"row_count": 3, "total_sales": Decimal("75.00"), "total_quantity": Decimal("8.00"), "distinct_orders": 1},
            "Europe": {"row_count": 1, "total_sales": Decimal("25.00"), "total_quantity": Decimal("2.00"), "distinct_orders": 1},
        },
        "by_month": {
            "2011-01": {"row_count": 2, "total_sales": Decimal("60.00"), "total_quantity": Decimal("6.00"), "distinct_orders": 1},
            "2011-02": {"row_count": 2, "total_sales": Decimal("40.00"), "total_quantity": Decimal("4.00"), "distinct_orders": 1},
        },
    }
    rejects_csv = {"row_count": 1, "total_sales": Decimal("10.00")}
    oracle_stg = {
        "overall": {**clean_csv["overall"], "load_batch_id": "batch_1"},
        "by_region": copy.deepcopy(clean_csv["by_region"]),
        "by_month": copy.deepcopy(clean_csv["by_month"]),
    }
    oracle_fact = {
        "overall": {**clean_csv["overall"], "load_batch_id": "batch_1"},
        "by_region": copy.deepcopy(clean_csv["by_region"]),
        "by_month": copy.deepcopy(clean_csv["by_month"]),
    }
    powerbi_pending = {
        "status": "PENDING",
        "overall": {
            "row_count": None,
            "total_sales": None,
            "total_quantity": None,
            "distinct_orders": None,
            "min_date": None,
            "max_date": None,
        },
        "by_region": {"United Kingdom": None, "Europe": None},
        "by_month": {"2011-01": None, "2011-02": None},
    }
    return {
        "baseline": baseline,
        "cleaning_summary": cleaning_summary,
        "clean_csv": clean_csv,
        "rejects_csv": rejects_csv,
        "oracle_stg": oracle_stg,
        "oracle_fact": oracle_fact,
        "powerbi_values": powerbi_pending,
    }


def test_reconciliation_sql_structure() -> None:
    sql_path = get_project_root() / "sql" / "07_reconciliation.sql"
    stmts = split_sql_statements(sql_path.read_text(encoding="utf-8"))
    assert len(stmts) == 3
    upper = sql_path.read_text(encoding="utf-8").upper()
    assert "STG_SALES_RAW" in upper
    assert "FACT_SALES" in upper
    assert "FULL OUTER JOIN" in upper


def test_raw_to_clean_bridge_and_pending_powerbi() -> None:
    inputs = _sample_stage_inputs()
    res = evaluate_all_reconciliation_checks(**inputs, tolerance_fraction=Decimal("0.001"))

    assert res["passed"] is True
    assert res["summary_counts"]["fail"] == 0
    assert res["summary_counts"]["pending"] > 0

    bridge = next(c for c in res["sales_checks"] if c["check_name"] == "RAW_TO_CLEAN_PLUS_REJECTS")
    assert bridge["status"] == "PASS"

    pbi_checks = [c for c in res["sales_checks"] + res["attribute_checks"] if c["target_stage"] == "POWER_BI"]
    assert pbi_checks
    assert all(c["status"] == "PENDING" for c in pbi_checks)

    # Break raw-to-clean bridge -> must FAIL
    inputs["rejects_csv"]["total_sales"] = Decimal("9.00")
    res_bad = evaluate_all_reconciliation_checks(**inputs, tolerance_fraction=Decimal("0.001"))
    assert res_bad["passed"] is False
    bad_bridge = next(c for c in res_bad["sales_checks"] if c["check_name"] == "RAW_TO_CLEAN_PLUS_REJECTS")
    assert bad_bridge["status"] == "FAIL"


def test_row_count_and_sales_tolerance_rules() -> None:
    tol = Decimal("0.001")  # 0.1%

    # Exact row count and within 0.1% (0.05% diff) -> PASS
    ok = evaluate_sales_check(
        check_scope="OVERALL",
        check_name="TOL_PASS",
        bucket_key="ALL",
        source_stage="CLEAN_CSV",
        target_stage="ORACLE_FACT",
        source_rows=100,
        target_rows=100,
        source_sales=Decimal("1000.00"),
        target_sales=Decimal("1000.50"),
        tolerance_fraction=tol,
    )
    assert ok["status"] == "PASS"

    # Over 0.1% (0.20% diff) -> FAIL
    bad_sales = evaluate_sales_check(
        check_scope="OVERALL",
        check_name="TOL_FAIL",
        bucket_key="ALL",
        source_stage="CLEAN_CSV",
        target_stage="ORACLE_FACT",
        source_rows=100,
        target_rows=100,
        source_sales=Decimal("1000.00"),
        target_sales=Decimal("1002.00"),
        tolerance_fraction=tol,
    )
    assert bad_sales["status"] == "FAIL"

    # Row count mismatch even with identical sales -> FAIL
    bad_rows = evaluate_sales_check(
        check_scope="OVERALL",
        check_name="ROW_FAIL",
        bucket_key="ALL",
        source_stage="CLEAN_CSV",
        target_stage="ORACLE_FACT",
        source_rows=100,
        target_rows=99,
        source_sales=Decimal("1000.00"),
        target_sales=Decimal("1000.00"),
        tolerance_fraction=tol,
    )
    assert bad_rows["status"] == "FAIL"


def test_region_and_month_reconciliation_failures() -> None:
    inputs = _sample_stage_inputs()
    inputs["oracle_fact"]["by_region"]["Europe"]["total_sales"] = Decimal("26.00")
    inputs["oracle_fact"]["by_month"]["2011-02"]["total_sales"] = Decimal("39.00")

    res = evaluate_all_reconciliation_checks(**inputs, tolerance_fraction=Decimal("0.001"))
    assert res["passed"] is False

    reg_chk = next(c for c in res["sales_checks"] if c["check_name"] == "BY_REGION:Europe")
    mon_chk = next(c for c in res["sales_checks"] if c["check_name"] == "BY_MONTH:2011-02")
    assert reg_chk["status"] == "FAIL"
    assert mon_chk["status"] == "FAIL"


def test_reconcile_cli_exits_nonzero_on_fail(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    clean_df = pd.DataFrame(
        {
            "order_id": ["O1", "O2"],
            "order_date": ["2011-01-01 10:00:00", "2011-02-01 10:00:00"],
            "year_month": ["2011-01", "2011-02"],
            "region": ["United Kingdom", "Europe"],
            "quantity": [2, 1],
            "sales_amount": [50.0, 25.0],
        }
    )
    rejects_df = pd.DataFrame({"source_row_id": [3], "reject_reason": ["DUP_EXACT"], "sales_amount": [10.0]})
    clean_csv = tmp_path / "sales_clean.csv"
    rejects_csv = tmp_path / "rejects.csv"
    clean_df.to_csv(clean_csv, index=False)
    rejects_df.to_csv(rejects_csv, index=False)

    baseline_json = tmp_path / "baseline.json"
    baseline_json.write_text(json.dumps({"raw_row_count": 3, "raw_total_sales": "85.00", "raw_total_quantity": 4}), encoding="utf-8")
    summary_json = tmp_path / "cleaning_summary.json"
    summary_json.write_text(json.dumps({"adjustments": "0.00"}), encoding="utf-8")
    pbi_json = tmp_path / "powerbi_values.json"
    pbi_json.write_text(json.dumps({"status": "PENDING", "overall": {}, "by_region": {}, "by_month": {}}), encoding="utf-8")
    report_md = tmp_path / "reconciliation_report.md"

    cfg = load_config()
    cfg["paths"]["processed_file"] = str(clean_csv)
    cfg["paths"]["quarantine_file"] = str(rejects_csv)
    cfg["paths"]["baseline_file"] = str(baseline_json)
    cfg["paths"]["cleaning_summary_file"] = str(summary_json)
    cfg["paths"]["powerbi_values_file"] = str(pbi_json)
    cfg["paths"]["recon_report_file"] = str(report_md)
    cfg_path = tmp_path / "config.yaml"
    cfg_path.write_text(yaml.safe_dump(cfg), encoding="utf-8")

    # Mock Oracle returning mismatched FACT row count (1 vs 2) -> FAIL
    mock_conn = MagicMock()
    mock_cursor = MagicMock()
    mock_conn.cursor.return_value.__enter__.return_value = mock_cursor
    mock_cursor.fetchone.side_effect = [
        (2, "75.00", "3.00", 2, "2011-01-01", "2011-02-01", "b1"),
        (1, "50.00", "2.00", 1, "2011-01-01", "2011-01-01", "b1"),
    ]
    mock_cursor.fetchall.side_effect = [
        [("Europe", 1, "25.00", "1.00", 1), ("United Kingdom", 1, "50.00", "2.00", 1)],
        [("United Kingdom", 1, "50.00", "2.00", 1)],
        [("2011-01", 1, "50.00", "2.00", 1), ("2011-02", 1, "25.00", "1.00", 1)],
        [("2011-01", 1, "50.00", "2.00", 1)],
    ]

    _, passed = run_reconcile(config_path=cfg_path, conn=mock_conn, write_db=True)
    assert passed is False
    assert report_md.exists()
    assert "**FAIL**" in report_md.read_text(encoding="utf-8")
    mock_cursor.executemany.assert_called_once()

    monkeypatch.setattr("sys.argv", ["reconcile.py", "--config", str(cfg_path), "--no-db-write"])
    with patch("src.reconcile.run_reconcile", return_value=({}, False)):
        assert reconcile_main() == 1
    with patch("src.reconcile.run_reconcile", return_value=({}, True)):
        assert reconcile_main() == 0


@pytest.mark.integration
def test_reconcile_live_oracle_integration() -> None:
    """Run full reconciliation against live Docker Oracle and verify all CSV/Oracle checks pass."""
    eval_result, passed = run_reconcile(write_db=False)
    assert passed is True
    assert eval_result["summary_counts"]["fail"] == 0
    assert eval_result["summary_counts"]["pending"] > 0
