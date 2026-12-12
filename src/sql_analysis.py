"""Execute Phase 7 Oracle analysis queries, create Power BI views, and export CSV snapshots."""

from __future__ import annotations

import argparse
from pathlib import Path
from typing import Any

import oracledb
import pandas as pd

from src.oracle_loader import (
    execute_sql_file,
    get_oracle_connection,
    split_sql_statements,
)
from src.utils import (
    get_project_root,
    load_config,
    load_env,
    resolve_path,
    setup_logger,
)

logger = setup_logger(__name__)

REQUIRED_VIEWS = (
    "VW_SALES_DETAIL",
    "VW_KPI_SUMMARY",
    "VW_MONTHLY_TREND",
    "VW_TOP_PRODUCTS",
    "VW_REGION_PERFORMANCE",
    "VW_CATEGORY_PERFORMANCE",
    "VW_CUSTOMER_SEGMENTS",
)

EXPORT_QUERIES: dict[str, str] = {
    "kpi_summary.csv": "SELECT * FROM VW_KPI_SUMMARY",
    "top_10_products_by_sales.csv": """
        SELECT product_id, product_name, category, total_orders, units_sold,
               total_sales, sales_rank, sales_dense_rank, sales_share_pct
          FROM VW_TOP_PRODUCTS
         WHERE sales_rank <= 10
         ORDER BY sales_rank ASC, product_id ASC
         FETCH FIRST 10 ROWS ONLY
    """.strip(),
    "top_10_products_by_units.csv": """
        SELECT product_id, product_name, category, total_orders, units_sold,
               total_sales, units_rank, sales_share_pct
          FROM VW_TOP_PRODUCTS
         WHERE units_rank <= 10
         ORDER BY units_rank ASC, product_id ASC
         FETCH FIRST 10 ROWS ONLY
    """.strip(),
    "monthly_trend.csv": """
        SELECT year, month_no, year_month, line_count, total_orders, units_sold,
               total_sales, avg_order_value, prev_month_sales, mom_growth_pct,
               running_total_sales, moving_avg_3m_sales
          FROM VW_MONTHLY_TREND
         ORDER BY year ASC, month_no ASC
    """.strip(),
    "region_performance.csv": """
        SELECT region, line_count, total_orders, units_sold, total_sales,
               avg_order_value, total_profit, profit_margin_pct, region_share_pct, region_rank
          FROM VW_REGION_PERFORMANCE
         ORDER BY region_rank ASC
    """.strip(),
    "region_country_rollup.csv": """
        SELECT r.region,
               r.country,
               COUNT(DISTINCT f.order_id) AS total_orders,
               SUM(f.quantity) AS units_sold,
               ROUND(SUM(f.sales_amount), 2) AS total_sales
          FROM FACT_SALES f
          JOIN DIM_REGION r ON f.region_key = r.region_key
         GROUP BY ROLLUP(r.region, r.country)
        HAVING COUNT(*) > 0
         ORDER BY r.region NULLS LAST, total_sales DESC
    """.strip(),
    "regional_ranking_by_year.csv": """
        SELECT d.year,
               r.region,
               COUNT(DISTINCT f.order_id) AS total_orders,
               SUM(f.quantity) AS units_sold,
               ROUND(SUM(f.sales_amount), 2) AS total_sales,
               RANK() OVER (PARTITION BY d.year ORDER BY SUM(f.sales_amount) DESC) AS regional_year_rank,
               ROUND(RATIO_TO_REPORT(SUM(f.sales_amount)) OVER (PARTITION BY d.year) * 100, 2) AS year_region_share_pct
          FROM FACT_SALES f
          JOIN DIM_DATE d   ON f.date_key = d.date_key
          JOIN DIM_REGION r ON f.region_key = r.region_key
         GROUP BY d.year, r.region
         ORDER BY d.year, regional_year_rank
    """.strip(),
    "category_performance.csv": """
        SELECT category, sub_category, line_count, total_orders, units_sold,
               total_sales, total_profit, profit_margin_pct, category_share_pct
          FROM VW_CATEGORY_PERFORMANCE
         ORDER BY total_sales DESC
    """.strip(),
    "customer_quartiles_summary.csv": """
        SELECT spend_quartile,
               COUNT(*) AS customer_count,
               SUM(total_orders) AS total_orders,
               SUM(units_sold) AS units_sold,
               ROUND(MIN(total_sales), 2) AS min_customer_sales,
               ROUND(MAX(total_sales), 2) AS max_customer_sales,
               ROUND(AVG(total_sales), 2) AS avg_customer_sales,
               ROUND(SUM(total_sales), 2) AS quartile_total_sales
          FROM VW_CUSTOMER_SEGMENTS
         WHERE spend_quartile IS NOT NULL
         GROUP BY spend_quartile
         ORDER BY spend_quartile ASC
    """.strip(),
    "customer_cohorts.csv": """
        WITH first_order AS (
            SELECT c.customer_key,
                   c.customer_id,
                   TO_CHAR(MIN(d.full_date), 'YYYY-MM') AS cohort_month
              FROM FACT_SALES f
              JOIN DIM_CUSTOMER c ON f.customer_key = c.customer_key
              JOIN DIM_DATE d     ON f.date_key = d.date_key
             WHERE c.customer_id <> 'UNKNOWN'
             GROUP BY c.customer_key, c.customer_id
        )
        SELECT fo.cohort_month,
               COUNT(DISTINCT fo.customer_id) AS cohort_customers,
               COUNT(DISTINCT f.order_id) AS total_orders,
               SUM(f.quantity) AS units_sold,
               ROUND(SUM(f.sales_amount), 2) AS total_sales
          FROM first_order fo
          JOIN FACT_SALES f ON fo.customer_key = f.customer_key
         GROUP BY fo.cohort_month
         ORDER BY fo.cohort_month ASC
    """.strip(),
}


