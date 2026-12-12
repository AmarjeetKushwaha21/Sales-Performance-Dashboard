# Sales Performance Dashboard — Retail & E-Commerce Analytics

[![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-blue.svg)](https://www.python.org/)
[![Oracle Database](https://img.shields.io/badge/Oracle-26ai%20Free-red.svg)](https://www.oracle.com/database/free/)
[![Power BI](https://img.shields.io/badge/Power%20BI-Desktop%20Kit-yellow.svg)](powerbi/README_powerbi.md)
[![CI](https://img.shields.io/badge/CI-GitHub%20Actions-2088FF.svg)](.github/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)

> **Project Status:** **Data Pipeline, Oracle Warehouse, Web Dashboard (Streamlit + Plotly) & Power BI Build Kit Complete** (`534,129` clean rows reconciled at `0.00` variance across CSV, Oracle `FACT_SALES`, and the Streamlit dashboard); manual Power BI Desktop `.pbix` assembly, dashboard screenshots, and Power BI reconciliation capture remain **pending manual user steps**.

---

## 1. Project Overview

An end-to-end retail and e-commerce analytics engineering project that transforms `541,909` raw Kaggle Online Retail order lines into trusted, reconciled executive insights:

1. **Profiles & baselines** raw source extracts in Python (`pandas`), recording raw truth before any transformation.
2. **Cleans & quarantines** defective or duplicate rows without silent data drops, enforcing an exact `Decimal` bridge identity (`raw = clean + rejected + adjustments`).
3. **Models & loads** clean order lines into an **Oracle Database** star schema (`DIM_DATE`, `DIM_PRODUCT`, `DIM_CUSTOMER`, `DIM_REGION`, `FACT_SALES`) via thin-mode `python-oracledb`.
4. **Analyzes & exposes** KPIs and window-function metrics through Oracle SQL scripts and 7 presentation views (`VW_*`).
5. **Reconciles** row counts, sales totals, region buckets, and monthly buckets across CSV and Oracle (`<= 0.1%` tolerance; achieved `0.00%` difference).
6. **Provides a complete Power BI Build Kit** (data model, DAX measures, 4-page layout spec, accessible theme, and checklists) plus traceable business insights and GitHub Actions CI.

---

## 2. Business Problem

Retail leadership and regional managers often rely on raw transactional CSV exports containing exact duplicate scans, missing product descriptions, missing customer identifiers, zero/negative unit prices, and cancellation lines. Without automated quarantine, conformed warehouse modeling, and cross-system reconciliation:
- Revenue totals differ between source extracts, database queries, and BI dashboards.
- Return/cancellation adjustments distort product and customer rankings.
- Regional and monthly trends cannot be trusted for inventory, retention, or market-expansion decisions.

Full write-up: [`docs/problem_statement.md`](docs/problem_statement.md).

---

## 3. Project Objectives

- Achieve **zero silent row drops** by quarantining every invalid/duplicate record with an explicit `reject_reason` code.
- Maintain **exact CSV-to-Oracle reconciliation** (`0` row variance; `<= 0.1%` sales variance overall, by region, and by month).
- Demonstrate star-schema modeling, Oracle analytical SQL (`JOIN`, `GROUP BY/ROLLUP`, `RANK`, `DENSE_RANK`, `LAG`, running totals, moving averages, `NTILE(4)`, cohorts, `RATIO_TO_REPORT`), and Power BI DAX design (`>= 5` KPIs, `>= 3` synced slicers, drill-down, drill-through).
- Guarantee **100% metric traceability** from SQL output CSVs to business recommendations and executive summaries.

---

## 4. Technology Stack

| Layer | Technology | Purpose |
|---|---|---|
| **Language & Runtime** | Python `3.11+` (verified locally on `3.14.6`; CI tested on `3.12`) | Config-driven ETL, profiling, reconciliation, reporting, testing |
| **Data Processing** | `pandas`, `numpy`, `pyyaml`, `python-dotenv` | Profiling, rule-based cleaning, `Decimal` bridge math, YAML config |
| **Data Warehouse** | Oracle Database Free (`gvenzl/oracle-free:23-slim` / 26ai Free in Docker) | Staging (`STG_SALES_RAW`), star schema (`DIM_*`, `FACT_SALES`), views (`VW_*`), audit tables |
| **DB Driver** | `python-oracledb` (thin mode), `SQLAlchemy` | Bulk `executemany(..., batcherrors=True)` and SQL execution without Instant Client |
| **Web Dashboard** | `Streamlit` + `Plotly` + `PyArrow` | Six-page interactive analytics web app (`dashboard/app.py`) with Oracle-first -> Remote/Local Parquet -> CSV loading |
| **BI & Visualization** | Power BI Desktop (Windows) + DAX + `matplotlib` | Static DQ figures (`reports/figures/`) and 4-page Corporate BI build kit (`powerbi/`) |
| **Quality & CI** | `pytest`, `ruff`, GitHub Actions | Unit tests (`-m "not integration"`), live Oracle integration tests, automated linting |

---

## 5. Architecture

```mermaid
flowchart TD
    RAW["Kaggle CSV (data/raw/data.csv)"] --> PROF["Python Data Profiling (src/profiling.py)"]
    PROF --> BASE["Baseline Truth (reports/baseline.json)"]
    PROF --> CLEAN["Python Data Cleaning (src/cleaning.py)"]
    CLEAN --> QUAR["Quarantine CSV & DQ Reports\n(data/quarantine/rejects.csv, reports/data_quality_report.md)"]
    CLEAN --> CLEANCSV["Clean CSV (data/processed/sales_clean.csv)"]
    CLEANCSV --> STG["Oracle Staging Tables\n(STG_SALES_RAW, DQ_REJECTS, ETL_RUN_LOG)"]
    QUAR --> STG
    STG --> STAR["Oracle Star Schema\n(DIM_DATE, DIM_PRODUCT, DIM_CUSTOMER, DIM_REGION, FACT_SALES)"]
    STAR --> VIEWS["SQL Analytical Views (VW_* in sql/06_views.sql)"]
    VIEWS --> CSVOUT["CSV Analytical Outputs\n(reports/sql_outputs/*.csv)"]
    VIEWS --> PBI["Power BI Dashboard\n(powerbi/ Build Kit -> Manual .pbix)"]
    CSVOUT --> INSIGHTS["Business Insights & Traceability\n(reports/business_insights.md)"]
    BASE -.-> RECON["Cross-System Reconciliation\n(src/reconcile.py + sql/07_reconciliation.sql -> RECON_RESULT)"]
    CLEANCSV -.-> RECON
    STAR -.-> RECON
    PBI -. "reports/powerbi_values.json (PENDING)" .-> RECON
```

More detail: [`docs/architecture.md`](docs/architecture.md) and [`docs/erd.md`](docs/erd.md).

---

## 6. Repository Structure

```text
hcl_project/
├── .github/workflows/ci.yml       # GitHub Actions: ruff + pytest (no DB required)
├── .streamlit/config.toml         # Streamlit theme + disables duplicate multipage sidebar nav
├── .env.example                   # Template environment variables (no secrets)
├── .gitignore                     # Excludes .env, .venv, raw/processed/quarantine CSVs, *.pbix
├── CONTRIBUTING.md                # Contribution, branch, commit, and PR standards
├── LICENSE                        # MIT License
├── Makefile                       # make setup | profile | clean | ddl | load | recon | dashboard | test | lint | all
├── README.md                      # Project documentation
├── docker-compose.yml             # Oracle Free container (port 1521, healthcheck, persistent volume)
├── pytest.ini                     # Registers @pytest.mark.integration marker
├── requirements.txt               # Python package requirements
├── ruff.toml                      # Shared Ruff lint configuration
├── config/
│   ├── config.yaml                # Paths, date rules, thresholds, region mapping, Oracle batch size
│   └── column_mapping.yaml        # Raw CSV header -> canonical schema mapping
├── dashboard/                     # Interactive Streamlit + Plotly web analytics dashboard
│   ├── README.md                  # Web dashboard setup & architecture overview
│   ├── requirements.txt           # Streamlit, Plotly, and dashboard dependencies
│   ├── app.py                     # Main Streamlit entrypoint, global filters, and 6-page router
│   ├── config.py                  # Enterprise palette (#F5F7FB, #142D4E, #2878B5, #20A39E), schemas
│   ├── data_loader.py             # Cached Oracle -> Remote/Local Parquet -> CSV loader with validation
│   ├── calculations.py            # Deterministic KPI & trend logic matching docs/kpi_definitions.md
│   ├── components.py              # Enterprise KPI cards, formatters & Plotly chart builders
│   ├── assets/style.css           # Custom enterprise light theme styling
│   └── pages/                     # 6 interactive analytical pages
├── data/
│   ├── raw/                       # Untouched Kaggle CSV (gitignored)
│   ├── interim/                   # Intermediate artifacts (gitignored)
│   ├── processed/                 # sales_clean.parquet tracked (6.97 MB); sales_clean.csv gitignored
│   ├── quarantine/                # rejects.csv (gitignored)
│   └── sample/sales_sample_1000.csv  # Tracked 1,000-row sample from raw dataset
├── docs/
│   ├── architecture.md            # Pipeline architecture and layers
│   ├── assumptions.md             # Documented assumptions across phases
│   ├── data_dictionary.md         # Source & canonical schema dictionary
│   ├── erd.md                     # Star schema Mermaid ERD (erd.png optional/manual)
│   ├── kpi_definitions.md         # Unambiguous formulas, grain, SQL views, DAX names
│   ├── acceptance_checklist.md    # Final QA checklist across CSV, Oracle, Web Dashboard & optional Power BI
│   ├── dashboard_validation.md    # Web Dashboard vs Oracle SQL & Parquet reconciliation verification
│   ├── dataset_optimization_report.md  # CSV -> Snappy Parquet optimization & Streamlit Cloud guide
│   ├── final_project_audit.md     # Complete 15-section end-to-end technical & QA audit report
│   ├── web_dashboard_guide.md     # User & developer guide for the Streamlit dashboard
│   ├── phase_log.md               # Phase-by-phase build & verification log
│   └── problem_statement.md       # Business context, stakeholders, scope
├── notebooks/
│   ├── 01_profiling.ipynb         # Calls src.profiling.run_profiling()
│   └── 02_cleaning.ipynb          # Calls src.cleaning.run_cleaning()
├── powerbi/                       # Complete Power BI Build Kit (.pbix built manually)
│   ├── README_powerbi.md          # Oracle ODAC + Import mode & CSV fallback build guide
│   ├── build_checklist.md         # Step-by-step manual build checklist
│   ├── data_model.md              # Views, relationships, Date table, hierarchies
│   ├── measures.dax               # All DAX measures with display folders
│   ├── queries_oracle.pq          # Copy-paste Power Query M script for live Oracle SALES_DW
│   ├── queries_csv_fallback.pq    # Copy-paste Power Query M script for local CSV fallback
│   ├── report_layout_spec.md      # 4-page layout, synced slicers, drill-down, drill-through
│   ├── screenshot_checklist.md    # 9 screenshots to capture into docs/images/
│   └── theme.json                 # SalesPerformanceCorporate theme (#17365D / #2878B5 / #20A39E)
├── reports/
│   ├── baseline.json              # Raw truth metrics (541,909 rows / 9,747,747.93 sales)
│   ├── business_insights.md       # Full 6-section insights & 5 recommendations
│   ├── cleaning_summary.json      # Clean/reject counts & bridge identity proof
│   ├── data_quality_report.md     # Before/after DQ metrics, scorecard, masked reject samples
│   ├── executive_summary.md       # Concise interview/evaluator summary
│   ├── insights_summary.md        # Traceable headline insights summary
│   ├── insights_traceability.md   # Insight ID -> CSV -> SQL query/view mapping
│   ├── powerbi_values.json        # PENDING template for manual Power BI reconciliation values
│   ├── profiling_raw.json         # Machine-readable raw profiling metrics
│   ├── profiling_raw.md           # Human-readable raw profiling report
│   ├── reconciliation_report.md   # CSV <-> Oracle PASS / Power BI PENDING report
│   ├── figures/*.png              # 4 matplotlib DQ charts
│   └── sql_outputs/*.csv          # 10 real Oracle SQL query result snapshots
├── sql/
│   ├── 00_user_and_grants.sql     # Creates SALES_DW schema user & grants (run as SYSTEM)
│   ├── 01_ddl_staging.sql         # STG_SALES_RAW, DQ_REJECTS, ETL_RUN_LOG, RECON_RESULT
│   ├── 02_ddl_star_schema.sql     # DIM_DATE, DIM_PRODUCT, DIM_CUSTOMER, DIM_REGION, FACT_SALES
│   ├── 03_load_dimensions.sql     # Idempotent MERGEs + continuous DIM_DATE generation
│   ├── 04_load_fact.sql           # Idempotent MERGE INTO FACT_SALES
│   ├── 05_analysis_queries.sql    # 13 analytical queries (joins, ROLLUP, windows, cohorts)
│   ├── 06_views.sql               # 7 Power BI presentation views (VW_*)
│   ├── 07_reconciliation.sql      # STG vs FACT overall, region, and month reconciliation SQL
│   └── 99_drop_all.sql            # Idempotent teardown script
├── src/
│   ├── cleaning.py                # 7-step cleaning pipeline + Decimal bridge assertions
│   ├── optimize_dataset.py        # Lossless dtype optimizer, Snappy Parquet export & validation
│   ├── data_cleaning.py           # Exploratory initial script (superseded by src/cleaning.py)
│   ├── oracle_loader.py           # Thin-mode DDL executor & batched loader
│   ├── pipeline.py                # Unified CLI: python -m src.pipeline --stage <stage>
│   ├── profiling.py               # Raw profiler & Phase 4 DQ report/chart generator
│   ├── reconcile.py               # Cross-system Decimal reconciliation & RECON_RESULT writer
│   ├── sql_analysis.py            # Applies views, runs analysis queries, exports CSVs
│   └── utils.py                   # Relative path, YAML, .env (override=True), and CSV utilities
└── tests/                         # Pytest suites (37 unit tests + 3 Oracle integration tests)
```

---

## 7. Dataset Information

- **Dataset**: Kaggle Online Retail dataset (`541,909` rows, `8` columns: `InvoiceNo`, `StockCode`, `Description`, `Quantity`, `InvoiceDate`, `UnitPrice`, `CustomerID`, `Country`; `ISO-8859-1` encoding).
- **Expected Raw Location**: `data/raw/data.csv` (~44.5 MB).
- **Why Excluded from Git**: `data/raw/*`, `data/processed/*`, and `data/quarantine/*` are excluded via `.gitignore` to keep the repository lightweight and reproducible. A real 1,000-row sample is tracked at [`data/sample/sales_sample_1000.csv`](data/sample/sales_sample_1000.csv).
- **Manual Download Options**:
  1. Download the Online Retail CSV from Kaggle and place it at `data/raw/data.csv`.
  2. Or configure `KAGGLE_USERNAME` / `KAGGLE_KEY` in `.env` and download via `kaggle datasets download -d <dataset-owner>/<dataset-slug> -p data/raw --unzip`.

---

## 8. Data Cleaning Methodology

Implemented in [`src/cleaning.py`](src/cleaning.py) and driven by [`config/config.yaml`](config/config.yaml) and [`config/column_mapping.yaml`](config/column_mapping.yaml):

1. **Column Standardization**: Maps raw headers to canonical `snake_case`, trims whitespace, normalizes `CustomerID` float artifacts (`17850.0` -> `"17850"`), and falls back `region` from `country`.
2. **Date Validation**: Parses `InvoiceDate` across configured formats (`%m/%d/%Y %H:%M`, `dayfirst: false`); rejects unparseable/`< 2010-01-01` (`BAD_DATE`) and future dates (`FUTURE_DATE`).
3. **Null Handling**: Quarantines missing critical columns (`NULL_CRITICAL`); imputes non-critical `product_name` (`"Unknown Product"`, `1,454` rows), `customer_id` (`"UNKNOWN"`, `135,080` rows), and missing taxonomy defaults (`category`, `sub_category`, `segment`, `discount`).
4. **Deduplication**: Quarantines exact duplicate rows (`DUP_EXACT`: `5,268` rows) keeping the first occurrence; supports conflicting business-key deduplication (`DUP_KEY`).
5. **Amounts, Returns & Outliers**: Quarantines `unit_price <= 0` or `quantity == 0` (`BAD_AMOUNT`: `2,512` rows); retains negative-quantity / `C`-prefixed return lines with positive unit price as `is_return_flag = 1` (`9,251` rows); flags statistical outliers via IQR (`n >= 4`, `45,114` rows flagged) and MAD Modified Z-score (`n == 3`) without rejecting valid bulk orders.
6. **Derived Columns & Region Mapping**: Computes `sales_amount`, `order_line_no`, `year`, `month`, `year_month`, and maps 38 countries into 6 macro-regions (`United Kingdom`, `Europe`, `Asia-Pacific`, `Middle East & Africa`, `Americas`, `Unknown` for `442` `Unspecified` rows).
7. **Outputs & Bridge Identity**: Writes `data/processed/sales_clean.csv`, `data/quarantine/rejects.csv`, and [`reports/cleaning_summary.json`](reports/cleaning_summary.json), asserting exact row and `Decimal` sales bridges.

---

## 9. Oracle Database Warehouse

Configured in [`docker-compose.yml`](docker-compose.yml) using `gvenzl/oracle-free:23-slim` (Oracle Free, service `FREEPDB1`, port `1521`, persistent volume `oracle_data`):

- **Staging & Audit ([`sql/01_ddl_staging.sql`](sql/01_ddl_staging.sql))**: `STG_SALES_RAW` (`534,129` rows), `DQ_REJECTS` (`7,780` rows), `ETL_RUN_LOG`, `RECON_RESULT`.
- **Star Schema ([`sql/02_ddl_star_schema.sql`](sql/02_ddl_star_schema.sql))**:
  - `DIM_DATE` (`374` continuous calendar days `2010-12-01`..`2011-12-09`)
  - `DIM_PRODUCT` (`3,938` unique SKUs)
  - `DIM_CUSTOMER` (`4,372` records, incl. `UNKNOWN`)
  - `DIM_REGION` (`38` region/country combinations)
  - `FACT_SALES` (`534,129` order-line rows with PK, composite UK `(order_id, order_line_no)`, 4 FK constraints, `CHECK` constraints, and FK indexes; `0` orphan FKs).
- **Idempotent Loading**: [`sql/03_load_dimensions.sql`](sql/03_load_dimensions.sql) and [`sql/04_load_fact.sql`](sql/04_load_fact.sql) use `MERGE INTO` so re-running `--stage load` creates zero duplicates.

---

## 10. SQL Analytics & Presentation Views

- **Analytical Queries ([`sql/05_analysis_queries.sql`](sql/05_analysis_queries.sql))**: 13 executable queries demonstrating star-schema joins + `LEFT JOIN` orphan anti-check, `GROUP BY / HAVING / ROLLUP`, Top 10 by sales & units (`RANK()`, `DENSE_RANK()`, `FETCH FIRST 10 ROWS ONLY`), monthly `LAG()` MoM %, `SUM() OVER` running total, 3-month moving average, yearly regional ranking (`RANK() OVER (PARTITION BY year ...)`), `NTILE(4)` customer quartiles, `ROW_NUMBER()` latest order, first-order cohorts, and `RATIO_TO_REPORT()`.
- **Seven Presentation Views ([`sql/06_views.sql`](sql/06_views.sql))**:
  1. `VW_SALES_DETAIL` (`534,129` rows)
  2. `VW_KPI_SUMMARY` (`1` row)
  3. `VW_MONTHLY_TREND` (`13` rows)
  4. `VW_TOP_PRODUCTS` (`3,938` rows)
  5. `VW_REGION_PERFORMANCE` (`6` rows)
  6. `VW_CATEGORY_PERFORMANCE` (`1` row)
  7. `VW_CUSTOMER_SEGMENTS` (`4,372` rows)
- **Exported Snapshots**: 10 real CSV outputs saved in [`reports/sql_outputs/`](reports/sql_outputs/).

---

## 11. Interactive Dashboards (Primary Streamlit Web App + Optional Power BI Kit)

### 11.1 Enterprise Web Dashboard (Primary Deliverable — Complete & Verified)
Launch interactively on Windows via:
```powershell
pip install -r dashboard/requirements.txt
.\.venv\Scripts\python.exe -m streamlit run dashboard/app.py
```
- **Six Analytical Pages** ([`dashboard/pages/`](dashboard/pages/)):
  1. **Executive Overview**: 6 KPI cards (`Total Sales`, `Total Orders`, `Units Sold`, `Avg Order Value`, `Unique Customers`, `Return Rate`), Monthly Trend + 3M Moving Avg, Sales by Region, Top 10 Products, and Order Line Composition.
  2. **Sales Trends**: Peak (`2011-11`) & lowest full month (`2011-04`), MoM Growth %, Order Volume, and Units Sold trends.
  3. **Regional & Country Analysis**: Macro-region bar + share donut, interactive country drill-down selector, and comparison tables.
  4. **Product Analysis**: Top 10 by sales & units, Bottom 10 by net sales, Top 50 volume-vs-revenue scatter, and searchable catalog table.
  5. **Customer Analysis**: Identified (`4,371`, `84.92%`) vs Anonymous (`UNKNOWN`, `15.08%`) split, `NTILE(4)` spend quartiles (`Q1`–`Q4`), and first-order monthly cohorts.
  6. **Data Quality & Insights**: Raw/Clean/Rejects bridge, CSV↔Oracle reconciliation status, returns drag (`-893,979.73`), 5 verified findings, and 5 data-backed recommendations.
- **Data Architecture & Cloud Readiness**: `@st.cache_data` 4-tier loader (`Oracle VW_SALES_DETAIL` -> `Remote Parquet via SALES_PARQUET_URL` -> `Local Parquet (6.97 MB, 92.49% smaller, 0.227s load)` -> `Local CSV Fallback`); enterprise UI theme (`#F5F7FB` canvas, `#142D4E` sidebar, `#2878B5` / `#20A39E` accents). See [`docs/web_dashboard_guide.md`](docs/web_dashboard_guide.md), [`docs/dataset_optimization_report.md`](docs/dataset_optimization_report.md), and [`docs/dashboard_validation.md`](docs/dashboard_validation.md).

### 11.2 Optional Power BI Desktop Build Kit (`.pbix` Not Required for Submission)

> **Scope Note:** The Streamlit Web Dashboard is the primary interactive deliverable for this project. A Power BI `.pbix` binary is **optional** and not required for submission; the supporting Corporate Build Kit ([`powerbi/`](powerbi/), including [`powerbi/queries_oracle.pq`](powerbi/queries_oracle.pq) and [`powerbi/queries_csv_fallback.pq`](powerbi/queries_csv_fallback.pq)) is preserved for supplemental BI assembly.

Designed 4 interactive pages in [`powerbi/report_layout_spec.md`](powerbi/report_layout_spec.md) using DAX measures in [`powerbi/measures.dax`](powerbi/measures.dax) and Corporate styling in [`powerbi/theme.json`](powerbi/theme.json) (`SalesPerformanceCorporate`: `#FFFFFF` background, Navy `#17365D`, Blue `#2878B5`, Teal `#20A39E`, `Segoe UI`):
1. **Executive Overview**: 6 KPI cards, monthly sales trend with `Sales MoM %` + `Year > Quarter > Month` drill-down, sales by region, top 10 products, positive vs return sales composition.
2. **Regional & Category Analysis**: Geography drill-down matrix (`region > country > state > city`) with drill-through to `Order Line Detail`, category treemap/bar, yearly regional comparison.
3. **Product & Customer Analysis**: Top 10 & Bottom 10 products, customer type donut (`Identified` vs `Anonymous`), `Q1`–`Q4` spend quartile table.
4. **Data Quality & Reconciliation**: Unfiltered reconciliation cards, `RECON_RESULT` status table, `DQ_REJECTS` by reason, and Region/Month matrices for populating [`reports/powerbi_values.json`](reports/powerbi_values.json).
- **Interactivity**: 3+ synced slicers (`Region`, `Year/Month`, `Category`, optional `Customer Type`), custom Tooltip page, Drill-Through detail page, and `Reset Filters` bookmark.

---

## 12. Key Verified KPIs (`2010-12-01` to `2011-12-09`)

Source: [`reports/sql_outputs/kpi_summary.csv`](reports/sql_outputs/kpi_summary.csv) (`VW_KPI_SUMMARY`), [`reports/cleaning_summary.json`](reports/cleaning_summary.json), [`reports/reconciliation_report.md`](reports/reconciliation_report.md).

| Metric | Verified Value |
|---|---:|
| Raw Dataset Rows | `541,909` |
| Clean Dataset Rows (`FACT_SALES`) | `534,129` |
| Rejected / Quarantined Rows (`DQ_REJECTS`) | `7,780` (`5,268` `DUP_EXACT`, `2,512` `BAD_AMOUNT`) |
| Total Net Sales | `9,748,131.07` |
| Total Orders | `23,796` |
| Units Sold | `5,296,860` |
| Average Order Value (AOV) | `409.65` |
| Unique Identified Customers | `4,371` |
| Return Lines / Return Rate % | `9,251` (`1.732%`) |
| Return Sales Value | `-893,979.73` (`8.40%` of positive gross sales `10,642,110.80`) |
| CSV <-> Oracle Reconciliation Variance | `0.00` (`0.000000%` — **PASS**) |

---

## 13. Business Insights Highlights

Full narrative: [`reports/business_insights.md`](reports/business_insights.md) · Evaluator summary: [`reports/executive_summary.md`](reports/executive_summary.md) · Traceability: [`reports/insights_traceability.md`](reports/insights_traceability.md).

1. **Q4 Revenue Surge (`Sep–Nov 2011`)**: Combined `2011-09` through `2011-11` generated `3,543,110.71` (`36.35%` of net sales), peaking in **`2011-11` (`1,456,145.80`, `3,210` orders)** vs weakest full month **`2011-04` (`492,367.84`, AOV `331.34`)** (`monthly_trend.csv`).
2. **Top-Quartile Customer Concentration**: `Q1` (`1,093` of `4,371` identified customers) generated `6,508,604.42` (**`78.62%`** of identified sales; **`66.77%`** of total sales), while identified customers overall represent `84.92%` (`8,278,519.42`) and anonymous transactions account for `15.08%` (`1,469,611.65`) (`customer_quartiles_summary.csv`).
3. **UK Dominance vs High-AOV Export Corridors**: `United Kingdom` contributes **`84.21%`** (`8,209,328.69`, AOV `383.18`), whereas `Europe` (`13.57%`, `1,322,961.51`, AOV `600.53`, led by `Netherlands` at `284,661.54`) and `Asia-Pacific` (`1.96%`, `191,379.02`, AOV `1,568.68`, led by `Australia` at `137,009.77`) deliver higher order values (`region_performance.csv`, `region_country_rollup.csv`).
4. **Long-Tail Product Mix & Postage Lines**: Top 10 revenue SKUs contribute **`9.93%`** (`968,109.68`) across `3,938` SKUs, with postage codes `DOT` (`206,245.48`, #1) and `POST` (`66,230.64`, #7) ranking alongside top physical SKU `22423` (`REGENCY CAKESTAND 3 TIER`, `164,459.49`), top unit-volume SKU `22197` (`POPCORN HOLDER`, `56,427` units), and 4 overlapping revenue/volume leaders (`85123A`, `85099B`, `23084`, `84879`).
5. **Return Drag**: Return lines (`1.732%` of lines) offset `8.40%` of positive gross sales (`-893,979.73` vs `10,642,110.80`).

---

## 14. Data Quality & Reconciliation

- **DQ Scorecard ([`reports/data_quality_report.md`](reports/data_quality_report.md))**: Completeness `96.85% -> 100.00%`, Uniqueness `99.03% -> 100.00%`, Validity `99.54% -> 100.00%`, Consistency `99.92% -> 100.00%`.
- **Bridge Identity**: `541,909 raw = 534,129 clean + 7,780 rejected`; `9,747,747.93 raw = 9,748,131.07 clean + (-383.14) rejected + 0.00 adjustments`.
- **Cross-System Reconciliation ([`reports/reconciliation_report.md`](reports/reconciliation_report.md))**:
  - Clean CSV vs Oracle `STG_SALES_RAW` & `FACT_SALES` (overall, all 6 regions, all 13 months): **`0` row diff, `0.00` (`0.000000%`) sales diff — PASS** (`31 PASS, 0 FAIL` persisted in Oracle `RECON_RESULT`).
  - Power BI Stage: **`24 PENDING`** until [`reports/powerbi_values.json`](reports/powerbi_values.json) is populated from `powerbi/SalesPerformance.pbix`.

---

## 15. Installation & Setup (Windows PowerShell)

```powershell
git clone <YOUR_GITHUB_REPOSITORY_URL>
cd hcl_project

python -m venv .venv

# If script execution is blocked in PowerShell, run once for the current session:
# Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\.venv\Scripts\Activate.ps1

python -m pip install --upgrade pip
pip install -r requirements.txt
```

---

## 16. Environment Configuration

1. Copy the template file (never commit `.env`):
   ```powershell
   Copy-Item .env.example .env
   ```
2. Edit `.env` with your Oracle credentials and connection settings:
   - `ORACLE_USER=SALES_DW`
   - `ORACLE_PASSWORD=<your_sales_dw_password>`
   - `ORACLE_SYSTEM_PASSWORD=<your_system_password>`
   - `ORACLE_HOST=localhost`
   - `ORACLE_PORT=1521`
   - `ORACLE_SERVICE=FREEPDB1`
   - `ORACLE_DSN=localhost:1521/FREEPDB1`
3. Start the Docker Oracle container and wait until `healthy`:
   ```powershell
   docker compose up -d
   docker compose ps
   ```

---

## 17. Running the Project

```powershell
# 1. Profile raw CSV and record baseline truth (requires data/raw/data.csv)
.\.venv\Scripts\python.exe -m src.pipeline --stage profile

# 2. Clean raw CSV and generate quarantine + cleaning summary
.\.venv\Scripts\python.exe -m src.pipeline --stage clean

# 3. Generate Data Quality report and 4 PNG figures
.\.venv\Scripts\python.exe -m src.profiling --report

# 4. Initialize Oracle SALES_DW user (first time, as SYSTEM) and create tables
.\.venv\Scripts\python.exe -m src.oracle_loader --init-user --ddl
# (Subsequent DDL re-run only: .\.venv\Scripts\python.exe -m src.pipeline --stage ddl)

# 5. Load clean CSV, dimensions, fact table, and rejects into Oracle
.\.venv\Scripts\python.exe -m src.pipeline --stage load

# 6. Create 7 Power BI views, run 13 analysis queries, and export reports/sql_outputs/*.csv
.\.venv\Scripts\python.exe -m src.sql_analysis

# 7. Run cross-system reconciliation (exits non-zero on FAIL)
.\.venv\Scripts\python.exe -m src.pipeline --stage recon

# 8. (Optional) Generate Snappy-compressed Parquet (92.49% smaller) & validate parity
.\.venv\Scripts\python.exe -m src.optimize_dataset

# 9. Launch the interactive Streamlit + Plotly web dashboard
.\.venv\Scripts\python.exe -m streamlit run dashboard/app.py
```

*(If GNU `make` is installed, equivalent targets exist in [`Makefile`](Makefile): `setup`, `profile`, `clean`, `ddl`, `load`, `recon`, `test`, `lint`, `all`.)*

---

## 18. Testing & Linting

```powershell
# Unit & consistency tests (no Oracle database required)
.\.venv\Scripts\python.exe -m pytest -m "not integration"

# Ruff lint across the repository (configured via ruff.toml)
.\.venv\Scripts\python.exe -m ruff check .

# Live Oracle integration tests (requires running Docker Oracle container)
.\.venv\Scripts\python.exe -m pytest -m integration
```

---

## 19. Screenshots

Target directory: `docs/images/` (exact checklist in [`powerbi/screenshot_checklist.md`](powerbi/screenshot_checklist.md)):
- `docs/images/01_oracle_connection.png` — *PENDING manual Power BI Desktop capture*
- `docs/images/02_power_query_tables.png` — *PENDING manual Power BI Desktop capture*
- `docs/images/03_data_model_erd.png` — *PENDING manual Power BI Desktop capture*
- `docs/images/04_dax_measures.png` — *PENDING manual Power BI Desktop capture*
- `docs/images/05_page1_executive_overview.png` — *PENDING manual Power BI Desktop capture*
- `docs/images/06_page2_regional_drilldown.png` — *PENDING manual Power BI Desktop capture*
- `docs/images/07_page3_product_customer.png` — *PENDING manual Power BI Desktop capture*
- `docs/images/08_page4_dq_reconciliation.png` — *PENDING manual Power BI Desktop capture*
- `docs/images/09_reconciliation_pass.png` — *PENDING manual Power BI reconciliation run*

---

## 20. Limitations

- **No Profit or Cost Data**: `profit` is `NULL` across all rows; margin/profitability cannot be analyzed.
- **Placeholder Taxonomy**: `category` (`General Retail`), `sub_category` (`Unspecified`), and `segment` (`Unknown`) are single defaults because `data.csv` lacks taxonomy attributes.
- **Limited Sub-Country Geography**: `state`, `city`, and `postal_code` are `NULL` (`442` `Unspecified` country rows mapped to `Unknown`).
- **Anonymous Customer Share**: `135,080` raw rows (`24.93%` of lines; `15.08%` of net sales) lack `CustomerID` (`UNKNOWN`).
- **12.3-Month Time Window**: `2010-12-01` to `2011-12-09` includes only 9 days of December 2011, blocking full-year YoY comparisons.
- **Optional Power BI Artifacts**: Power BI `.pbix` (`powerbi/SalesPerformance.pbix`) is optional and not required for submission; if assembled manually, follow [`powerbi/build_checklist.md`](powerbi/build_checklist.md).

---

## 21. Manual Tasks

- [ ] Review [`docs/final_project_audit.md`](docs/final_project_audit.md) and [`docs/acceptance_checklist.md`](docs/acceptance_checklist.md).
- [ ] Stage, commit, and push final updates manually to `origin/main` (`git push origin main`).
- [ ] *(Optional — Power BI)* If building a supplemental `.pbix`, follow [`powerbi/build_checklist.md`](powerbi/build_checklist.md), populate [`reports/powerbi_values.json`](reports/powerbi_values.json), and capture screenshots into `docs/images/`.

---

## 22. Future Improvements

- Integrate unit cost / margin tables to unlock `Profit Margin %` across SKUs and regions.
- Enrich product taxonomy (`category`, `sub_category`) and customer segments (`B2B` vs `B2C`) from ERP master data.
- Capture postal/city geography and checkout customer IDs upstream to eliminate `UNKNOWN` attribution gaps.
- Add RFM churn scoring, supplier lead-time inventory alerts, and scheduled Power BI Gateway refresh.

---

## 23. License & Contributions

- Licensed under the **MIT License** — see [`LICENSE`](LICENSE).
- Contribution workflow and coding standards — see [`CONTRIBUTING.md`](CONTRIBUTING.md).
