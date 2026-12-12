# Final Project Review & Technical Audit Report

**Project:** Sales Performance & Business Intelligence Dashboard (`hcl_project`)  
**Repository Target:** `https://github.com/AmarjeetKushwaha21/Sales-Performance-Dashboard`  
**Audit Date:** 2026-12-12  
**Primary Interactive Deliverable:** Streamlit Web Dashboard (`.\.venv\Scripts\python.exe -m streamlit run dashboard/app.py`)  
**Power BI Status:** Optional / Supplemental (not required for final submission)

---

## 1. Executive Summary

An end-to-end technical, functional, UI/UX, performance, security, and documentation audit was conducted across the complete Sales Performance & Business Intelligence Dashboard repository.

- **Overall Readiness**: **PASS (Ready for College Submission, Viva, Resume Showcase, and GitHub Publishing)** after staging and pushing the verified local updates manually.
- **Core Pipeline & Analytics Integrity**: `541,909` raw transactions -> `534,129` clean rows (`9,748,131.07` net sales) + `7,780` quarantined rows (`-383.14` sales), reconciling with `0.00` variance across Clean CSV, previously executed Oracle `FACT_SALES` SQL outputs, and the Streamlit Web Dashboard.
- **Issues Resolved During Audit**:
  1. Disabled duplicate Streamlit automatic multipage sidebar navigation (`showSidebarNavigation = false` in [`.streamlit/config.toml`](../.streamlit/config.toml) + CSS rule in [`dashboard/assets/style.css`](../dashboard/assets/style.css)).
  2. Upgraded KPI card layout from fixed `st.columns(6)` to a responsive CSS Grid (`.kpi-grid`) with fluid `clamp()` typography and centered Plotly chart legends below plots.
  3. Removed redundant 534k-row copies inside `filter_sales_data()` and trimmed wide DataFrame copies in `compute_monthly_trend()` and `compute_customer_analysis()`.
  4. Guarded negative regional slices before donut plotting in [`regional_analysis.py`](../dashboard/pages/regional_analysis.py) and added a visible Cross-System Reconciliation table on [`data_quality.py`](../dashboard/pages/data_quality.py).
  5. Aligned [`Makefile`](../Makefile) `lint` target (`ruff check .`) and added `dashboard` run target.

---

## 2. Project Architecture

| Layer | Implementation | Status | Evidence |
|---|---|---|---|
| Raw Ingestion & Profiling | Python `pandas` profiler + `Decimal` baseline writer | **PASS** | [`src/profiling.py`](../src/profiling.py), [`reports/baseline.json`](../reports/baseline.json), [`reports/profiling_raw.json`](../reports/profiling_raw.json) |
| Cleaning & Quarantine | 7-step rule engine + exact row/sales bridge assertions | **PASS** | [`src/cleaning.py`](../src/cleaning.py), [`config/config.yaml`](../config/config.yaml), [`reports/cleaning_summary.json`](../reports/cleaning_summary.json) |
| Oracle Data Warehouse | Docker Oracle Free (`FREEPDB1`), staging, star schema, idempotent `MERGE`, audit log | **PASS** *(DDL & prior load artifacts)* / **BLOCKED** *(live daemon stopped during audit)* | [`docker-compose.yml`](../docker-compose.yml), [`sql/01_ddl_staging.sql`](../sql/01_ddl_staging.sql) – [`sql/04_load_fact.sql`](../sql/04_load_fact.sql), [`src/oracle_loader.py`](../src/oracle_loader.py) |
| SQL Analytics & Views | 13 SQL queries, 7 `VW_*` presentation views, 10 exported CSV snapshots | **PASS** *(scripts & exported CSVs)* / **BLOCKED** *(live re-query while Docker stopped)* | [`sql/05_analysis_queries.sql`](../sql/05_analysis_queries.sql), [`sql/06_views.sql`](../sql/06_views.sql), [`reports/sql_outputs/`](../reports/sql_outputs/) |
| Cross-System Reconciliation | Decimal bridge & CSV ↔ Oracle verification | **PASS** | [`src/reconcile.py`](../src/reconcile.py), [`sql/07_reconciliation.sql`](../sql/07_reconciliation.sql), [`reports/reconciliation_report.md`](../reports/reconciliation_report.md) |
| Primary Interactive Dashboard | 6-page Streamlit + Plotly enterprise web app | **PASS** | [`dashboard/app.py`](../dashboard/app.py), [`dashboard/pages/`](../dashboard/pages/), [`tests/test_dashboard.py`](../tests/test_dashboard.py) |
| Optional Power BI Kit | Corporate theme, DAX, model spec, Power Query M scripts | **NOT APPLICABLE** *(optional; `.pbix` not required)* | [`powerbi/README_powerbi.md`](../powerbi/README_powerbi.md), [`powerbi/queries_oracle.pq`](../powerbi/queries_oracle.pq), [`powerbi/queries_csv_fallback.pq`](../powerbi/queries_csv_fallback.pq) |

