# Phase Log

## Phase 1 — Scaffolding, Problem Statement, KPI Definitions

- **Status**: Completed scaffolding & documentation; **`make setup` gate unverified / failed to execute in tool runner**
- **Completed Date**: 2026-12-10

### What Was Built
1. **Project Configuration & Setup**:
   - `.gitignore`, `.env.example`, `requirements.txt`, `Makefile`, `docker-compose.yml` (stub), `.github/workflows/ci.yml` (skeleton)
   - `config/config.yaml` (relative paths, date parsing rules, critical columns, imputations, negative amount policy, region normalization, Oracle batch config, 0.1% reconciliation tolerance)
   - `config/column_mapping.yaml` (canonical retail star-schema skeleton mapping)
2. **Repository Layout & Stubs**:
   - `data/{raw,interim,processed,quarantine,sample}/.gitkeep`
   - `src/{__init__.py,utils.py,profiling.py,cleaning.py,pipeline.py,oracle_loader.py,reconcile.py}`
   - `notebooks/{01_profiling.ipynb,02_cleaning.ipynb}`
   - `sql/{00_user_and_grants.sql,01_ddl_staging.sql,02_ddl_star_schema.sql,03_load_dimensions.sql,04_load_fact.sql,05_analysis_queries.sql,06_views.sql,07_reconciliation.sql,99_drop_all.sql}`
   - `powerbi/{README_powerbi.md,data_model.md,measures.dax,report_layout_spec.md,theme.json}`
   - `reports/{data_quality_report.md,reconciliation_report.md,insights_summary.md,figures/.gitkeep}`
   - `tests/{__init__.py,test_cleaning.py,test_reconcile.py}`
   - `docs/{erd.md,data_dictionary.md,assumptions.md}`
3. **Phase 1 Core Documentation**:
   - `docs/problem_statement.md`: Business context, stakeholders (Head of Sales, Regional Managers, Category Managers, Data Engineering/Finance), business questions, scope/out-of-scope, acceptance criteria.
   - `docs/kpi_definitions.md`: 9 unambiguous KPIs (`Total Sales`, `Total Orders`, `Units Sold`, `Average Order Value`, `Unique Customers`, `Sales MoM Growth %`, `Region Share %`, `Return / Cancellation Rate %`, `Profit Margin %`) plus 2 reconciliation measures (`Row Count (Recon)`, `Total Sales (Recon)`), with exact formulas, grain, source columns, DAX names, and SQL views.
   - `docs/architecture.md`: Mermaid end-to-end pipeline diagram, layer table, technology stack, and reconciliation controls.
   - `docs/assumptions.md`: Initial schema, policy, and environment assumptions.

### Gate Check Results
- **All Phase 1 files exist**: **PASS** (created via `write_file`).
- **KPI formulas unambiguous**: **PASS** (9 KPIs defined with exact formulas, zero-denominator handling, grain, source columns, DAX names, and SQL views).
- **`make setup` works**: **FAILED TO RUN / BLOCKED** — `run_command` failed on every attempt (both sandboxed and unsandboxed) with `exec: "c:\\Users\\amarj\\Desktop\\hcl_project\\powershell": executable file not found in %PATH%`. Consequently, `make setup` (and Python/venv creation) could not be executed or verified in this environment.

### Manual Steps Before Phase 2
1. Ensure `C:\Windows\System32\WindowsPowerShell\v1.0` is in `%PATH%` (if you want the agent to run terminal commands in future phases), and run `make setup` (or `python -m venv .venv` + `.venv\Scripts\pip install -r requirements.txt`) locally to verify the virtual environment.
2. Download your chosen Kaggle retail/e-commerce sales CSV into `data/raw/` and provide the filename (and optionally the Kaggle dataset URL for README documentation) before replying `"continue"` for Phase 2.

---

## Phase 2 — Data Acquisition and Profiling

- **Status**: Code, config, notebook, and docs built; **gate blocked on command execution (`powershell` missing in `%PATH%`)**
- **Completed Date**: 2026-12-10

### What Was Built
1. **Kaggle Download Documentation ([`README.md`](../README.md))**:
   - Documented both manual browser download and `kaggle` CLI download (`kaggle datasets download ...`) using `.env` credentials, with reminder not to commit raw files > 50 MB (`data/raw/*` gitignored).
2. **Configuration & Column Mapping**:
   - [`config/config.yaml`](../config/config.yaml): Set `paths.raw_file: "data/raw/data.csv"`, `ingestion.encoding: "ISO-8859-1"` with fallbacks, profiling candidate columns, and `date_formats` including `%m/%d/%Y %H:%M` and `%d/%m/%Y %H:%M`.
   - [`config/column_mapping.yaml`](../config/column_mapping.yaml): Defined `raw_to_canonical` mappings (supporting `data.csv` / Online Retail headers as well as Superstore fallback headers) and `derived_defaults` (`region_fallback_column: "country"`, `compute_sales_if_missing: true`).
3. **Profiling & Pipeline Modules**:
   - [`src/utils.py`](../src/utils.py): Config/YAML loading, relative path resolution, `.env` loading, logging, raw CSV discovery/encoding fallback reader, and JSON writer.
   - [`src/profiling.py`](../src/profiling.py): Computes row/column counts, column dtypes/null counts/null %, exact & business-key duplicates, numeric ranges/negatives/zeros/top-5/bottom-5, per-format date parse failures, categorical top-10/bottom-10 distributions, `Decimal`-based `reports/baseline.json`, `reports/profiling_raw.json`, `reports/profiling_raw.md`, and deterministic 1,000-row sample (`data/sample/sales_sample_1000.csv`).
   - [`src/pipeline.py`](../src/pipeline.py): Implemented `--stage profile` CLI dispatcher (later stages raise `NotImplementedError` until their respective phases).
   - [`notebooks/01_profiling.ipynb`](../notebooks/01_profiling.ipynb): Reproducible notebook calling `src.profiling.run_profiling()`.
4. **Documentation**:
   - [`docs/data_dictionary.md`](../docs/data_dictionary.md): Drafted canonical schema and mapping table (marked pending live verification from `reports/profiling_raw.json`).
   - [`docs/assumptions.md`](../docs/assumptions.md): Recorded Phase 2 observations and assumptions.

### Gate Check Results
- **Raw dataset present**: **PASS** (`data/raw/data.csv` exists on disk, `45,580,638` bytes).
- **Run `python -m src.pipeline --stage profile` & generate `reports/baseline.json` / `reports/profiling_raw.*`**: **FAILED TO RUN / BLOCKED** — `run_command` failed with `exec: "c:\\Users\\amarj\\Desktop\\hcl_project\\powershell": executable file not found in %PATH%`. No numbers were fabricated; `reports/baseline.json`, `reports/profiling_raw.json`, and `reports/profiling_raw.md` remain ungenerated until the command runs.
- **Mapping file complete**: **DRAFTED / PENDING HEADER VERIFICATION** — needs confirmation against `reports/profiling_raw.json` once `profile` executes.

