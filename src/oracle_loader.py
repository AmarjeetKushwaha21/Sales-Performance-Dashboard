"""Oracle Database DDL execution and bulk loader using python-oracledb (thin mode)."""

from __future__ import annotations

import argparse
import os
import uuid
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import oracledb
import pandas as pd

from src.cleaning import CANONICAL_OUTPUT_COLUMNS
from src.utils import (
    get_project_root,
    load_config,
    load_env,
    resolve_path,
    setup_logger,
)

logger = setup_logger(__name__)

STG_INSERT_SQL = """
INSERT INTO STG_SALES_RAW (
    source_row_id, order_id, order_line_no, order_date, year, month, year_month,
    product_id, product_name, category, sub_category, customer_id, customer_name,
    segment, region, country, state, city, postal_code, quantity, unit_price,
    discount, sales_amount, profit, is_return_flag, is_outlier_flag, load_batch_id
) VALUES (
    :1, :2, :3, :4, :5, :6, :7,
    :8, :9, :10, :11, :12, :13,
    :14, :15, :16, :17, :18, :19, :20, :21,
    :22, :23, :24, :25, :26, :27
)
""".strip()

STG_INPUT_SIZES = [
    oracledb.DB_TYPE_NUMBER,     # source_row_id
    50,                          # order_id
    oracledb.DB_TYPE_NUMBER,     # order_line_no
    oracledb.DB_TYPE_TIMESTAMP,  # order_date
    oracledb.DB_TYPE_NUMBER,     # year
    oracledb.DB_TYPE_NUMBER,     # month
    7,                           # year_month
    50,                          # product_id
    500,                         # product_name
    100,                         # category
    100,                         # sub_category
    50,                          # customer_id
    200,                         # customer_name
    50,                          # segment
    100,                         # region
    100,                         # country
    100,                         # state
    100,                         # city
    30,                          # postal_code
    oracledb.DB_TYPE_NUMBER,     # quantity
    oracledb.DB_TYPE_NUMBER,     # unit_price
    oracledb.DB_TYPE_NUMBER,     # discount
    oracledb.DB_TYPE_NUMBER,     # sales_amount
    oracledb.DB_TYPE_NUMBER,     # profit
    oracledb.DB_TYPE_NUMBER,     # is_return_flag
    oracledb.DB_TYPE_NUMBER,     # is_outlier_flag
    64,                          # load_batch_id
]

REJECT_COLUMNS = [
    "source_row_id",
    "reject_reason",
    "order_id",
    "order_date",
    "sales_amount",
    "product_id",
    "product_name",
    "quantity",
    "unit_price",
    "customer_id",
    "country",
    "region",
    "segment",
    "category",
    "sub_category",
    "discount",
]

REJECT_INSERT_SQL = """
INSERT INTO DQ_REJECTS (
    source_row_id, reject_reason, order_id, order_date, sales_amount,
    product_id, product_name, quantity, unit_price, customer_id,
    country, region, segment, category, sub_category, discount, load_batch_id
) VALUES (
    :1, :2, :3, :4, :5,
    :6, :7, :8, :9, :10,
    :11, :12, :13, :14, :15, :16, :17
)
""".strip()

REJECT_INPUT_SIZES = [
    oracledb.DB_TYPE_NUMBER,   # source_row_id
    50,                        # reject_reason
    100,                       # order_id
    100,                       # order_date
    oracledb.DB_TYPE_NUMBER,   # sales_amount
    100,                       # product_id
    500,                       # product_name
    100,                       # quantity
    100,                       # unit_price
    100,                       # customer_id
    100,                       # country
    100,                       # region
    50,                        # segment
    100,                       # category
    100,                       # sub_category
    50,                        # discount
    64,                        # load_batch_id
]


def get_oracle_dsn() -> str:
    """Resolve Oracle DSN from ORACLE_DSN or ORACLE_HOST/PORT/SERVICE env vars."""
    dsn = os.getenv("ORACLE_DSN", "").strip()
    if dsn:
        return dsn
    host = os.getenv("ORACLE_HOST", "localhost").strip()
    port = os.getenv("ORACLE_PORT", "1521").strip()
    service = os.getenv("ORACLE_SERVICE", "FREEPDB1").strip()
    return f"{host}:{port}/{service}"


