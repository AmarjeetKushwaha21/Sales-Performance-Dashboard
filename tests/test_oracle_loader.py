"""Unit and integration tests for Phase 6 Oracle bulk loader and ETL sequence."""

from __future__ import annotations

import os
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pandas as pd
import pytest
import yaml

from src.oracle_loader import (
    _bulk_insert_batches,
    get_oracle_connection,
    get_oracle_dsn,
    run_load,
    split_sql_statements,
)
from src.pipeline import run_stage
from src.utils import get_project_root, load_config, load_env


def test_load_env_overrides_stale_environment_variables(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    env_file = tmp_path / ".env"
    env_file.write_text(
        "ORACLE_USER=SALES_DW\nORACLE_DSN=localhost:1521/FREEPDB1\n",
        encoding="utf-8",
    )
    monkeypatch.setenv("ORACLE_USER", "STALE_USER")
    monkeypatch.setenv("ORACLE_DSN", "stale:1521/ORCL")

    load_env(root=tmp_path)
    assert os.getenv("ORACLE_USER") == "SALES_DW"
    assert os.getenv("ORACLE_DSN") == "localhost:1521/FREEPDB1"


def test_oracle_connection_configuration(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ORACLE_HOST", "db-host")
    monkeypatch.setenv("ORACLE_PORT", "1522")
    monkeypatch.setenv("ORACLE_SERVICE", "XEPDB1")
    monkeypatch.delenv("ORACLE_DSN", raising=False)
    assert get_oracle_dsn() == "db-host:1522/XEPDB1"

    monkeypatch.setenv("ORACLE_DSN", "localhost:1521/FREEPDB1")
    assert get_oracle_dsn() == "localhost:1521/FREEPDB1"

    monkeypatch.setenv("ORACLE_USER", "SALES_DW")
    monkeypatch.setenv("ORACLE_PASSWORD", "secret_pw")
    with patch("src.oracle_loader.load_env"), patch("src.oracle_loader.oracledb.connect") as mock_connect:
        get_oracle_connection(as_system=False)
        mock_connect.assert_called_once_with(
            user="SALES_DW",
            password="secret_pw",
            dsn="localhost:1521/FREEPDB1",
        )

    monkeypatch.setenv("ORACLE_PASSWORD", "")
    with (
        patch("src.oracle_loader.load_env"),
        pytest.raises(ValueError, match="Missing Oracle password"),
    ):
        get_oracle_connection(as_system=False)


def test_bulk_insert_batches_and_error_capture() -> None:
    mock_cursor = MagicMock()
    err_obj = SimpleNamespace(offset=1, code=1400, message="ORA-01400: cannot insert NULL")
    mock_cursor.getbatcherrors.side_effect = [[], [err_obj]]

    mock_conn = MagicMock()
    mock_conn.cursor.return_value.__enter__.return_value = mock_cursor

    rows = [(i, f"O{i}") for i in range(5)]
    loaded, failed, errors = _bulk_insert_batches(
        mock_conn,
        "INSERT INTO STG_SALES_RAW VALUES (:1, :2)",
        rows,
        batch_size=3,
        input_sizes=[None, 50],
        table_label="STG_SALES_RAW",
    )

    assert loaded == 4
    assert failed == 1
    assert len(errors) == 1
    assert errors[0]["row_index"] == 4
    assert errors[0]["code"] == 1400
    assert mock_cursor.executemany.call_count == 2
    for call in mock_cursor.executemany.call_args_list:
        assert call.kwargs["batcherrors"] is True
    mock_conn.commit.assert_called_once()


def _make_mock_oracle_conn(stg_count: int = 2, fact_count: int = 2, rejects_count: int = 1) -> tuple[MagicMock, list[str]]:
    """Create a mock Oracle connection recording executed SQL statements."""
    executed_sql: list[str] = []
    mock_conn = MagicMock()
    mock_cursor = MagicMock()
    mock_conn.cursor.return_value.__enter__.return_value = mock_cursor

    run_id_var = MagicMock()
    run_id_var.getvalue.return_value = [101]
    mock_cursor.var.return_value = run_id_var
    mock_cursor.getbatcherrors.return_value = []

    def _execute(sql: str, params=None):
        executed_sql.append(sql.strip())

    def _executemany(sql: str, batch, batcherrors=False):
        executed_sql.append(f"EXECUTEMANY:{sql.strip()[:30]}:{len(batch)}")

    def _fetchone():
        last = executed_sql[-1].upper()
        if "FROM STG_SALES_RAW" in last:
            return (stg_count,)
        if "FROM FACT_SALES" in last and "LEFT JOIN" in last:
            return (0,)
        if "FROM FACT_SALES" in last:
            return (fact_count,)
        if "FROM DQ_REJECTS" in last:
            return (rejects_count,)
        return (1,)

    mock_cursor.execute.side_effect = _execute
    mock_cursor.executemany.side_effect = _executemany
    mock_cursor.fetchone.side_effect = _fetchone
    return mock_conn, executed_sql


def _write_temp_load_inputs(tmp_path: Path) -> Path:
    clean_df = pd.DataFrame(
        {
            "source_row_id": [1, 2],
            "order_id": ["536365", "C536379"],
            "order_line_no": [1, 1],
            "order_date": ["2010-12-01 08:26:00", "2010-12-01 09:41:00"],
            "year": [2010, 2010],
            "month": [12, 12],
            "year_month": ["2010-12", "2010-12"],
            "product_id": ["85123A", "D"],
            "product_name": ["HEART", "Discount"],
            "category": ["General Retail", "General Retail"],
            "sub_category": ["Unspecified", "Unspecified"],
            "customer_id": ["17850", "14527"],
            "customer_name": [pd.NA, pd.NA],
            "segment": ["Unknown", "Unknown"],
            "region": ["United Kingdom", "United Kingdom"],
            "country": ["United Kingdom", "United Kingdom"],
            "state": [pd.NA, pd.NA],
            "city": [pd.NA, pd.NA],
            "postal_code": [pd.NA, pd.NA],
            "quantity": [6.0, -1.0],
            "unit_price": [2.55, 27.5],
            "discount": [0.0, 0.0],
            "sales_amount": [15.3, -27.5],
            "profit": [pd.NA, pd.NA],
            "is_return_flag": [0, 1],
            "is_outlier_flag": [0, 0],
        }
    )
    rejects_df = pd.DataFrame(
        {
            "source_row_id": [518],
            "reject_reason": ["DUP_EXACT"],
            "order_id": ["536409"],
            "order_date": ["2010-12-01 11:45:00"],
            "sales_amount": [1.25],
            "product_id": ["21866"],
            "product_name": ["TAG"],
            "quantity": ["1"],
            "unit_price": ["1.25"],
            "customer_id": ["17908"],
            "country": ["United Kingdom"],
            "region": ["United Kingdom"],
            "segment": ["Unknown"],
            "category": ["General Retail"],
            "sub_category": ["Unspecified"],
            "discount": ["0.0"],
        }
    )
    clean_csv = tmp_path / "sales_clean.csv"
    rejects_csv = tmp_path / "rejects.csv"
    clean_df.to_csv(clean_csv, index=False)
    rejects_df.to_csv(rejects_csv, index=False)

    cfg = load_config()
    cfg["paths"]["processed_file"] = str(clean_csv)
    cfg["paths"]["quarantine_file"] = str(rejects_csv)
    cfg["oracle"]["batch_size"] = 1
    cfg_path = tmp_path / "config.yaml"
    cfg_path.write_text(yaml.safe_dump(cfg), encoding="utf-8")
    return cfg_path


def test_load_sequence_etl_run_log_and_idempotency(tmp_path: Path) -> None:
    cfg_path = _write_temp_load_inputs(tmp_path)
    mock_conn, executed_sql = _make_mock_oracle_conn(stg_count=2, fact_count=2, rejects_count=1)

    result = run_load(config_path=cfg_path, conn=mock_conn)
    assert result["run_id"] == 101
    assert result["rows_read"] == 3
    assert result["rows_loaded"] == 3
    assert result["rows_failed"] == 0
    assert result["stg_loaded"] == 2
    assert result["rej_loaded"] == 1

    # Verify exact sequence of operations
    idx_log_insert = next(i for i, s in enumerate(executed_sql) if s.startswith("INSERT INTO ETL_RUN_LOG"))
    idx_trunc_stg = next(i for i, s in enumerate(executed_sql) if s == "TRUNCATE TABLE STG_SALES_RAW")
    idx_ins_stg = next(i for i, s in enumerate(executed_sql) if s.startswith("EXECUTEMANY:INSERT INTO STG_SALES_RAW"))
    idx_dim_date = next(i for i, s in enumerate(executed_sql) if "MERGE INTO DIM_DATE" in s)
    idx_dim_prod = next(i for i, s in enumerate(executed_sql) if "MERGE INTO DIM_PRODUCT" in s)
    idx_fact = next(i for i, s in enumerate(executed_sql) if "MERGE INTO FACT_SALES" in s)
    idx_trunc_rej = next(i for i, s in enumerate(executed_sql) if s == "TRUNCATE TABLE DQ_REJECTS")
    idx_ins_rej = next(i for i, s in enumerate(executed_sql) if s.startswith("EXECUTEMANY:INSERT INTO DQ_REJECTS"))
    idx_log_upd = next(i for i, s in enumerate(executed_sql) if s.startswith("UPDATE ETL_RUN_LOG"))

    assert (
        idx_log_insert
        < idx_trunc_stg
        < idx_ins_stg
        < idx_dim_date
        < idx_dim_prod
        < idx_fact
        < idx_trunc_rej
        < idx_ins_rej
        < idx_log_upd
    )

    # Re-running load is re-entrant and does not invoke 99_drop_all.sql
    result_2 = run_load(config_path=cfg_path, conn=mock_conn)
    assert result_2["rows_loaded"] == 3
    assert result_2["load_batch_id"] != result["load_batch_id"]
    assert not any("DROP TABLE" in s.upper() for s in executed_sql)


def test_etl_run_log_records_failed_on_error(tmp_path: Path) -> None:
    cfg_path = _write_temp_load_inputs(tmp_path)
    mock_conn, executed_sql = _make_mock_oracle_conn()
    mock_cursor = mock_conn.cursor.return_value.__enter__.return_value

    def _fail_on_truncate(sql: str, params=None):
        executed_sql.append(sql.strip())
        if sql.strip() == "TRUNCATE TABLE STG_SALES_RAW":
            raise RuntimeError("Simulated DB error")

    mock_cursor.execute.side_effect = _fail_on_truncate

    with pytest.raises(RuntimeError, match="Simulated DB error"):
        run_load(config_path=cfg_path, conn=mock_conn)

    update_calls = [
        call for call in mock_cursor.execute.call_args_list if "UPDATE ETL_RUN_LOG" in call.args[0]
    ]
    assert len(update_calls) == 1
    assert update_calls[0].args[1][1] == "FAILED"


def test_load_sql_scripts_use_idempotent_merge_and_date_generation() -> None:
    sql_dir = get_project_root() / "sql"
    dim_sql = (sql_dir / "03_load_dimensions.sql").read_text(encoding="utf-8")
    fact_sql = (sql_dir / "04_load_fact.sql").read_text(encoding="utf-8")

    dim_stmts = split_sql_statements(dim_sql)
    fact_stmts = split_sql_statements(fact_sql)
    assert len(dim_stmts) == 4
    assert len(fact_stmts) == 1

    upper_dim = dim_sql.upper()
    for tbl in ("DIM_DATE", "DIM_PRODUCT", "DIM_CUSTOMER", "DIM_REGION"):
        assert f"MERGE INTO {tbl}" in upper_dim
    assert "CONNECT BY LEVEL" in upper_dim
    assert "DECODE(TGT.STATE, SRC.STATE, 1, 0) = 1" in upper_dim

    upper_fact = fact_sql.upper()
    assert "MERGE INTO FACT_SALES" in upper_fact
    assert "TGT.ORDER_ID = SRC.ORDER_ID" in upper_fact
    assert "TGT.ORDER_LINE_NO = SRC.ORDER_LINE_NO" in upper_fact


def test_pipeline_stage_load_dispatches_to_run_load() -> None:
    with patch("src.pipeline.load_env"), patch("src.pipeline.run_load") as mock_run_load:
        run_stage("load", config_path="config/config.yaml")
        mock_run_load.assert_called_once_with(config_path="config/config.yaml")


@pytest.mark.integration
def test_oracle_load_idempotency_integration() -> None:
    """Integration test against running Docker Oracle container (requires --stage load)."""
    from src.oracle_loader import _verify_post_load, get_oracle_connection

    first = run_load()
    second = run_load()
    assert first["rows_failed"] == 0
    assert second["rows_failed"] == 0

    with get_oracle_connection(as_system=False) as conn:
        counts = _verify_post_load(conn)
    assert counts["stg_count"] == first["stg_loaded"]
    assert counts["fact_count"] == counts["stg_count"]
    assert counts["orphan_fk_count"] == 0