*Note on Legacy File*: [`src/data_cleaning.py`](../src/data_cleaning.py) is an early exploratory script superseded by [`src/cleaning.py`](../src/cleaning.py); left untouched cleanly per project non-deletion rules (**WARNING — non-blocking**).

---

## 3. Technology Stack

| Component | Version / Detail | Status | Evidence |
|---|---|---|---|
| Python | `3.14.6` local `.venv` (CI tests `3.12`) | **PASS** | [`requirements.txt`](../requirements.txt), [`.github/workflows/ci.yml`](../.github/workflows/ci.yml) |
| Data & Analytics | `pandas`, `numpy`, `pyyaml`, `python-dotenv`, `matplotlib` | **PASS** | [`requirements.txt`](../requirements.txt) |
| Database & Driver | Oracle Free 23/26ai Docker image + `oracledb` thin mode | **PASS** | [`docker-compose.yml`](../docker-compose.yml), [`src/oracle_loader.py`](../src/oracle_loader.py) |
| Web Dashboard UI | `streamlit==1.68.0`, `plotly==7.2.0`, custom HTML/CSS | **PASS** | [`dashboard/requirements.txt`](../dashboard/requirements.txt), [`dashboard/assets/style.css`](../dashboard/assets/style.css) |
| Quality & CI | `pytest==9.2.0`, `ruff`, GitHub Actions | **PASS** | [`pytest.ini`](../pytest.ini), [`ruff.toml`](../ruff.toml), [`.github/workflows/ci.yml`](../.github/workflows/ci.yml) |

---

## 4. Data Engineering Validation

All baseline values were verified against [`reports/baseline.json`](../reports/baseline.json), [`reports/cleaning_summary.json`](../reports/cleaning_summary.json), [`reports/data_quality_report.md`](../reports/data_quality_report.md), [`reports/sql_outputs/kpi_summary.csv`](../reports/sql_outputs/kpi_summary.csv), and live calculations on `data/processed/sales_clean.csv`:

| Metric | Expected Baseline | Observed Value | Status |
|---|---:|---:|---|
| Raw rows | `541,909` | `541,909` | **PASS** |
| Clean rows | `534,129` | `534,129` | **PASS** |
| Rejected rows | `7,780` | `7,780` (`5,268` `DUP_EXACT` + `2,512` `BAD_AMOUNT`) | **PASS** |
| Raw sales | `9,747,747.93` | `9,747,747.93` | **PASS** |
| Clean sales | `9,748,131.07` | `9,748,131.07` | **PASS** |
| Rejected sales | `-383.14` | `-383.14` (`+21,740.98` dup + `-22,124.12` bad) | **PASS** |
| Total orders | `23,796` | `23,796` | **PASS** |
| Units sold | `5,296,860` | `5,296,860` | **PASS** |
| Unique identified customers | `4,371` | `4,371` | **PASS** |
| Return lines | `9,251` | `9,251` (`1.732%`) | **PASS** |
| Bridge identity (rows & sales) | Exact parity | `True` (`adjustments = 0.00`) | **PASS** |
| Region mapping & IQR outliers | Flag-only outliers; 6 regions | `45,114` flagged; `442` `Unspecified` -> `Unknown` | **PASS** |

---

## 5. Oracle SQL Validation

- **DDL, Constraints & Star Schema Structure**: **PASS** — Inspected [`sql/01_ddl_staging.sql`](../sql/01_ddl_staging.sql) and [`sql/02_ddl_star_schema.sql`](../sql/02_ddl_star_schema.sql). Verified `PK_DIM_DATE`, `PK_DIM_PRODUCT`, `PK_DIM_CUSTOMER`, `PK_DIM_REGION`, `PK_FACT_SALES`, `UQ_FACT_ORDER_LINE`, 4 foreign keys (`FK_FACT_DATE`, `FK_FACT_PRODUCT`, `FK_FACT_CUSTOMER`, `FK_FACT_REGION`), domain `CHECK` constraints, and FK indexes.
- **SQL Loading, Analytical Queries & Views**: **PASS** — Inspected [`sql/03_load_dimensions.sql`](../sql/03_load_dimensions.sql), [`sql/04_load_fact.sql`](../sql/04_load_fact.sql), [`sql/06_views.sql`](../sql/06_views.sql) (all 7 `VW_*` views), and [`sql/07_reconciliation.sql`](../sql/07_reconciliation.sql). Re-verified via [`tests/test_sql_analysis.py`](../tests/test_sql_analysis.py) that exported SQL CSVs match `pandas` on `sales_clean.csv`.
- **Live Oracle Database Query Check (Audit Session)**: **BLOCKED** — Running `docker compose ps` and `get_oracle_connection()` during this audit confirmed Docker Desktop daemon is currently stopped (`open //./pipe/dockerDesktopLinuxEngine: The system cannot find the file specified`; `[WinError 10061]`). Prior Phase 6–8 execution evidence remains recorded in [`reports/reconciliation_report.md`](../reports/reconciliation_report.md) (`31 PASS / 0 FAIL`, `0` orphan FKs).

