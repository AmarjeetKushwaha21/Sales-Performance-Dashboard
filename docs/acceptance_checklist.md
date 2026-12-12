# Phase 12 — Final QA Acceptance Checklist

**Project:** Sales Performance Dashboard (`hcl_project`)  
**Audit Date:** 2026-12-12  
**Overall Gate Status:** **12 PASS / 0 FAIL / 1 BLOCKED-MANUAL (Git Push) / 4 NOT APPLICABLE (Optional Power BI)** *(Streamlit Web Dashboard is the primary interactive deliverable and all automated Python, SQL, dashboard, and reconciliation checks pass; Power BI `.pbix` is not required for submission; live Oracle connection during final audit session is documented separately in [`docs/final_project_audit.md`](final_project_audit.md) while Docker is stopped)*

---

## 1. Acceptance Criteria Matrix

| # | Criterion (`PROMPT.md`) | Required Evidence | Actual Project Evidence | Status | Notes / Manual Action Needed |
|---|---|---|---|---|---|
| 1 | Top 10 products correct | SQL output vs pandas test | [`reports/sql_outputs/top_10_products_by_sales.csv`](../reports/sql_outputs/top_10_products_by_sales.csv), [`reports/sql_outputs/top_10_products_by_units.csv`](../reports/sql_outputs/top_10_products_by_units.csv), [`tests/test_sql_analysis.py`](../tests/test_sql_analysis.py) | **PASS** | Oracle `VW_TOP_PRODUCTS` / Q4–Q5 match pandas calculations on `data/processed/sales_clean.csv` in automated tests. |
| 2 | Monthly trend correct | SQL output vs pandas test | [`reports/sql_outputs/monthly_trend.csv`](../reports/sql_outputs/monthly_trend.csv), [`tests/test_sql_analysis.py`](../tests/test_sql_analysis.py) | **PASS** | All 13 months (`2010-12` to `2011-12`), MoM growth %, and running totals match pandas calculations. |
| 3 | Total sales within 0.1% of source | `reconciliation_report.md` | [`reports/reconciliation_report.md`](../reports/reconciliation_report.md), [`reports/cleaning_summary.json`](../reports/cleaning_summary.json), [`reports/baseline.json`](../reports/baseline.json) | **PASS** | Raw (`9,747,747.93`) = Clean (`9,748,131.07`) + Rejects (`-383.14`), `0.00%` diff; Clean CSV = Oracle `STG_SALES_RAW` = Oracle `FACT_SALES` (`9,748,131.07`, `0.00%` diff). |
| 4 | >= 5 KPIs | `kpi_definitions.md` + Dashboard Page 1 | [`docs/kpi_definitions.md`](kpi_definitions.md), [`reports/sql_outputs/kpi_summary.csv`](../reports/sql_outputs/kpi_summary.csv), [`dashboard/pages/overview.py`](../dashboard/pages/overview.py), [`powerbi/measures.dax`](../powerbi/measures.dax) | **PASS** | **6 live KPI cards** (`Total Sales`, `Total Orders`, `Units Sold`, `Avg Order Value`, `Unique Customers`, `Return Rate`) implemented and reconciled in Streamlit Page 1; Power BI DAX kit is supplemental. |
| 5 | >= 3 slicers | Dashboard sidebar + `report_layout_spec.md` | [`dashboard/app.py`](../dashboard/app.py) (`Date Range`, `Region`, `Exclude Returns`, `Clear Filters`) + [`dashboard/pages/regional_analysis.py`](../dashboard/pages/regional_analysis.py) | **PASS** | All interactive filters tested cleanly across 6 pages via Streamlit `AppTest`. |
| 6 | Drill-down works | Dashboard interactive drill-down | [`dashboard/pages/regional_analysis.py`](../dashboard/pages/regional_analysis.py) (`Region -> Country`), [`dashboard/pages/product_analysis.py`](../dashboard/pages/product_analysis.py) (search/scatter) | **PASS** | Interactive region-to-country drill-down verified in Streamlit dashboard; Power BI screenshot optional. |
| 7 | Row counts reconcile (CSV/Oracle/Dashboard) | `reconciliation_report.md` + `dashboard_validation.md` | [`reports/reconciliation_report.md`](../reports/reconciliation_report.md), [`docs/dashboard_validation.md`](dashboard_validation.md) | **PASS** | Raw (`541,909`) = Clean (`534,129`) + Rejects (`7,780`); Clean CSV = Oracle `STG_SALES_RAW` = Oracle `FACT_SALES` = Streamlit Dashboard (`534,129` rows, `9,748,131.07` sales, `0.00%` diff). Optional Power BI capture remains `PENDING`. |
| 8 | Problem statement and KPI defs | `docs/` | [`docs/problem_statement.md`](problem_statement.md), [`docs/kpi_definitions.md`](kpi_definitions.md), [`docs/architecture.md`](architecture.md), [`docs/assumptions.md`](assumptions.md), [`docs/data_dictionary.md`](data_dictionary.md) | **PASS** | Business questions, scope, assumptions, limitations, and exact KPI formulas documented cleanly. |
| 9 | ER/star schema diagram | `docs/erd.*` | [`docs/erd.md`](erd.md), [`sql/02_ddl_star_schema.sql`](../sql/02_ddl_star_schema.sql) | **PASS** | Complete Mermaid ERD + table/cardinality/key specification present in [`docs/erd.md`](erd.md) (static `docs/erd.png` export optional). |
| 10 | Python cleaning script/notebook | `src/`, `notebooks/` | [`src/cleaning.py`](../src/cleaning.py), [`src/pipeline.py`](../src/pipeline.py), [`src/profiling.py`](../src/profiling.py), [`notebooks/01_profiling.ipynb`](../notebooks/01_profiling.ipynb), [`notebooks/02_cleaning.ipynb`](../notebooks/02_cleaning.ipynb) | **PASS** | Config-driven cleaning pipeline + quarantine + bridge checks + profiling/cleaning notebooks verified. |
| 11 | Oracle SQL (DDL, load, queries, views) | `sql/` | [`sql/00_user_and_grants.sql`](../sql/00_user_and_grants.sql) – [`sql/07_reconciliation.sql`](../sql/07_reconciliation.sql), [`src/oracle_loader.py`](../src/oracle_loader.py), [`src/sql_analysis.py`](../src/sql_analysis.py) | **PASS** | Staging & star-schema tables, idempotent `MERGE` loader (`0` orphan FKs), 13 analytical queries, 7 `VW_*` views, and `RECON_RESULT` verified on Oracle `FREEPDB1`. |
| 12 | Power BI `.pbix` | optional / not required | [`powerbi/theme.json`](../powerbi/theme.json), [`powerbi/measures.dax`](../powerbi/measures.dax), [`powerbi/queries_oracle.pq`](../powerbi/queries_oracle.pq), [`powerbi/queries_csv_fallback.pq`](../powerbi/queries_csv_fallback.pq) | **NOT APPLICABLE** | Power BI `.pbix` is not required for final submission (Streamlit Web Dashboard is primary deliverable); Corporate Build Kit preserved as optional artifact. |
| 13 | Data-quality report | `reports/` | [`reports/data_quality_report.md`](../reports/data_quality_report.md), [`reports/cleaning_summary.json`](../reports/cleaning_summary.json), [`reports/figures/`](../reports/figures/) | **PASS** | Before/after DQ metrics, scorecard, reject breakdown, masked samples, and 4 PNG figures generated from real data. |
| 14 | Insights summary | `reports/` | [`reports/business_insights.md`](../reports/business_insights.md), [`reports/executive_summary.md`](../reports/executive_summary.md), [`reports/insights_traceability.md`](../reports/insights_traceability.md), [`reports/insights_summary.md`](../reports/insights_summary.md) | **PASS** | 100% data-backed insights and 3 recommendations traceable to `reports/sql_outputs/*.csv`. |
| 15 | README + GitHub repo | root | [`README.md`](../README.md), [`LICENSE`](../LICENSE), [`CONTRIBUTING.md`](../CONTRIBUTING.md), [`.github/workflows/ci.yml`](../.github/workflows/ci.yml), local Git branch `main` -> `origin/main` | **BLOCKED-MANUAL** | `LICENSE` finalized (`100c054`), `origin` connected, CI updated for dashboard + core deps, and `README.md` finalized; user must manually stage, commit, and `git push origin main` the final updates. |
| 16 | Interactive Web Dashboard (Streamlit + Plotly, 6 pages, custom CSS) | Web Dashboard spec | [`dashboard/app.py`](../dashboard/app.py), [`dashboard/pages/`](../dashboard/pages/), [`dashboard/assets/style.css`](../dashboard/assets/style.css), [`dashboard/README.md`](../dashboard/README.md), [`docs/web_dashboard_guide.md`](web_dashboard_guide.md) | **PASS** | All 6 pages, global sidebar filters + Clear button, enterprise UI styling (`#F5F7FB`, `#142D4E`, `#2878B5`, `#20A39E`), Oracle-first + CSV fallback loading, and `AppTest` navigation pass. |
| 17 | Web Dashboard Metric Reconciliation (`534,129` rows / `9,748,131.07`) | Dashboard validation | [`docs/dashboard_validation.md`](dashboard_validation.md), [`tests/test_dashboard.py`](../tests/test_dashboard.py) | **PASS** | Automated tests confirm exact parity across KPIs, 13 months, 6 regions, and Top 10 SKUs vs Oracle SQL outputs. |