def get_oracle_connection(as_system: bool = False) -> oracledb.Connection:
    """Open a thin-mode python-oracledb connection from .env configuration."""
    load_env()
    dsn = get_oracle_dsn()
    if as_system:
        user = "SYSTEM"
        password = (
            os.getenv("ORACLE_SYSTEM_PASSWORD", "").strip()
            or os.getenv("ORACLE_PASSWORD", "").strip()
        )
    else:
        user = os.getenv("ORACLE_USER", "SALES_DW").strip()
        password = os.getenv("ORACLE_PASSWORD", "").strip()

    if not password:
        raise ValueError(
            f"Missing Oracle password in environment for user '{user}'. "
            "Copy .env.example to .env and set ORACLE_PASSWORD / ORACLE_SYSTEM_PASSWORD."
        )
    return oracledb.connect(user=user, password=password, dsn=dsn)


def generate_batch_id() -> str:
    """Generate a unique ETL batch identifier for lineage tracking."""
    stamp = datetime.now(UTC).strftime("%Y%m%d_%H%M%S")
    return f"batch_{stamp}_{uuid.uuid4().hex[:8]}"


def split_sql_statements(sql_text: str) -> list[str]:
    """Split Oracle SQL and PL/SQL script text into executable statements.

    Supports `--` line comments, `/* ... */` block comments, single-quoted strings,
    PL/SQL blocks terminated by `/` on its own line, and standard SQL terminated by `;`.
    """
    statements: list[str] = []
    buffer: list[str] = []
    in_single_quote = False
    in_block_comment = False
    in_plsql_block = False

    for raw_line in sql_text.splitlines():
        stripped = raw_line.strip()

        if not in_single_quote and not in_block_comment and stripped == "/":
            stmt = "\n".join(buffer).strip()
            if stmt:
                statements.append(stmt)
            buffer.clear()
            in_plsql_block = False
            continue

        if not in_single_quote and not in_block_comment and not buffer:
            upper_start = stripped.upper()
            if upper_start.startswith(
                (
                    "DECLARE",
                    "BEGIN",
                    "CREATE OR REPLACE PROCEDURE",
                    "CREATE OR REPLACE FUNCTION",
                    "CREATE OR REPLACE TRIGGER",
                )
            ):
                in_plsql_block = True

        i = 0
        line_chars: list[str] = []
        n = len(raw_line)
        while i < n:
            ch = raw_line[i]
            nxt = raw_line[i + 1] if i + 1 < n else ""

            if in_block_comment:
                if ch == "*" and nxt == "/":
                    in_block_comment = False
                    i += 2
                    continue
                i += 1
                continue

            if not in_single_quote and ch == "-" and nxt == "-":
                break

            if not in_single_quote and ch == "/" and nxt == "*":
                in_block_comment = True
                i += 2
                continue

            if ch == "'":
                line_chars.append(ch)
                if in_single_quote and nxt == "'":
                    line_chars.append(nxt)
                    i += 2
                    continue
                in_single_quote = not in_single_quote
                i += 1
                continue

            if not in_single_quote and not in_plsql_block and ch == ";":
                line_part = "".join(line_chars).strip()
                if line_part:
                    buffer.append(line_part)
                stmt = "\n".join(buffer).strip()
                if stmt:
                    statements.append(stmt)
                buffer.clear()
                line_chars.clear()
                i += 1
                continue

            line_chars.append(ch)
            i += 1

        trailing = "".join(line_chars).rstrip()
        if trailing.strip():
            buffer.append(trailing)

    remainder = "\n".join(buffer).strip()
    if remainder:
        statements.append(remainder)
    return statements


def execute_sql_file(
    conn: oracledb.Connection,
    sql_path: Path,
    replacements: dict[str, str] | None = None,
) -> int:
    """Execute all statements in a SQL script file and commit."""
    if not sql_path.exists():
        raise FileNotFoundError(f"SQL file not found: {sql_path}")
    sql_text = sql_path.read_text(encoding="utf-8")
    if replacements:
        for placeholder, value in replacements.items():
            sql_text = sql_text.replace(placeholder, value)

    statements = split_sql_statements(sql_text)
    with conn.cursor() as cursor:
        for idx, stmt in enumerate(statements, start=1):
            logger.debug("Executing %s statement %d/%d", sql_path.name, idx, len(statements))
            cursor.execute(stmt)
    conn.commit()
    logger.info("Executed %d statements from %s", len(statements), sql_path.name)
    return len(statements)