---

## 6. Dashboard Functional Validation

| Check | Coverage / Mechanism | Status | Evidence |
|---|---|---|---|
| Six analytical pages | Executive Overview, Sales Trends, Regional Analysis, Product Analysis, Customer Analysis, Data Quality | **PASS** | [`dashboard/pages/`](../dashboard/pages/), `test_dashboard_navigation_and_pages_via_apptest` |
| Filters & Clear button | Date range, Region multiselect, Exclude Return lines, `Clear Filters` reset callback | **PASS** | [`dashboard/app.py`](../dashboard/app.py), [`dashboard/calculations.py`](../dashboard/calculations.py) |
| Missing values & Empty state | `customer_id=""` -> `"UNKNOWN"`, `product_name` imputation, empty filter safe fallback | **PASS** | `test_normalize_schema_supports_oracle_and_missing_values`, `test_kpi_filtering_and_empty_dataset_handling` |
| Oracle / CSV fallback & error safety | Oracle first when reachable; automatic CSV fallback with sanitized reason (no secret leakage) | **PASS** | [`dashboard/data_loader.py`](../dashboard/data_loader.py), `test_data_loader_oracle_fallback_and_missing_source_error` |
| Interactive browser clickthrough | Manual Chrome session not launched during headless audit | **WARNING** | Verified programmatically via Streamlit `AppTest`; run `streamlit run dashboard/app.py` for visual demo |

---

## 7. UI/UX Review

- **Enterprise Theme Adherence**: **PASS** — Canvas `#F5F7FB`, Sidebar `#142D4E`, Primary `#2878B5`, Secondary `#20A39E`, Cards `#FFFFFF`, Borders `#E5EAF1`, typography `Inter, Segoe UI` ([`dashboard/assets/style.css`](../dashboard/assets/style.css)).
- **Duplicate Navigation Fix**: **PASS** — Added [`.streamlit/config.toml`](../.streamlit/config.toml) (`showSidebarNavigation = false`) + CSS suppression `[data-testid="stSidebarNav"] { display: none !important; }` (`test_streamlit_no_duplicate_nav_configuration`).
- **Responsive KPI Cards & Legends**: **PASS** — `.kpi-grid` adapts across desktop/laptop/tablet/mobile without wrapping tabular values (`white-space: nowrap`, `clamp()`), and Plotly legends sit centered beneath plots.

---

## 8. Business KPI Validation

All 14 audited business dimensions match verified source outputs and [`docs/kpi_definitions.md`](kpi_definitions.md):
- **Core KPIs**: Total Sales (`9,748,131.07`), Total Orders (`23,796`), Units Sold (`5,296,860`), AOV (`409.65`), Unique Customers (`4,371` excluding `UNKNOWN`), Return Rate (`1.732%`, `-893,979.73` offset = `8.40%` of gross `10,642,110.80`) -> **PASS**.
- **Trends, Geography, Products, Customers & Rejects**: Monthly MoM%, Peak (`2011-11`: `1,456,145.80`) vs Lowest Full (`2011-04`: `492,367.84`), UK (`84.21%`) / Europe (`13.57%`) / Country rollups, Top 10 SKUs by sales (`DOT`, `22423`, ...) & units (`22197`, `84077`, ...), `NTILE(4)` quartiles (`Q1` = `78.62%` of identified spend), cohorts (`2010-12`..`2011-12`), and quarantined `7,780` rejects -> **PASS**.
- **Analytical Guardrails**: No fabricated profit/margin (`profit = NULL`), neutral number formatting (no assumed `INR`/`USD`), explicit single-placeholder category disclosure (`General Retail` / `Unspecified`), partial `2011-12` (`Dec 1–9`) disclosure, and `UNKNOWN` separation (`15.08%` of net sales) -> **PASS**.

---

## 9. Performance Review