### Manual Steps Before Phase 3
1. Run `python -m src.pipeline --stage profile` (e.g., `.venv\Scripts\python.exe -m src.pipeline --stage profile`) so `reports/baseline.json`, `reports/profiling_raw.json`, `reports/profiling_raw.md`, and `data/sample/sales_sample_1000.csv` are generated from `data/raw/data.csv`.
2. (Recommended) Ensure `C:\Windows\System32\WindowsPowerShell\v1.0` is in `%PATH%` so the agent can execute Python and `pytest` commands directly in Phase 3+.
3. Optionally share the Kaggle dataset URL/slug so it can be recorded in `README.md`.

---

## Phase 3 — Cleaning Pipeline (pandas)

- **Status**: Code, notebook, config refinements, and unit tests built; **gate blocked on command execution (`powershell` missing in `%PATH%`)**
- **Completed Date**: 2026-12-10

### What Was Built
1. **Verified Profiling Inputs & Updated Config/Docs**:
   - Inspected [`reports/profiling_raw.json`](../reports/profiling_raw.json), [`reports/profiling_raw.md`](../reports/profiling_raw.md), [`reports/baseline.json`](../reports/baseline.json), and [`data/sample/sales_sample_1000.csv`](../data/sample/sales_sample_1000.csv) (`541,909` rows, `8` columns, `raw_total_sales = 9,747,747.93`, `0` date parse failures under `%m/%d/%Y %H:%M`).
   - Updated [`config/config.yaml`](../config/config.yaml) with country-to-macro-region normalization (`United Kingdom`, `Europe`, `Asia-Pacific`, `Middle East & Africa`, `Americas`, `Unknown`), `business_key: ["order_id", "order_line_no"]`, `reject_non_positive_unit_price: true`, and `return_indicator_regex: "^(?:C\\d+|RET)"`.
   - Updated [`docs/data_dictionary.md`](../docs/data_dictionary.md) and [`docs/assumptions.md`](../docs/assumptions.md) with observed profiling numbers and Phase 3 cleaning rules.
2. **Cleaning Pipeline ([`src/cleaning.py`](../src/cleaning.py) & [`src/pipeline.py`](../src/pipeline.py))**:
   - Implemented small, composable step functions each returning `(clean_df, rejected_df)` in order:
     1. `standardize_columns` (snake_case, mapping, whitespace trim, `CustomerID` `.0` cleanup, fallback `region` from `country`, raw sales capture)
     2. `validate_dates` (`BAD_DATE`, `FUTURE_DATE`, multi-format parsing with `dayfirst` support)
     3. `handle_nulls` (`NULL_CRITICAL` quarantine + config-driven non-critical imputations)
     4. `deduplicate` (`DUP_EXACT` + `DUP_KEY` keeping latest/most-complete record)
     5. `validate_amounts_and_returns` (`BAD_AMOUNT`, `NEG_AMOUNT` or `is_return_flag = 1` per `negative_amount_policy`, plus flag-only IQR `is_outlier_flag`)
     6. `add_derived_columns` (`sales_amount`, `order_line_no`, `year`, `month`, `year_month`, recompute mismatch check)
     7. `normalize_regions` (canonical region mapping + unmapped logging)
   - Implemented `clean_dataframe` and `run_cleaning` writing `data/processed/sales_clean.csv`, `data/quarantine/rejects.csv`, and `reports/cleaning_summary.json` with `Decimal` Bridge Identity assertions (`raw_row_count == clean_row_count + rejected_row_count` and `raw_total_sales == clean_total_sales + rejected_total_sales + adjustments`).
   - Wired `--stage clean` in [`src/pipeline.py`](../src/pipeline.py).
3. **Notebook & Tests**:
   - [`notebooks/02_cleaning.ipynb`](../notebooks/02_cleaning.ipynb): Calls `src.cleaning.run_cleaning()` and verifies bridge identity and reject breakdown.
   - [`tests/test_cleaning.py`](../tests/test_cleaning.py): 10 unit tests covering each cleaning rule, `flag_as_return` vs `reject` negative policies, region normalization, bridge identity, and dual idempotency (repeat run + fixed-point re-cleaning).

### Gate Check Results
- **Phase 3 code, notebook, and unit tests implemented**: **PASS** (authored & reviewed against Phase 2 profiling outputs).
- **`pytest -m "not integration"` & `python -m src.pipeline --stage clean` (bridge identity on `data.csv`)**: **FAILED TO RUN / BLOCKED** — `run_command` failed with `exec: "c:\\Users\\amarj\\Desktop\\hcl_project\\powershell": executable file not found in %PATH%`. Outputs (`data/processed/sales_clean.csv`, `data/quarantine/rejects.csv`, `reports/cleaning_summary.json`) and test pass results cannot be reported until executed locally.

### Manual Steps Before Phase 4
1. Run the unit tests and Phase 3 cleaning stage locally from the repo root:
   ```powershell
   pytest -m "not integration"
   python -m src.pipeline --stage clean
   ```
2. Verify all 10 tests pass and `reports/cleaning_summary.json` reports `"bridge_identity_rows_ok": true` and `"bridge_identity_sales_ok": true`, then reply **"continue"** for Phase 4.

---

## Phase 4 — Data Quality Report

- **Status**: Code (`src/profiling.py --report`) and unit tests (`tests/test_dq_report.py`) implemented; **execution & gate verification blocked on command runner (`powershell` missing in `%PATH%`)**
- **Completed Date**: 2026-12-10

### What Was Built
1. **Inspected Real Phase 3 Outputs**:
   - Verified [`reports/cleaning_summary.json`](../reports/cleaning_summary.json): `raw_row_count = 541,909`, `clean_row_count = 534,129`, `rejected_row_count = 7,780` (`DUP_EXACT`: `5,268` / `21,740.98`; `BAD_AMOUNT`: `2,512` / `-22,124.12`), `raw_total_sales = 9,747,747.93`, `clean_total_sales = 9,748,131.07`, `rejected_total_sales = -383.14`, `adjustments = 0.00`, `returns_flagged_count = 9,251`, `outliers_flagged_count = 45,114`, `unmapped_region_count = 442` (`Unspecified`).
   - Verified [`data/processed/sales_clean.csv`](../data/processed/sales_clean.csv) (`534,130` lines incl. header) and [`data/quarantine/rejects.csv`](../data/quarantine/rejects.csv) (`7,781` lines incl. header).