def init_schema_user(sql_dir: Path | None = None) -> None:
    """Run 00_user_and_grants.sql as SYSTEM to create/configure SALES_DW."""
    load_env()
    target_pw = os.getenv("ORACLE_PASSWORD", "").strip()
    if not target_pw:
        raise ValueError("ORACLE_PASSWORD must be set in .env to initialize SALES_DW.")
    if '"' in target_pw:
        raise ValueError("ORACLE_PASSWORD cannot contain double quotes.")

    base_sql = sql_dir or (get_project_root() / "sql")
    with get_oracle_connection(as_system=True) as conn:
        execute_sql_file(
            conn,
            base_sql / "00_user_and_grants.sql",
            replacements={"{{ORACLE_PASSWORD}}": target_pw},
        )


def run_ddl(
    drop_first: bool = True,
    init_user: bool = False,
    sql_dir: Path | None = None,
) -> None:
    """Execute Phase 5 DDL scripts (optionally drop existing objects first)."""
    load_env()
    base_sql = sql_dir or (get_project_root() / "sql")

    if init_user:
        init_schema_user(sql_dir=base_sql)

    scripts: list[Path] = []
    if drop_first:
        scripts.append(base_sql / "99_drop_all.sql")
    scripts.extend(
        [
            base_sql / "01_ddl_staging.sql",
            base_sql / "02_ddl_star_schema.sql",
        ]
    )

    with get_oracle_connection(as_system=False) as conn:
        for script_path in scripts:
            execute_sql_file(conn, script_path)

    logger.info("Oracle DDL stage completed cleanly (%d scripts executed).", len(scripts))


def _clean_scalar(val: Any) -> Any:
    """Convert pandas/numpy scalars and NA/NaN/NaT values to native Python or None."""
    if val is None or pd.isna(val):
        return None
    if isinstance(val, pd.Timestamp):
        return val.to_pydatetime()
    if hasattr(val, "item"):
        return val.item()
    return val


def _prepare_staging_rows(clean_df: pd.DataFrame, load_batch_id: str) -> list[tuple[Any, ...]]:
    """Convert cleaned DataFrame rows into bind tuples for STG_SALES_RAW."""
    work = clean_df.copy()
    for col in CANONICAL_OUTPUT_COLUMNS:
        if col not in work.columns:
            work[col] = None

    work["order_date"] = pd.to_datetime(work["order_date"], errors="raise")

    int_cols = {"source_row_id", "order_line_no", "year", "month", "is_return_flag", "is_outlier_flag"}
    float_cols = {"quantity", "unit_price", "discount", "sales_amount", "profit"}

    rows: list[tuple[Any, ...]] = []
    ordered_cols = list(CANONICAL_OUTPUT_COLUMNS)
    for tup in work[ordered_cols].itertuples(index=False, name=None):
        converted: list[Any] = []
        for col_name, raw_val in zip(ordered_cols, tup):
            val = _clean_scalar(raw_val)
            if val is not None:
                if col_name in int_cols:
                    val = int(val)
                elif col_name in float_cols:
                    val = float(val)
                elif col_name != "order_date":
                    val = str(val)
            converted.append(val)
        converted.append(load_batch_id)
        rows.append(tuple(converted))
    return rows


def _prepare_reject_rows(rejects_df: pd.DataFrame, load_batch_id: str) -> list[tuple[Any, ...]]:
    """Convert quarantine DataFrame rows into bind tuples for DQ_REJECTS."""
    if rejects_df.empty:
        return []

    work = rejects_df.copy()
    for col in REJECT_COLUMNS:
        if col not in work.columns:
            work[col] = None

    rows: list[tuple[Any, ...]] = []
    for tup in work[REJECT_COLUMNS].itertuples(index=False, name=None):
        converted: list[Any] = []
        for col_name, raw_val in zip(REJECT_COLUMNS, tup):
            val = _clean_scalar(raw_val)
            if val is not None:
                if col_name == "source_row_id":
                    val = int(float(val))
                elif col_name == "sales_amount":
                    val = float(val)
                else:
                    val = str(val)
            converted.append(val)
        converted.append(load_batch_id)
        rows.append(tuple(converted))
    return rows