def query_to_dataframe(conn: oracledb.Connection, sql: str) -> pd.DataFrame:
    """Execute a SELECT query and return results as a lowercase-column DataFrame."""
    with conn.cursor() as cursor:
        cursor.execute(sql)
        cols = [desc[0].lower() for desc in cursor.description]
        rows = cursor.fetchall()
    return pd.DataFrame(rows, columns=cols)


def apply_views(
    conn: oracledb.Connection | None = None,
    sql_dir: Path | None = None,
) -> int:
    """Create or replace all 7 presentation views from sql/06_views.sql."""
    base_sql = sql_dir or (get_project_root() / "sql")
    own_conn = conn is None
    active_conn = conn or get_oracle_connection(as_system=False)
    try:
        return execute_sql_file(active_conn, base_sql / "06_views.sql")
    finally:
        if own_conn:
            active_conn.close()


def verify_views(conn: oracledb.Connection) -> dict[str, int]:
    """Verify every required VW_* view exists and returns cleanly when queried."""
    row_counts: dict[str, int] = {}
    with conn.cursor() as cursor:
        for view_name in REQUIRED_VIEWS:
            cursor.execute(f"SELECT COUNT(*) FROM {view_name}")
            row = cursor.fetchone()
            row_counts[view_name] = int(row[0]) if row else 0
    logger.info("Verified %d views: %s", len(row_counts), row_counts)
    return row_counts


def run_analysis_queries(
    conn: oracledb.Connection,
    sql_dir: Path | None = None,
) -> list[dict[str, Any]]:
    """Execute all queries in sql/05_analysis_queries.sql and verify zero failures."""
    base_sql = sql_dir or (get_project_root() / "sql")
    sql_path = base_sql / "05_analysis_queries.sql"
    statements = split_sql_statements(sql_path.read_text(encoding="utf-8"))
    results: list[dict[str, Any]] = []
    with conn.cursor() as cursor:
        for idx, stmt in enumerate(statements, start=1):
            cursor.execute(stmt)
            rows = cursor.fetchall()
            results.append({"query_index": idx, "row_count": len(rows)})
    logger.info("Executed all %d analysis queries from %s", len(results), sql_path.name)
    return results


def export_sql_outputs(
    conn: oracledb.Connection,
    output_dir: Path | None = None,
    config_path: str | Path | None = None,
) -> dict[str, Path]:
    """Export analytical and view snapshots as CSV files under reports/sql_outputs/."""
    config = load_config(config_path)
    out_dir = output_dir or resolve_path(
        config.get("paths", {}).get("sql_outputs_dir", "reports/sql_outputs")
    )
    out_dir.mkdir(parents=True, exist_ok=True)

    exported: dict[str, Path] = {}
    for filename, query in EXPORT_QUERIES.items():
        df = query_to_dataframe(conn, query)
        out_path = out_dir / filename
        df.to_csv(out_path, index=False, encoding="utf-8")
        exported[filename] = out_path
        logger.info("Exported %s (%d rows)", filename, len(df))
    return exported


def run_phase7(config_path: str | Path | None = None) -> dict[str, Any]:
    """Apply views, verify all 7 views, run all analysis queries, and export CSV snapshots."""
    load_env()
    with get_oracle_connection(as_system=False) as conn:
        view_stmts = apply_views(conn=conn)
        view_counts = verify_views(conn)
        query_results = run_analysis_queries(conn)
        exported = export_sql_outputs(conn, config_path=config_path)

    return {
        "view_statements_executed": view_stmts,
        "view_row_counts": view_counts,
        "analysis_queries_executed": len(query_results),
        "analysis_query_summary": query_results,
        "exported_files": {k: str(v) for k, v in exported.items()},
    }


def main() -> None:
    """CLI entrypoint for Phase 7 SQL views, analysis execution, and CSV export."""
    parser = argparse.ArgumentParser(description="Execute Phase 7 Oracle views and analysis.")
    parser.add_argument("--config", default=None, help="Optional path to config.yaml")
    args = parser.parse_args()
    summary = run_phase7(config_path=args.config)
    logger.info("Phase 7 execution complete: %d views verified, %d queries executed, %d CSVs exported.",
                len(summary["view_row_counts"]),
                summary["analysis_queries_executed"],
                len(summary["exported_files"]))


if __name__ == "__main__":
    main()