2. **Data Quality Report Generator ([`src/profiling.py`](../src/profiling.py))**:
   - Implemented `generate_dq_report()` wired to `python -m src.profiling --report` (without modifying `src/cleaning.py`).
   - Computes post-cleaning metrics directly from `data/processed/sales_clean.csv` and verifies row count parity against `reports/cleaning_summary.json`.
   - Computes the 4-dimension **DQ Scorecard** (`Completeness`, `Uniqueness`, `Validity`, `Consistency` %) with explicit formulas and before/after deltas.
   - Formats up to 5 example quarantined rows per reject reason from `data/quarantine/rejects.csv` with personal identifiers masked (`customer_id` -> `***XX`, `customer_name` -> `***`).
   - Documents active rules and thresholds dynamically from `config/config.yaml` and `config/column_mapping.yaml`, plus assumptions and residual risks.
   - Generates 4 PNG figures in `reports/figures/` using headless `matplotlib` (`Agg` backend):
     - `null_percentage_by_column.png`
     - `rejects_by_reason.png`
     - `sales_before_vs_after.png`
     - `dq_scorecard.png`
3. **Unit Tests ([`tests/test_dq_report.py`](../tests/test_dq_report.py))**:
   - Added unit tests for `_mask_personal_value()` and end-to-end `generate_dq_report()` output verification (report sections, masked PII, and all 4 PNG charts).

### Gate Check Results
- **Phase 4 generator & tests implemented**: **PASS**
- **Run `pytest -m "not integration"` & `python -m src.profiling --report` & verify generated `reports/data_quality_report.md` / `reports/figures/*.png`**: **FAILED TO RUN / BLOCKED** — `run_command` failed with `exec: "c:\\Users\\amarj\\Desktop\\hcl_project\\powershell": executable file not found in %PATH%`. Therefore, `reports/data_quality_report.md` still contains the Phase 1 placeholder and the 4 PNG charts have not been generated yet.

### Manual Steps Before Phase 5
1. Run the unit tests and Phase 4 report generator locally from the repo root:
   ```powershell
   pytest -m "not integration"
   python -m src.profiling --report
   ```
2. Inspect [`reports/data_quality_report.md`](../reports/data_quality_report.md) and the 4 PNGs in `reports/figures/` to confirm every metric matches [`reports/cleaning_summary.json`](../reports/cleaning_summary.json) and [`reports/profiling_raw.json`](../reports/profiling_raw.json), then reply **"continue"** for Phase 5.

---

## Phase 5 — Oracle Environment and Data Model

- **Status**: **COMPLETE**
- **Completed Date**: 2026-12-12

### What Was Built
1. **Docker & Oracle Environment ([`docker-compose.yml`](../docker-compose.yml))**:
   - Configured `gvenzl/oracle-free:23-slim` with literal port mapping `"1521:1521"`, persistent volume `oracle_data:/opt/oracle/oradata`, `.env`-driven `ORACLE_PASSWORD` (`${ORACLE_SYSTEM_PASSWORD:-${ORACLE_PASSWORD}}`), and `healthcheck.sh`.
   - Documented connect strings (`localhost:1521/FREEPDB1` for Oracle Free, `localhost:1521/XEPDB1` for XE 21c) and fallback instructions for an existing local Oracle 19c+ instance.
2. **Oracle SQL Scripts**:
   - [`sql/00_user_and_grants.sql`](../sql/00_user_and_grants.sql): Idempotent PL/SQL block creating/updating `SALES_DW` with `QUOTA UNLIMITED ON USERS` and privileges (`CREATE SESSION`, `CREATE TABLE`, `CREATE VIEW`, `CREATE SEQUENCE`, `CREATE PROCEDURE`).
   - [`sql/01_ddl_staging.sql`](../sql/01_ddl_staging.sql): Staging, quarantine, and audit tables (`STG_SALES_RAW` matching all 26 columns of `sales_clean.csv` + `load_batch_id` + `loaded_at`, `DQ_REJECTS`, `ETL_RUN_LOG`, `RECON_RESULT`) with indexes and comments.
   - [`sql/02_ddl_star_schema.sql`](../sql/02_ddl_star_schema.sql): Star schema (`DIM_DATE`, `DIM_PRODUCT`, `DIM_CUSTOMER`, `DIM_REGION`, `FACT_SALES`) with identity/surrogate keys, composite unique `(order_id, order_line_no)`, PK/FK/CHECK constraints, FK indexes, and table/column comments.
   - [`sql/99_drop_all.sql`](../sql/99_drop_all.sql): Idempotent teardown script dropping `VW_*` views and all staging/warehouse/audit tables.
3. **ERD & DDL Runner**:
   - [`docs/erd.md`](../docs/erd.md): Mermaid `erDiagram` for both the star schema and staging/audit tables, plus `mmdc` PNG export command (`docs/erd.png` optional if `mmdc` is installed).
   - [`src/oracle_loader.py`](../src/oracle_loader.py) & [`src/pipeline.py`](../src/pipeline.py): Implemented `split_sql_statements()`, `init_schema_user()`, `run_ddl()`, and `--stage ddl` (`run_load()` left stubbed for Phase 6).
   - [`tests/test_oracle_ddl.py`](../tests/test_oracle_ddl.py): Non-DB unit tests verifying SQL/PLSQL statement splitting, staging/star-schema DDL coverage, constraints/indexes, and `docker-compose.yml` structure.

### Gate Check Results (Verified)
- **Oracle Free 23c container**: **PASS** — started successfully with Docker persistent volume (`oracle_data`) created; container health status: `healthy`.
- **Oracle user & grants (`sql/00_user_and_grants.sql`)**: **PASS** — executed successfully.
- **Staging & audit DDL (`sql/01_ddl_staging.sql`)**: **PASS** — executed successfully.
- **Star schema DDL (`sql/02_ddl_star_schema.sql`)**: **PASS** — executed successfully.
- **ERD documentation (`docs/erd.md`)**: **PASS** — exists and covers star schema plus staging/audit tables.
- **Unit tests (`pytest -m "not integration"`)**: **PASS** — `16 passed, 0 failed` (`tests/test_cleaning.py`: 10, `tests/test_dq_report.py`: 2, `tests/test_oracle_ddl.py`: 4).

### Exact Commands Executed for Phase 5 Gate
```powershell
docker compose up -d
docker compose ps
python -m src.oracle_loader --init-user --ddl
.\.venv\Scripts\python.exe -m pytest -m "not integration"
```