def _bulk_insert_batches(
    conn: oracledb.Connection,
    insert_sql: str,
    rows: list[tuple[Any, ...]],
    batch_size: int,
    input_sizes: list[Any] | None = None,
    table_label: str = "table",
) -> tuple[int, int, list[dict[str, Any]]]:
    """Bulk-insert rows in configured batches using executemany(batcherrors=True)."""
    if batch_size <= 0:
        raise ValueError(f"batch_size must be positive, got {batch_size}")
    if not rows:
        logger.info("No rows to insert into %s.", table_label)
        return 0, 0, []

    total_loaded = 0
    total_failed = 0
    captured_errors: list[dict[str, Any]] = []

    with conn.cursor() as cursor:
        for start in range(0, len(rows), batch_size):
            batch = rows[start : start + batch_size]
            if input_sizes:
                cursor.setinputsizes(*input_sizes)
            cursor.executemany(insert_sql, batch, batcherrors=True)
            batch_errs = list(cursor.getbatcherrors() or [])
            failed_cnt = len(batch_errs)
            loaded_cnt = len(batch) - failed_cnt
            total_loaded += loaded_cnt
            total_failed += failed_cnt

            for err in batch_errs:
                err_info = {
                    "table": table_label,
                    "row_index": start + int(err.offset),
                    "code": getattr(err, "code", None),
                    "message": str(err.message).strip(),
                }
                captured_errors.append(err_info)
                logger.error(
                    "Batch insert error in %s at row %d: %s",
                    table_label,
                    err_info["row_index"],
                    err_info["message"],
                )
        conn.commit()

    logger.info(
        "Bulk insert into %s finished: read=%d, loaded=%d, failed=%d",
        table_label,
        len(rows),
        total_loaded,
        total_failed,
    )
    return total_loaded, total_failed, captured_errors


def _truncate_table(conn: oracledb.Connection, table_name: str) -> None:
    """Truncate a staging or quarantine table safely."""
    allowed = {"STG_SALES_RAW", "DQ_REJECTS"}
    if table_name not in allowed:
        raise ValueError(f"Refusing to truncate non-staging table: {table_name}")
    with conn.cursor() as cursor:
        cursor.execute(f"TRUNCATE TABLE {table_name}")
    logger.info("Truncated table %s", table_name)


def _insert_etl_run_log(
    conn: oracledb.Connection,
    load_batch_id: str,
    stage_name: str,
    started_at: datetime,
) -> int:
    """Insert an initial RUNNING row into ETL_RUN_LOG and return its generated run_id."""
    sql = """
    INSERT INTO ETL_RUN_LOG (load_batch_id, stage_name, started_at, status, rows_read, rows_loaded, rows_failed)
    VALUES (:1, :2, :3, 'RUNNING', 0, 0, 0)
    RETURNING run_id INTO :4
    """.strip()
    with conn.cursor() as cursor:
        run_id_var = cursor.var(oracledb.DB_TYPE_NUMBER)
        cursor.execute(sql, [load_batch_id, stage_name, started_at, run_id_var])
        val = run_id_var.getvalue()
    conn.commit()
    if isinstance(val, list):
        return int(val[0])
    return int(val)


def _update_etl_run_log(
    conn: oracledb.Connection,
    run_id: int,
    status: str,
    rows_read: int,
    rows_loaded: int,
    rows_failed: int,
    notes: str | None = None,
) -> None:
    """Finalize an ETL_RUN_LOG record with end_time, row counts, and status."""
    sql = """
    UPDATE ETL_RUN_LOG
       SET ended_at    = :1,
           status      = :2,
           rows_read   = :3,
           rows_loaded = :4,
           rows_failed = :5,
           notes       = :6
     WHERE run_id      = :7
    """.strip()
    ended_at = datetime.now(UTC).replace(tzinfo=None)
    safe_notes = notes[:1000] if notes else None
    with conn.cursor() as cursor:
        cursor.execute(sql, [ended_at, status, rows_read, rows_loaded, rows_failed, safe_notes, run_id])
    conn.commit()