Measured on `534,129` clean rows (`data/processed/sales_clean.csv`):
- **CSV Load & Schema Normalization (`@st.cache_data`)**: **`1.64s`** on initial cold load; cached across widget/filter reruns -> **PASS**.
- **All Core Aggregations Combined** (`compute_kpis`, `compute_monthly_trend`, `compute_regional_performance`, `compute_product_rankings`, `compute_customer_analysis`): **`0.85s`** -> **PASS**.
- **Memory & Copy Optimization**: Unfiltered selections execute **zero-copy** (`filter_sales_data(df) is df` verified `True`), and trend/customer aggregations project only required columns instead of cloning all 19 columns -> **PASS**.

---

## 10. Security Review

- **`.env` & Secrets**: `.env` is ignored by [`.gitignore`](../.gitignore) and untracked in Git (`git ls-files .env` empty). Regex scan across `src/`, `dashboard/`, `powerbi/`, `sql/`, `.github/`, and `config/` found zero hardcoded credentials -> **PASS**.
- **Power Query & UI Error Sanitization**: [`powerbi/queries_oracle.pq`](../powerbi/queries_oracle.pq) contains no embedded passwords; [`dashboard/data_loader.py`](../dashboard/data_loader.py) masks connection exceptions (`type(exc).__name__`) without exposing passwords or DSN strings -> **PASS**.
- **Large Files & Destructive SQL**: `data/raw/*`, `data/processed/*`, `data/quarantine/*`, and `*.pbix` are gitignored and untracked; [`sql/99_drop_all.sql`](../sql/99_drop_all.sql) was not executed -> **PASS**.

---

## 11. Automated Test Results

Executed after the final documentation/code edit:
- **GitHub Actions YAML Validation** (`.github/workflows/ci.yml`): **PASS** (`CI YAML OK`).
- **Ruff Linter** (`.\.venv\Scripts\python.exe -m ruff check .`): **PASS** (`All checks passed!`).
- **Pytest Unit & Dashboard Suite** (`.\.venv\Scripts\python.exe -m pytest -m "not integration" -v`): **PASS** (**45 passed, 3 deselected**; 0 failed).
  - Deselected: 3 live Oracle integration tests (`-m "not integration"`), consistent with offline CI execution.

---

## 12. Documentation Review

Reviewed and aligned: [`README.md`](../README.md), [`dashboard/README.md`](../dashboard/README.md), [`docs/problem_statement.md`](problem_statement.md), [`docs/data_dictionary.md`](data_dictionary.md), [`docs/assumptions.md`](assumptions.md), [`docs/phase_log.md`](phase_log.md), [`docs/acceptance_checklist.md`](acceptance_checklist.md), [`reports/business_insights.md`](../reports/business_insights.md), [`docs/dashboard_validation.md`](dashboard_validation.md), [`docs/web_dashboard_guide.md`](web_dashboard_guide.md), and [`powerbi/README_powerbi.md`](../powerbi/README_powerbi.md). All run instructions consistently reference `.\.venv\Scripts\python.exe -m streamlit run dashboard/app.py` and accurately scope Power BI `.pbix` as optional -> **PASS**.

---

## 13. GitHub Readiness

- **Branch & Remote**: On `main`, linked to `origin` (`https://github.com/AmarjeetKushwaha21/Sales-Performance-Dashboard.git`).
- **Ignore Hygiene**: `.env`, `.venv/`, `data/raw/*`, `data/processed/*`, `data/quarantine/*`, and `*.pbix` are excluded cleanly -> **PASS**.
- **Commit Status**: Final Phase 12, Dashboard, and Audit updates are staged/uncommitted in the working tree awaiting user's manual commit and push (**BLOCKED** on user's manual Git action per policy).

---

## 14. Remaining Issues & Optional Items

1. **Git Commit & Push (Essential before GitHub review)**: Stage, commit, and push local changes to `origin/main`.
2. **Optional Live Browser Smoke Run**: Run `.\.venv\Scripts\python.exe -m streamlit run dashboard/app.py` locally to verify visual layout on your monitor and take demo screenshots if desired for your report/PPT.
3. **Optional Oracle Live Check**: Start Docker Desktop before live Oracle demonstration if you want the dashboard to display `Source: Oracle Database (SALES_DW)` instead of automatic `CSV Fallback (Verified Local Data)`.
4. **Optional Power BI `.pbix`**: Not required for submission; build assets remain preserved in [`powerbi/`](../powerbi/).

---

## 15. Final Acceptance Status

**OVERALL PROJECT STATUS: PASS — READY FOR COLLEGE SUBMISSION, VIVA, RESUME, AND GITHUB PUBLISHING**

All automated data engineering, cleaning, reconciliation, analytics, UI/UX, performance, security, and documentation gates pass cleanly (`45/45` non-integration tests passing, `0` Ruff lint errors, `0.00` variance across `534,129` clean rows). Once you commit and push your working tree to GitHub, the repository is ready for public showcase and faculty evaluation.