### Ready for Phase 6
- Oracle container is healthy with `SALES_DW` schema objects created; reply **"continue"** to begin Phase 6 (Load into Oracle).

---

## Phase 6 — Load into Oracle

- **Status**: **COMPLETE**
- **Completed Date**: 2026-12-12

### What Was Built
1. **Oracle Bulk Loader & Pipeline Integration**:
   - [`src/oracle_loader.py`](../src/oracle_loader.py): Implemented thin-mode `python-oracledb` bulk loading (`run_load`, `_prepare_staging_rows`, `_prepare_reject_rows`, `_bulk_insert_batches`, `_truncate_table`, `_insert_etl_run_log`, `_update_etl_run_log`, `_verify_post_load`, `generate_batch_id`) using `.env` credentials, `config/config.yaml` batch size (`5000`), `executemany(..., batcherrors=True)`, and `ETL_RUN_LOG` auditing.
   - [`src/pipeline.py`](../src/pipeline.py): Wired `--stage load` to `run_load()`.
   - [`src/utils.py`](../src/utils.py): Updated `load_env()` (`override=True`) so `.env` overrides stale shell environment variables cleanly.
2. **Idempotent SQL Load Scripts**:
   - [`sql/03_load_dimensions.sql`](../sql/03_load_dimensions.sql): Idempotent `MERGE` statements generating continuous `DIM_DATE` rows (`MIN` to `MAX` `order_date`) and loading `DIM_PRODUCT`, `DIM_CUSTOMER`, and `DIM_REGION` (null-safe `DECODE` geography matching).
   - [`sql/04_load_fact.sql`](../sql/04_load_fact.sql): Idempotent `MERGE INTO FACT_SALES` keyed on `(order_id, order_line_no)` joining all 4 dimension surrogate keys.
3. **Tests**:
   - [`tests/test_oracle_loader.py`](../tests/test_oracle_loader.py) & [`pytest.ini`](../pytest.ini): Added 7 mocked unit tests plus 1 `@pytest.mark.integration` test verifying live Oracle load idempotency.

### Gate Check Results (Verified)
- **Oracle staging (`STG_SALES_RAW`)**: **PASS** — `534,129` rows loaded (`0` failed).
- **Fact table (`FACT_SALES`)**: **PASS** — `534,129` rows loaded (matches `clean_row_count`).
- **Rejected records (`DQ_REJECTS`)**: **PASS** — `7,780` rows loaded (`0` failed).
- **Dimension counts**:
  - `DIM_DATE`: `374`
  - `DIM_PRODUCT`: `3,938`
  - `DIM_CUSTOMER`: `4,372`
  - `DIM_REGION`: `38`
- **Orphan foreign keys**: **PASS** — `0` orphan FKs.
- **Unit tests (`pytest -m "not integration"`)**: **PASS** — `23 passed, 0 failed`.
- **Integration test (`pytest -m integration`)**: **PASS** — `1 passed`, including re-run idempotency verification.

### Ready for Phase 7
- Oracle star schema and quarantine tables are populated and verified; reply **"continue"** to begin Phase 7 (SQL Analysis, Views, Window Functions).

---

## Phase 7 — SQL Analysis, Views, Window Functions

- **Status**: **COMPLETE**
- **Completed Date**: 2026-12-12

### What Was Built
1. **Analytical SQL Queries ([`sql/05_analysis_queries.sql`](../sql/05_analysis_queries.sql))**:
   - Implemented and executed 13 analytical queries covering: star-schema joins + `LEFT JOIN` orphan FK anti-check (`0` orphans), `GROUP BY / HAVING / ROLLUP` (year-month, region-country, category-subcategory), Top 10 products by sales and by units (`RANK()`, `DENSE_RANK()`, `FETCH FIRST 10 ROWS ONLY`), monthly trend (`LAG()` MoM growth %, `SUM() OVER` running total, 3-month moving average), yearly regional ranking (`RANK() OVER (PARTITION BY year ...)`), customer analysis (`NTILE(4)` quartiles, `ROW_NUMBER()` latest order, first-order-date cohorts), and contribution % (`RATIO_TO_REPORT()` + `SUM() OVER ()`).
2. **Power BI Presentation Views ([`sql/06_views.sql`](../sql/06_views.sql))**:
   - Created and verified all 7 views aligned 1:1 with [`docs/kpi_definitions.md`](../docs/kpi_definitions.md):
     - `VW_SALES_DETAIL` (`534,129` rows)
     - `VW_KPI_SUMMARY` (`1` row: `total_sales = 9,748,131.07`, `total_orders = 23,796`, `units_sold = 5,296,860`, `avg_order_value = 409.65`, `unique_customers = 4,371`, `return_rate_pct = 1.732%`)
     - `VW_MONTHLY_TREND` (`13` rows: `2010-12` to `2011-12`)
     - `VW_TOP_PRODUCTS` (`3,938` rows; top product by sales: `DOT` / `DOTCOM POSTAGE` = `206,245.48`)
     - `VW_REGION_PERFORMANCE` (`6` macro-regions; top region: `United Kingdom` = `8,209,328.69` / `84.2144%`)
     - `VW_CATEGORY_PERFORMANCE` (`1` placeholder row: `General Retail` / `Unspecified`)
     - `VW_CUSTOMER_SEGMENTS` (`4,372` rows incl. `UNKNOWN` separated from `NTILE(4)` quartiles)
3. **Runner & Real Query Snapshots ([`src/sql_analysis.py`](../src/sql_analysis.py), `reports/sql_outputs/`)**:
   - Exported 10 real CSV snapshots from Oracle: `kpi_summary.csv`, `top_10_products_by_sales.csv`, `top_10_products_by_units.csv`, `monthly_trend.csv`, `region_performance.csv`, `region_country_rollup.csv`, `regional_ranking_by_year.csv`, `category_performance.csv`, `customer_quartiles_summary.csv`, `customer_cohorts.csv`.
4. **Validation Tests ([`tests/test_sql_analysis.py`](../tests/test_sql_analysis.py))**:
   - Validated SQL/view structure, Top 10 products (by sales & by units) parity against `pandas` on `data/processed/sales_clean.csv`, monthly trend parity (line counts, orders, units, sales, AOV, MoM %, running total, 3M moving average) against `pandas`, and live Oracle views/queries via `@pytest.mark.integration`.

### Gate Check Results (Verified)
- **All 13 analysis queries executed cleanly on Oracle**: **PASS**
- **All 7 `VW_*` views created and verified**: **PASS**
- **Top 10 products & Monthly trend match `pandas` on `sales_clean.csv`**: **PASS**
- **SQL result snapshots saved under `reports/sql_outputs/`**: **PASS** (`10` CSVs)
- **`pytest -m "not integration"`**: **PASS** (`26 passed, 2 deselected`)
- **`pytest tests/test_sql_analysis.py -m integration`**: **PASS** (`1 passed`)
- **`ruff check src/sql_analysis.py tests/test_sql_analysis.py`**: **PASS** (`All checks passed!`)