---

## 2. Automated Verification Summary (Phase 12)

- **Reconciliation Status (Oracle ↔ CSV ↔ Web Dashboard)**: `31 PASS / 0 FAIL / 24 PENDING (Power BI)` via [`reports/reconciliation_report.md`](../reports/reconciliation_report.md) + Web Dashboard full-dataset parity **PASS** in [`docs/dashboard_validation.md`](dashboard_validation.md)
- **Unit, Dashboard & Kit Consistency Suite**: `.\.venv\Scripts\python.exe -m pytest -m "not integration"` -> **45 passed, 3 deselected** (`3` live Oracle integration tests excluded via `-m "not integration"`)
- **Lint Check**: `.\.venv\Scripts\python.exe -m ruff check .` -> **All checks passed!**
- **Complete Audit Report**: [`docs/final_project_audit.md`](final_project_audit.md)

---

## 3. Exact Remaining Manual Actions for User

1. **Power BI Desktop Build (`powerbi/SalesPerformance.pbix`)**:
   - Ensure Docker Oracle is running (`docker compose up -d` and `docker compose ps` shows `healthy`).
   - Install 64-bit Oracle ODAC/Client if Power BI prompts when connecting to `localhost:1521/FREEPDB1` (`SALES_DW`, mode `Import`).
   - Follow [`powerbi/build_checklist.md`](../powerbi/build_checklist.md) and [`powerbi/README_powerbi.md`](../powerbi/README_powerbi.md) to load the 7 `VW_*` views + `DIM_DATE`, `DQ_REJECTS`, `RECON_RESULT`, configure relationships, import [`powerbi/theme.json`](../powerbi/theme.json) (`SalesPerformanceCorporate`), add [`powerbi/measures.dax`](../powerbi/measures.dax), and assemble the 4 pages.
   - Save as `powerbi/SalesPerformance.pbix` (ignored by `.gitignore` as a binary artifact).
2. **Power BI Reconciliation & Screenshots**:
   - Record overall, regional, and monthly values from Page 4 into [`reports/powerbi_values.json`](../reports/powerbi_values.json) and change `"status"` from `"PENDING"` to `"CAPTURED"`.
   - Re-run `.\.venv\Scripts\python.exe -m src.pipeline --stage recon` and confirm [`reports/reconciliation_report.md`](../reports/reconciliation_report.md) shows `55 PASS / 0 FAIL / 0 PENDING`.
   - Capture the 9 screenshots listed in [`powerbi/screenshot_checklist.md`](../powerbi/screenshot_checklist.md) into `docs/images/`.
3. **GitHub Push**:
   - Commit the Web Dashboard & Phase 12 files locally and push `main` to `origin/main` manually.