def _verify_post_load(conn: oracledb.Connection) -> dict[str, int]:
    """Query post-load table counts and verify zero orphan foreign keys in FACT_SALES."""
    queries = {
        "stg_count": "SELECT COUNT(*) FROM STG_SALES_RAW",
        "fact_count": "SELECT COUNT(*) FROM FACT_SALES",
        "rejects_count": "SELECT COUNT(*) FROM DQ_REJECTS",
        "dim_date_count": "SELECT COUNT(*) FROM DIM_DATE",
        "dim_product_count": "SELECT COUNT(*) FROM DIM_PRODUCT",
        "dim_customer_count": "SELECT COUNT(*) FROM DIM_CUSTOMER",
        "dim_region_count": "SELECT COUNT(*) FROM DIM_REGION",
        "orphan_fk_count": """
            SELECT COUNT(*)
              FROM FACT_SALES f
              LEFT JOIN DIM_DATE d ON f.date_key = d.date_key
              LEFT JOIN DIM_PRODUCT p ON f.product_key = p.product_key
              LEFT JOIN DIM_CUSTOMER c ON f.customer_key = c.customer_key
              LEFT JOIN DIM_REGION r ON f.region_key = r.region_key
             WHERE d.date_key IS NULL
                OR p.product_key IS NULL
                OR c.customer_key IS NULL
                OR r.region_key IS NULL
        """,
    }
    counts: dict[str, int] = {}
    with conn.cursor() as cursor:
        for key, sql in queries.items():
            cursor.execute(sql)
            row = cursor.fetchone()
            counts[key] = int(row[0]) if row else 0
    return counts