### Ready for Phase 8
- Reply **"continue"** to begin Phase 8 (Reconciliation: CSV <-> Oracle <-> Power BI).

---

## Phase 8 — Reconciliation (CSV <-> Oracle <-> Power BI)

- **Status**: **COMPLETE** (All CSV & Oracle checks `PASS`; Power BI checks explicitly `PENDING` until manual `.pbix` build)
- **Completed Date**: 2026-12-12

### What Was Built
1. **Reconciliation SQL ([`sql/07_reconciliation.sql`](../sql/07_reconciliation.sql))**:
   - Implemented 3 reconciliation queries comparing `STG_SALES_RAW` and `FACT_SALES` overall (row count, total sales, total quantity, distinct orders, min/max date, batch ID), by region (`FULL OUTER JOIN`), and by month (`FULL OUTER JOIN`).
2. **Decimal Reconciliation Engine ([`src/reconcile.py`](../src/reconcile.py) & [`src/pipeline.py`](../src/pipeline.py))**:
   - Implemented exact `Decimal` cross-system reconciliation across Raw CSV (`reports/baseline.json`), Clean CSV (`data/processed/sales_clean.csv`), Quarantine (`data/quarantine/rejects.csv`), Oracle `STG_SALES_RAW` & `FACT_SALES`, and Power BI (`reports/powerbi_values.json`).
   - Enforces raw-to-clean bridge (`541,909 = 534,129 + 7,780`, `9,747,747.93 = 9,748,131.07 + (-383.14) + 0.00`), identical row counts, `<= 0.1%` sales tolerance overall, across all 6 regions, and across all 13 months, plus quantity, distinct orders, and min/max date parity.
   - Persists check records to Oracle `RECON_RESULT` (`43` rows inserted: `23 PASS`, `20 PENDING`, `0 FAIL`), generates [`reports/reconciliation_report.md`](../reports/reconciliation_report.md), and exits non-zero if any check fails.
   - Wired `--stage recon` in [`src/pipeline.py`](../src/pipeline.py).
3. **Power BI Template ([`reports/powerbi_values.json`](../reports/powerbi_values.json))**:
   - Created `PENDING` JSON template with overall metrics, all 6 region keys, all 13 `year_month` keys, and exact DAX measures required to populate values after building Power BI.
4. **Tests ([`tests/test_reconcile.py`](../tests/test_reconcile.py))**:
   - Added 5 unit tests (SQL structure, raw-to-clean bridge + `PENDING` Power BI handling, row-count & `0.1%` sales tolerance, region/month failure detection, non-zero CLI exit on `FAIL` + `RECON_RESULT` insert) plus 1 live Oracle integration test.

### Gate Check Results (Verified)
- **Raw-to-clean bridge**: **PASS** (`0.00` diff, `0.000000%`)
- **Clean CSV vs Oracle `STG_SALES_RAW` & `FACT_SALES`**: **PASS** (`534,129` rows, `9,748,131.07` sales, `5,296,860.00` quantity, `23,796` distinct orders, `2010-12-01` to `2011-12-09`; `0.00` diff)
- **Region-wise (6 regions) & Month-wise (13 months) reconciliation**: **PASS** (`0.00` diff on every bucket)
- **Power BI stage**: **PENDING** (`24` checks awaiting manual entry in `reports/powerbi_values.json`)
- **Oracle `RECON_RESULT` persistence**: **PASS** (`23 PASS`, `20 PENDING` stored; `0` tables dropped/truncated)
- **`pytest -m "not integration"`**: **PASS** (`31 passed, 3 deselected`)
- **`pytest tests/test_reconcile.py -m integration`**: **PASS** (`1 passed`)
- **`ruff check src/reconcile.py tests/test_reconcile.py`**: **PASS** (`All checks passed!`)

### Ready for Phase 9
- Reply **"continue"** to begin Phase 9 (Power BI Build Kit).

---

## Phase 9 — Power BI Build Kit

- **Status**: **COMPLETE** (Build kit authored & verified consistent; `.pbix` assembly, screenshots, and Power BI reconciliation remain **MANUAL / PENDING** user build in Power BI Desktop)
- **Completed Date**: 2026-12-12

### What Was Built
1. **Build Guide ([`powerbi/README_powerbi.md`](../powerbi/README_powerbi.md))**:
   - Step-by-step Windows Power BI Desktop setup, 64-bit Oracle ODAC/Client requirement, `localhost:1521/FREEPDB1` Import-mode connection (`SALES_DW`, no secrets), loading all 7 `VW_*` views plus `DIM_DATE`, `DQ_REJECTS`, `RECON_RESULT`, Power Query type verification, and refresh workflow.
2. **Data Model Specification ([`powerbi/data_model.md`](../powerbi/data_model.md))**:
   - Documented all 7 views and 3 supporting tables, active `1:*` single-direction relationships (`DIM_DATE[date_key] -> VW_SALES_DETAIL[date_key]` and `VW_CUSTOMER_SEGMENTS[customer_key] -> VW_SALES_DETAIL[customer_key]`), why pre-aggregated summary views and audit tables remain disconnected, `DIM_DATE` Date Table marking (`full_date`), hidden FKs, and Date/Geography/Product hierarchies (explicitly noting `state`/`city` nulls and placeholder `category`/`sub_category` in `data.csv`).
3. **DAX Measures ([`powerbi/measures.dax`](../powerbi/measures.dax))**:
   - Implemented all required measures across display folders `01 Core KPIs`..`05 Reconciliation`: `Total Sales`, `Total Orders`, `Units Sold`, `Avg Order Value`, `Unique Customers` (excludes `"UNKNOWN"`), `Sales LY`, `Sales MoM %`, `Region Share %`, `Return Rate %` (`Return Lines / Total Lines`, distinct from `Return Sales Value`), `Row Count (Recon)`, `Total Sales (Recon)`, plus supporting layout/recon measures (`Return Lines`, `Return Sales Value`, `Positive Sales`, `Category Share %`, `Product Sales Rank`, `Min Order Date`, `Max Order Date`, `Rejected Rows (Recon)`, `Rejected Sales (Recon)`).
   - Excluded `Profit Margin %` (no `profit` in `data.csv`) and used neutral `#,##0.00` formatting (no INR assumption).
