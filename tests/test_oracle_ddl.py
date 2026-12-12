"""Unit tests validating Phase 5 Oracle DDL scripts, SQL splitter, and docker-compose."""

from __future__ import annotations

from pathlib import Path

import yaml

from src.cleaning import CANONICAL_OUTPUT_COLUMNS
from src.oracle_loader import split_sql_statements
from src.utils import get_project_root


def _sql_dir() -> Path:
    return get_project_root() / "sql"


def test_split_sql_statements_parses_plsql_and_ddl() -> None:
    user_sql = (_sql_dir() / "00_user_and_grants.sql").read_text(encoding="utf-8")
    user_stmts = split_sql_statements(user_sql)
    assert len(user_stmts) == 6
    assert user_stmts[0].upper().startswith("DECLARE")
    assert user_stmts[0].rstrip().endswith("END;")
    assert user_stmts[1].upper().startswith("GRANT CREATE SESSION")

    drop_sql = (_sql_dir() / "99_drop_all.sql").read_text(encoding="utf-8")
    drop_stmts = split_sql_statements(drop_sql)
    assert len(drop_stmts) == 2
    assert all(stmt.upper().startswith("BEGIN") and stmt.rstrip().endswith("END;") for stmt in drop_stmts)


def test_staging_ddl_contains_all_canonical_columns_and_audit_tables() -> None:
    staging_sql = (_sql_dir() / "01_ddl_staging.sql").read_text(encoding="utf-8")
    stmts = split_sql_statements(staging_sql)
    assert len(stmts) >= 10

    upper_sql = staging_sql.upper()
    for table_name in ("STG_SALES_RAW", "DQ_REJECTS", "ETL_RUN_LOG", "RECON_RESULT"):
        assert f"CREATE TABLE {table_name}" in upper_sql

    for col in CANONICAL_OUTPUT_COLUMNS:
        assert col.upper() in upper_sql
    assert "LOAD_BATCH_ID" in upper_sql
    assert "LOADED_AT" in upper_sql


def test_star_schema_ddl_has_tables_constraints_indexes_and_comments() -> None:
    star_sql = (_sql_dir() / "02_ddl_star_schema.sql").read_text(encoding="utf-8")
    stmts = split_sql_statements(star_sql)
    assert len(stmts) >= 18

    upper_sql = star_sql.upper()
    for table_name in ("DIM_DATE", "DIM_PRODUCT", "DIM_CUSTOMER", "DIM_REGION", "FACT_SALES"):
        assert f"CREATE TABLE {table_name}" in upper_sql
        assert f"COMMENT ON TABLE {table_name}" in upper_sql

    for fk_name in ("FK_FACT_DATE", "FK_FACT_PRODUCT", "FK_FACT_CUSTOMER", "FK_FACT_REGION"):
        assert fk_name in upper_sql

    for idx_name in (
        "IDX_FACT_DATE_KEY",
        "IDX_FACT_PRODUCT_KEY",
        "IDX_FACT_CUSTOMER_KEY",
        "IDX_FACT_REGION_KEY",
    ):
        assert idx_name in upper_sql

    assert "CHK_FACT_QTY_POS" in upper_sql
    assert "CHK_FACT_SALES_NONNEG" in upper_sql


def test_docker_compose_has_oracle_service_healthcheck_and_volume() -> None:
    compose_path = get_project_root() / "docker-compose.yml"
    data = yaml.safe_load(compose_path.read_text(encoding="utf-8"))
    svc = data["services"]["oracle-db"]
    assert any("1521:1521" in str(p) for p in svc["ports"])
    assert "healthcheck" in svc
    assert "oracle_data" in data["volumes"]