def run_load(
    config_path: str | Path | None = None,
    conn: oracledb.Connection | None = None,
    sql_dir: Path | None = None,
) -> dict[str, Any]:
    """Execute Phase 6 bulk load into Oracle staging, dimensions, fact, and quarantine."""
    load_env()
    config = load_config(config_path)
    paths_cfg = config.get("paths", {})
    oracle_cfg = config.get("oracle", {})

    batch_size = int(oracle_cfg.get("batch_size", 5000))
    truncate_staging = bool(oracle_cfg.get("truncate_staging_before_load", True))

    clean_path = resolve_path(paths_cfg.get("processed_file", "data/processed/sales_clean.csv"))
    rejects_path = resolve_path(paths_cfg.get("quarantine_file", "data/quarantine/rejects.csv"))
    if not clean_path.exists():
        raise FileNotFoundError(f"Cleaned CSV not found: {clean_path}. Run --stage clean first.")
    if not rejects_path.exists():
        raise FileNotFoundError(f"Quarantine CSV not found: {rejects_path}. Run --stage clean first.")

    str_dtypes = {
        "order_id": "string",
        "year_month": "string",
        "product_id": "string",
        "product_name": "string",
        "category": "string",
        "sub_category": "string",
        "customer_id": "string",
        "customer_name": "string",
        "segment": "string",
        "region": "string",
        "country": "string",
        "state": "string",
        "city": "string",
        "postal_code": "string",
    }
    clean_df = pd.read_csv(clean_path, dtype=str_dtypes, low_memory=False)
    rejects_df = pd.read_csv(
        rejects_path,
        dtype={
            "reject_reason": "string",
            "order_id": "string",
            "order_date": "string",
            "product_id": "string",
            "product_name": "string",
            "quantity": "string",
            "unit_price": "string",
            "customer_id": "string",
            "country": "string",
            "region": "string",
            "segment": "string",
            "category": "string",
            "sub_category": "string",
            "discount": "string",
        },
        low_memory=False,
    )

    load_batch_id = generate_batch_id()
    started_at = datetime.now(UTC).replace(tzinfo=None)
    base_sql = sql_dir or (get_project_root() / "sql")

    stg_rows = _prepare_staging_rows(clean_df, load_batch_id)
    rej_rows = _prepare_reject_rows(rejects_df, load_batch_id)
    rows_read = len(stg_rows) + len(rej_rows)
    rows_loaded = 0
    rows_failed = 0

    own_conn = conn is None
    active_conn = conn or get_oracle_connection(as_system=False)
    run_id: int | None = None

    try:
        run_id = _insert_etl_run_log(active_conn, load_batch_id, "LOAD", started_at)

        # 1. Truncate STG_SALES_RAW
        if truncate_staging:
            _truncate_table(active_conn, "STG_SALES_RAW")

        # 2. Bulk load sales_clean.csv into STG_SALES_RAW
        stg_loaded, stg_failed, stg_errors = _bulk_insert_batches(
            active_conn,
            STG_INSERT_SQL,
            stg_rows,
            batch_size=batch_size,
            input_sizes=STG_INPUT_SIZES,
            table_label="STG_SALES_RAW",
        )
        rows_loaded += stg_loaded
        rows_failed += stg_failed

        # 3 & 4. Execute 03_load_dimensions.sql (includes DIM_DATE min..max calendar generation)
        execute_sql_file(active_conn, base_sql / "03_load_dimensions.sql")

        # 5. Execute 04_load_fact.sql
        execute_sql_file(active_conn, base_sql / "04_load_fact.sql")

        # 6. Truncate DQ_REJECTS for idempotency and bulk load rejects.csv
        _truncate_table(active_conn, "DQ_REJECTS")
        rej_loaded, rej_failed, rej_errors = _bulk_insert_batches(
            active_conn,
            REJECT_INSERT_SQL,
            rej_rows,
            batch_size=batch_size,
            input_sizes=REJECT_INPUT_SIZES,
            table_label="DQ_REJECTS",
        )
        rows_loaded += rej_loaded
        rows_failed += rej_failed

        # Post-load verification
        counts = _verify_post_load(active_conn)
        if counts["orphan_fk_count"] != 0:
            raise RuntimeError(f"Orphan FK rows detected in FACT_SALES: {counts['orphan_fk_count']}")
        if stg_failed == 0 and counts["stg_count"] != len(stg_rows):
            raise RuntimeError(
                f"STG_SALES_RAW row count ({counts['stg_count']}) != clean CSV rows ({len(stg_rows)})"
            )
        if stg_failed == 0 and counts["fact_count"] < counts["stg_count"]:
            raise RuntimeError(
                f"FACT_SALES row count ({counts['fact_count']}) < STG_SALES_RAW ({counts['stg_count']})"
            )

        notes = (
            f"stg={counts['stg_count']}, fact={counts['fact_count']}, "
            f"rejects={counts['rejects_count']}, dims=(date={counts['dim_date_count']}, "
            f"prod={counts['dim_product_count']}, cust={counts['dim_customer_count']}, "
            f"reg={counts['dim_region_count']}), orphans={counts['orphan_fk_count']}"
        )
        # 7. Record final SUCCESS status in ETL_RUN_LOG
        _update_etl_run_log(
            active_conn,
            run_id=run_id,
            status="SUCCESS" if rows_failed == 0 else "FAILED",
            rows_read=rows_read,
            rows_loaded=rows_loaded,
            rows_failed=rows_failed,
            notes=notes,
        )

        result = {
            "load_batch_id": load_batch_id,
            "run_id": run_id,
            "rows_read": rows_read,
            "rows_loaded": rows_loaded,
            "rows_failed": rows_failed,
            "stg_loaded": stg_loaded,
            "stg_failed": stg_failed,
            "rej_loaded": rej_loaded,
            "rej_failed": rej_failed,
            "batch_errors": stg_errors + rej_errors,
            "table_counts": counts,
        }
        logger.info("Phase 6 load complete: %s", notes)
        return result
    except Exception as exc:
        if run_id is not None:
            try:
                _update_etl_run_log(
                    active_conn,
                    run_id=run_id,
                    status="FAILED",
                    rows_read=rows_read,
                    rows_loaded=rows_loaded,
                    rows_failed=rows_failed,
                    notes=f"Error: {exc}",
                )
            except oracledb.Error as log_exc:  # pragma: no cover
                logger.error("Failed to record FAILED status in ETL_RUN_LOG: %s", log_exc)
        raise
    finally:
        if own_conn:
            active_conn.close()


def main() -> None:
    """CLI entrypoint for Phase 5/6 Oracle DDL and loading operations."""
    parser = argparse.ArgumentParser(description="Oracle DDL and data load management.")
    parser.add_argument("--init-user", action="store_true", help="Run 00_user_and_grants.sql as SYSTEM.")
    parser.add_argument("--ddl", action="store_true", help="Run 01_ddl_staging.sql and 02_ddl_star_schema.sql.")
    parser.add_argument("--no-drop", action="store_true", help="Skip 99_drop_all.sql before running DDL.")
    parser.add_argument("--load", action="store_true", help="Run Phase 6 bulk load into Oracle.")
    args = parser.parse_args()

    if args.load:
        run_load()
        return
    if args.init_user and not args.ddl:
        init_schema_user()
        return
    run_ddl(drop_first=not args.no_drop, init_user=args.init_user)


if __name__ == "__main__":
    main()