4. **4-Page Layout Specification & Theme ([`powerbi/report_layout_spec.md`](../powerbi/report_layout_spec.md), [`powerbi/theme.json`](../powerbi/theme.json))**:
   - Designed Page 1 (Executive Overview), Page 2 (Regional & Category), Page 3 (Product & Customer), Page 4 (Data Quality & Reconciliation), Tooltip page, Order Line Drill-Through page, 3+ synced slicers (excluded from Page 4), Reset Filters bookmark, and colorblind-safe Okabe-Ito theme.
   - Documented `reports/powerbi_values.json` capture steps (leaving `reports/powerbi_values.json` at `PENDING`).
5. **Checklists & Consistency Tests**:
   - [`powerbi/build_checklist.md`](../powerbi/build_checklist.md) and [`powerbi/screenshot_checklist.md`](../powerbi/screenshot_checklist.md).
   - [`tests/test_powerbi_kit.py`](../tests/test_powerbi_kit.py): 4 consistency tests verifying file presence, valid theme JSON, every layout measure exists in `measures.dax`, every DAX `Table[column]` matches the Oracle schema, no `Profit Margin %` or `₹` assumptions, all 7 views documented, and `reports/powerbi_values.json` still `PENDING`.

### Gate Check Results (Verified)
- **Kit complete and internally consistent**: **PASS**
- **`pytest -m "not integration"`**: **PASS** (`35 passed, 3 deselected`)
- **`ruff check tests/test_powerbi_kit.py`**: **PASS** (`All checks passed!`)
- **`powerbi/SalesPerformance.pbix` & Power BI reconciliation**: **MANUAL / PENDING** (not generated by code)

### Ready for Phase 10
- Reply **"continue"** when you are ready to begin Phase 10 (Insights Summary).

---

## Phase 10 — Business Insights & Analysis

- **Status**: **COMPLETE**
- **Completed Date**: 2026-12-12

### What Was Built
1. **Business Insights Report ([`reports/business_insights.md`](../reports/business_insights.md))**:
   - Authored full 6-section analysis (`Executive Summary`, `Sales Performance`, `Product Performance`, `Regional Performance`, `Customer Analysis`, `Returns & Data Quality`) plus 5 structured recommendations (`What data shows`, `Why it matters`, `Action to consider`, `Additional information needed to validate`).
   - Explicitly distinguished `Observed Fact`, `Calculated Metric`, `Business Interpretation`, and `Recommendation`, with zero fabricated metrics, no profit claims, and no INR currency assumption.
2. **Executive Summary ([`reports/executive_summary.md`](../reports/executive_summary.md))**:
   - Concise evaluator/interview-ready overview covering verified KPIs, Top 5 data-backed insights, 3 practical recommendations, data limitations, and conclusion.
3. **Insights Traceability Matrix ([`reports/insights_traceability.md`](../reports/insights_traceability.md))**:
   - Mapped `INS-01` through `INS-11` with exact values, source CSV filenames in `reports/sql_outputs/`, Oracle SQL query/view names, and supporting evidence.
4. **Insights Summary ([`reports/insights_summary.md`](../reports/insights_summary.md))**:
   - Replaced Phase 1 placeholder with verified headline KPIs, key findings, 5 recommendations, and cross-links to `business_insights.md`, `executive_summary.md`, and `insights_traceability.md`.
5. **Automated Validation ([`tests/test_business_insights.py`](../tests/test_business_insights.py))**:
   - Added tests verifying all 10 `reports/sql_outputs/*.csv` files exist with expected columns, and that every Phase 10 insight report matches real SQL output figures with zero `₹`/`INR` assumptions.

### Gate Check Results (Verified)
- **All 10 SQL output CSVs inspected and traced**: **PASS**
- **All insights traced to exact CSV + SQL query/view**: **PASS**
- **`pytest -m "not integration"`**: **PASS** (`37 passed, 3 deselected`)
- **`ruff check tests/test_business_insights.py`**: **PASS** (`All checks passed!`)

### Known Limitations Recorded
- No `profit` / cost column in `data.csv` (profitability cannot be analyzed).
- `category` (`General Retail`), `sub_category` (`Unspecified`), and `segment` (`Unknown`) are uniform placeholders; `state`/`city`/`postal_code` are `NULL`.
- `2011-12` covers only Dec 1–9 (`9` days), preventing complete YoY comparisons.
- `24.93%` of raw rows (`15.08%` of net sales) lack `CustomerID` (`UNKNOWN`).

### Ready for Phase 11
- Reply **"continue"** when you are ready to begin Phase 11 (Documentation, CI and GitHub).

---

## Phase 11 — Documentation, CI & GitHub Readiness

- **Status**: **COMPLETE WITH MANUAL TASKS PENDING** (All automated engineering, CI, security audit, clean-clone verification, and local Git preparation passed; Power BI `.pbix`, screenshots, Power BI recon capture, `LICENSE` name placeholder, and GitHub remote push remain manual user tasks)
- **Completed Date**: 2026-12-12

### What Was Built & Updated
1. **Finalized Portfolio [`README.md`](../README.md)**:
   - Completed all 23 portfolio sections: Overview, Business Problem, Objectives, Technology Stack (accurate Python 3.11+ / local 3.14.6 / CI 3.12 notes), Mermaid Architecture diagram, actual Repository Structure, Kaggle Dataset Info, Cleaning Methodology, Oracle Warehouse, SQL Analytics & 7 `VW_*` Views, Power BI Build Kit (clearly noting `.pbix` is pending manual assembly), Verified KPIs, Business Insights, DQ & Reconciliation, Windows PowerShell Setup, Environment Config, Verified CLI Commands, Testing/Linting, Pending Screenshot Checklist (`docs/images/`), Limitations, Manual Tasks, Future Improvements, and License/Contributing links.
2. **GitHub Actions CI ([`.github/workflows/ci.yml`](../.github/workflows/ci.yml))**:
   - Configured push & pull request triggers on `main` / `master`, `actions/checkout@v4`, `actions/setup-python@v5` (`python-version: "3.12"`, `cache: "pip"`), `pip install -r requirements.txt`, `ruff check .`, and `pytest -m "not integration"` (no Docker/Oracle/secrets required).
3. **Open-Source & Contribution Files**:
   - [`LICENSE`](../LICENSE): MIT License (2026, `<YOUR NAME>` placeholder — replace before publishing).
   - [`CONTRIBUTING.md`](../CONTRIBUTING.md): Setup, branch naming, Conventional Commits, Ruff/Pytest checks, and PR checklist.
   - [`ruff.toml`](../ruff.toml): Shared lint config (`E4, E7, E9, F`; notebook `E402` ignore) ensuring identical `ruff check .` behavior locally and in CI.
   - [`.gitignore`](../.gitignore): Updated to exclude `.env`, `.env.*` (keeping `!.env.example`), `.venv/`, `.mypy_cache/`, `data/raw/*`, `data/interim/*`, `data/processed/*`, `data/quarantine/*`, and `*.pbix`.

