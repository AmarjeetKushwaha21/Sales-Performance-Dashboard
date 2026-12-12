# Dashboard Cross-System Validation Report

**Validation Scope:** Web Dashboard (`dashboard/`) ↔ Local/Remote Parquet (`sales_clean.parquet`) ↔ Clean CSV (`sales_clean.csv`) ↔ Oracle SQL Snapshots (`reports/sql_outputs/`) ↔ Power BI Build Kit (`powerbi/`)  
**Automated Test Suite:** [`tests/test_dashboard.py`](../tests/test_dashboard.py) + [`tests/test_powerbi_kit.py`](../tests/test_powerbi_kit.py)

---

## 1. Metric Reconciliation Matrix (Full Unfiltered Dataset: `2010-12-01` to `2011-12-09`)

| Metric | Oracle `VW_KPI_SUMMARY` (`kpi_summary.csv`) | Web Dashboard (`compute_kpis`) | Variance | Status |
|---|---:|---:|---:|---|
| Clean Row Count (`total_lines`) | `534,129` | `534,129` | `0` | **PASS** |
| Total Net Sales (`total_sales`) | `9,748,131.07` | `9,748,131.07` | `0.00` | **PASS** |
| Total Orders (`total_orders`) | `23,796` | `23,796` | `0` | **PASS** |
| Units Sold (`units_sold`) | `5,296,860` | `5,296,860` | `0` | **PASS** |
| Average Order Value (`avg_order_value`) | `409.65` | `409.65` | `0.00` | **PASS** |
| Unique Identified Customers | `4,371` | `4,371` | `0` | **PASS** |
| Return Lines (`is_return_flag = 1`) | `9,251` | `9,251` | `0` | **PASS** |
| Return Rate % | `1.732%` | `1.732%` | `0.000%` | **PASS** |
| Return Sales Amount | `-893,979.73` | `-893,979.73` | `0.00` | **PASS** |

---

## 2. Granular Breakdown Validation

- **Monthly Sales Trend (`13` months, `2010-12` .. `2011-12`)**: Every monthly `total_sales` value produced by `dashboard.calculations.compute_monthly_trend()` matches [`reports/sql_outputs/monthly_trend.csv`](../reports/sql_outputs/monthly_trend.csv) (`VW_MONTHLY_TREND`) within `0.05` (automated assertion in `test_dashboard_reconciles_with_verified_sql_outputs`).
- **Regional Sales (`6` macro-regions)**: Every regional `total_sales` value produced by `compute_regional_performance()` matches [`reports/sql_outputs/region_performance.csv`](../reports/sql_outputs/region_performance.csv) (`VW_REGION_PERFORMANCE`) within `0.05`.
- **Top 10 Products (by Sales & by Units Sold)**: Exact `product_id` ordering (`DOT`, `22423`, `47566`, `85123A`, `85099B`, `23084`, `POST`, `22086`, `84879`, `79321` for sales; `22197`, `84077`, `85099B`, ... for units) matches [`top_10_products_by_sales.csv`](../reports/sql_outputs/top_10_products_by_sales.csv) and [`top_10_products_by_units.csv`](../reports/sql_outputs/top_10_products_by_units.csv).
- **Power BI `.pbix` Values**: [`reports/powerbi_values.json`](../reports/powerbi_values.json) remains **`PENDING`** until the user manually builds `powerbi/SalesPerformance.pbix`, enters Page 4 numbers, and re-runs `python -m src.pipeline --stage recon`.

---

## 3. Automated Test Coverage (`tests/test_dashboard.py`)

| Test Case | What Was Validated | Result |
|---|---|---|
| `test_normalize_schema_supports_oracle_and_missing_values` | Oracle (`full_date`, `month_no`) vs CSV/Parquet schema alignment + `UNKNOWN` / `Unknown Product` imputation | **PASS** |
| `test_oracle_first_fallback_sanitizes_secrets` | Oracle-first connection priority and secret-free sanitized fallback when Oracle fails | **PASS** |
| `test_data_loader_priority_remote_parquet_local_parquet_and_csv` | Remote Parquet (`SALES_PARQUET_URL`), timeout/HTTP/corrupt-Parquet handling, Local Parquet, Local CSV, leading-zero ID preservation, and missing-all `DataSourceError` | **PASS** |
| `test_kpi_filtering_and_empty_dataset_handling` | KPI math, date/region/return filters, and zero-row graceful handling across all calculation helpers | **PASS** |
| `test_charts_and_formatters_work_cleanly` | Neutral formatters and Plotly figures (`line`, `horizontal bar`, `vertical bar`, `donut`, `scatter`) | **PASS** |
| `test_dashboard_navigation_and_pages_via_apptest` | Streamlit `AppTest` rendering across all 6 pages + filters + `Clear Filters` without exceptions | **PASS** |
| `test_streamlit_no_duplicate_nav_configuration` | Verifies `.streamlit/config.toml` (`showSidebarNavigation = false`) and CSS hiding duplicate multipage nav | **PASS** |
| `test_reconciliation_report_parser_and_sql_snapshots_exist` | Parsing `PASS` / `FAIL` / `PENDING` summary counts from `reports/reconciliation_report.md` | **PASS** |
| `test_dashboard_reconciles_with_verified_sql_outputs` | Full 534,129-row parity across BOTH Local Parquet (`sales_clean.parquet`) and Local CSV (`sales_clean.csv`) vs Oracle SQL outputs | **PASS** |