### Security & Large-File Audit
- **`.env` & secrets**: `.env` is ignored (`!! .env`) and untracked; `.env.example` has placeholders only; regex secret scan found zero hardcoded credentials across all tracked files; notebooks contain `"outputs": []` with zero embedded secrets or raw data.
- **Large files**: `data/raw/data.csv` (44.5 MB), `data/processed/sales_clean.csv` (95.0 MB), `data/processed/cleaned_retail.csv` (49.8 MB), and `data/quarantine/rejects.csv` (1.2 MB) are all ignored by `.gitignore`; only the 1,000-row sample (`data/sample/sales_sample_1000.csv`, 83.9 KB), figures, and small SQL CSV snapshots are tracked.

### Local Git Preparation
- Initialized local Git repository on branch `main` (no remote added, no push performed).
- Created logical Conventional Commits (`chore:`, `feat:`, `docs:`, `ci:`); left `v1.0.0` tag uncreated intentionally until manual Power BI `.pbix` build and `LICENSE` `<YOUR NAME>` replacement are completed (this commit state represents the complete pipeline + Power BI build-kit milestone).

### Verification Results
- **Workspace Ruff (`ruff check .`)**: **PASS** (`All checks passed!`)
- **Workspace Unit Tests (`pytest -m "not integration"`)**: **PASS** (`37 passed, 3 deselected`)
- **Clean-Clone Verification** (cloned local repo to temporary scratch directory without `.env`, `.venv`, or raw/processed/quarantine CSVs):
  - Fresh `.venv` + `pip install -r requirements.txt`: **PASS**
  - `ruff check .`: **PASS** (`All checks passed!`)
  - `pytest -m "not integration"`: **PASS** (`35 passed, 2 skipped, 3 deselected`; the 2 skips are `test_sql_analysis.py` CSV-vs-pandas checks skipped because `data/processed/sales_clean.csv` is gitignored in a fresh clone)
  - CLI `--help` checks (`src.pipeline`, `src.profiling`, `src.reconcile`, `src.oracle_loader`, `src.sql_analysis`): **PASS**
  - Docker/Oracle/Power BI/Kaggle download steps in fresh clone: **BLOCKED-MANUAL**

### Remaining Manual Tasks
1. Replace `<YOUR NAME>` in [`LICENSE`](../LICENSE).
2. Create GitHub repository, add `origin`, and push `main` manually.
3. Build `powerbi/SalesPerformance.pbix`, capture screenshots in `docs/images/`, populate `reports/powerbi_values.json`, and re-run `--stage recon`.

### Ready for Phase 12
- Reply **"continue"** to begin Phase 12 (Final QA Against Acceptance Criteria).

---

## Phase 12 — Final Acceptance Testing & Power BI Dashboard Preparation

- **Status**: **COMPLETE WITH MANUAL TASKS PENDING** (`9 PASS / 0 FAIL / 6 BLOCKED-MANUAL` in `docs/acceptance_checklist.md`; automated Python, SQL, Oracle reconciliation, and Power BI Corporate Build Kit verified; manual `.pbix` creation, Power BI screenshots, Power BI recon capture, `LICENSE` name update, and GitHub push remain manual user tasks)
- **Completed Date**: 2026-12-12

### What Was Built & Updated
1. **Professional Corporate Power BI Design ([`powerbi/theme.json`](../powerbi/theme.json), [`powerbi/report_layout_spec.md`](../powerbi/report_layout_spec.md))**:
   - Updated theme to `SalesPerformanceCorporate` with White (`#FFFFFF`) canvas, Navy Blue (`#17365D`), Blue (`#2878B5`), Teal (`#20A39E`), `Segoe UI` typography, and high-contrast accessible status colors (`good`, `neutral`, `bad`).
   - Updated [`powerbi/build_checklist.md`](../powerbi/build_checklist.md) and [`powerbi/screenshot_checklist.md`](../powerbi/screenshot_checklist.md) to align with the Corporate theme and manual capture steps.
   - Added automated assertions in [`tests/test_powerbi_kit.py`](../tests/test_powerbi_kit.py) verifying `#FFFFFF`, `#17365D`, `#2878B5`, and `#20A39E`.
2. **Power BI Automation Investigation ([`powerbi/README_powerbi.md`](../powerbi/README_powerbi.md) Section 8)**:
   - Audited workstation capabilities: Microsoft Store Power BI Desktop (`Microsoft.MicrosoftPowerBIDesktop` `2.160.1233.0`) is installed and supports PBIP/TMDL inside the desktop GUI, while `pbi-tools` / `tabular-editor` are not installed.
   - Confirmed Power BI Desktop has no headless CLI/API to programmatically create, authenticate against Oracle `SALES_DW` (`localhost:1521/FREEPDB1`), or export a verified `.pbix` binary without interactive desktop execution and 64-bit ODAC.
   - Documented the exact manual Oracle Import build path and noted existing importable Python/SQL CSV outputs (`reports/sql_outputs/*.csv`, `data/processed/sales_clean.csv`).
3. **Phase 12 Acceptance Checklist ([`docs/acceptance_checklist.md`](acceptance_checklist.md)) & [`README.md`](../README.md)**:
   - Created [`docs/acceptance_checklist.md`](acceptance_checklist.md) mapping all 15 acceptance criteria from `PROMPT.md` with clickable evidence links (`9 PASS`, `0 FAIL`, `6 BLOCKED-MANUAL`).
   - Updated [`README.md`](../README.md) Section 11 and Section 21 with Corporate theme details and acceptance checklist references.

### Final Verification Summary
- **Ruff (`ruff check .`)**: **PASS** (`All checks passed!`)
- **Unit & Consistency Tests (`pytest -m "not integration"`)**: **PASS** (`37 passed, 3 deselected` — includes Corporate theme, DAX-to-Oracle schema consistency, SQL-vs-pandas Top 10 & monthly trend, reconciliation rules, and insights traceability; 3 integration tests deselected)
- **CSV ↔ Oracle Reconciliation ([`reports/reconciliation_report.md`](../reports/reconciliation_report.md))**: `31 PASS / 0 FAIL / 24 PENDING` (`541,909` raw = `534,129` clean + `7,780` rejects; `534,129` rows and `9,748,131.07` sales match `0.00%` across Clean CSV, Oracle `STG_SALES_RAW`, and Oracle `FACT_SALES`; all 6 regions & 13 months `0.00` diff; Power BI remains `PENDING` until manual capture).

### Remaining Manual Tasks
1. Open Power BI Desktop, connect to `localhost:1521/FREEPDB1` (`SALES_DW`, Import mode) per [`powerbi/build_checklist.md`](../powerbi/build_checklist.md), apply [`powerbi/theme.json`](../powerbi/theme.json), build Pages 1–4, and save `powerbi/SalesPerformance.pbix`.
2. Populate [`reports/powerbi_values.json`](../reports/powerbi_values.json) from Page 4 and re-run `.\.venv\Scripts\python.exe -m src.pipeline --stage recon`.
3. Capture the 9 screenshots into `docs/images/` per [`powerbi/screenshot_checklist.md`](../powerbi/screenshot_checklist.md).
4. Replace `<YOUR NAME>` in [`LICENSE`](../LICENSE), create your GitHub repository, add `origin`, and push `main` manually.

---

## Dual-Dashboard Extension (Stages 1–7) — Interactive Web Dashboard & Power BI Import Kit

- **Status**: **COMPLETE WITH MANUAL POWER BI BUILD PENDING** (Interactive 6-page Streamlit + Plotly Web Dashboard built, reconciled, documented, and passing all automated unit/navigation tests; Power BI Corporate Build Kit expanded with Path A/B Power Query M scripts; manual `.pbix` creation, screenshots, and Power BI recon capture remain pending user steps)
- **Completed Date**: 2026-12-12

### Deliverables Built & Verified
1. **Web Dashboard Application (`dashboard/`)**:
   - [`dashboard/config.py`](../dashboard/config.py), [`dashboard/data_loader.py`](../dashboard/data_loader.py), [`dashboard/calculations.py`](../dashboard/calculations.py), [`dashboard/components.py`](../dashboard/components.py), [`dashboard/app.py`](../dashboard/app.py), [`dashboard/assets/style.css`](../dashboard/assets/style.css), and 6 pages (`overview.py`, `sales_trends.py`, `regional_analysis.py`, `product_analysis.py`, `customer_analysis.py`, `data_quality.py`).
   - Enterprise design (`#F5F7FB` canvas, `#142D4E` sidebar, `#2878B5` / `#20A39E` accents, `#FFFFFF` cards), cached Oracle-first / CSV-fallback ingestion (`534,129` rows), and exact KPI parity with [`docs/kpi_definitions.md`](kpi_definitions.md).
2. **Power BI Import Kit Enhancements ([`powerbi/`](../powerbi/))**:
   - Added [`powerbi/queries_oracle.pq`](../powerbi/queries_oracle.pq) (live `Oracle.Database("localhost:1521/FREEPDB1")` Path A) and [`powerbi/queries_csv_fallback.pq`](../powerbi/queries_csv_fallback.pq) (local CSV Path B fallback matching `VW_SALES_DETAIL`, `DIM_DATE`, and `DQ_REJECTS`).
   - Verified `Microsoft.MicrosoftPowerBIDesktop` (`2.160.1233.0`) installed and `C:\Program Files\Oracle` / `HKLM:\SOFTWARE\Oracle` (64-bit ODAC) absent on workstation.
3. **Documentation, CI & QA**:
   - Created [`dashboard/README.md`](../dashboard/README.md), [`dashboard/requirements.txt`](../dashboard/requirements.txt), [`docs/web_dashboard_guide.md`](web_dashboard_guide.md), and [`docs/dashboard_validation.md`](dashboard_validation.md).
   - Updated [`.github/workflows/ci.yml`](../.github/workflows/ci.yml), [`README.md`](../README.md), and [`docs/acceptance_checklist.md`](acceptance_checklist.md) (`11 PASS / 0 FAIL / 6 BLOCKED-MANUAL`).
   - Added [`tests/test_dashboard.py`](../tests/test_dashboard.py) (`7` tests including full 534,129-row SQL parity and 6-page `AppTest` navigation).

### Remaining Manual Tasks
1. Build `powerbi/SalesPerformance.pbix` in Power BI Desktop (Path A after 64-bit ODAC install, or immediate Path B CSV fallback), capture Page 4 values into [`reports/powerbi_values.json`](../reports/powerbi_values.json), re-run `--stage recon`, and save screenshots to `docs/images/`.
2. Stage, commit, and push updates manually to `origin/main`.

---

## Final Master Review & Audit — Complete End-to-End QA

- **Status**: **READY FOR SUBMISSION (Automated Pipeline & Primary Streamlit Dashboard Verified; Live Oracle Re-check Blocked While Docker Stopped; Power BI Optional)**
- **Completed Date**: 2026-12-12
- **Deliverable**: [`docs/final_project_audit.md`](final_project_audit.md)

### Issues Identified & Fixed
1. **Duplicate Streamlit Sidebar Navigation**: Added [`.streamlit/config.toml`](../.streamlit/config.toml) (`client.showSidebarNavigation = false`) and `[data-testid="stSidebarNav"] { display: none !important; }` in [`dashboard/assets/style.css`](../dashboard/assets/style.css) so only the styled custom navigation renders.
2. **KPI Card Wrapping & Responsive Grid**: Replaced fixed `st.columns(len(items))` in [`dashboard/components.py`](../dashboard/components.py) with a responsive CSS Grid (`.kpi-grid` + `clamp()` tabular `.kpi-value` + `white-space: nowrap`) and centered Plotly legends below charts to eliminate mobile/laptop collisions.
3. **Unfiltered Dataframe Copy Overhead**: Optimized `filter_sales_data()`, `compute_monthly_trend()`, and `compute_customer_analysis()` in [`dashboard/calculations.py`](../dashboard/calculations.py) to avoid redundant wide copies when unfiltered (`calc_s = 0.85s` across 534,129 rows).
4. **Negative-Region Pie Guard & Page 6 Recon Table**: Filtered positive net regions before donut plotting in [`regional_analysis.py`](../dashboard/pages/regional_analysis.py) and added a visible Cross-System Reconciliation table in [`data_quality.py`](../dashboard/pages/data_quality.py).
5. **Makefile Scope Alignment**: Updated [`Makefile`](../Makefile) `lint` target to `ruff check .` and added `dashboard` target + `dashboard/requirements.txt` in `setup`.

### Audit Verification
- **Ruff (`ruff check .`)**: **PASS** (`All checks passed!`)
- **Pytest (`pytest -m "not integration" -v`)**: **PASS** (`45 passed, 3 deselected`)
- **Live Oracle Check**: **BLOCKED** during this session because Docker Desktop daemon / Oracle container is currently stopped (previously loaded and reconciled in Phases 6–8 with `31 PASS / 0 FAIL`).
