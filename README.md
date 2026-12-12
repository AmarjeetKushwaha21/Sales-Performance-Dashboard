# Sales Performance & Business Intelligence Dashboard

[![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-blue.svg)](https://www.python.org/)
[![Streamlit App](https://img.shields.io/badge/Streamlit-Live%20Demo-FF4B4B.svg)](https://sales-performance-dashboard-3h72ix3zil5a9xcafottrg.streamlit.app/)
[![Oracle Database](https://img.shields.io/badge/Oracle-26ai%20Free-red.svg)](https://www.oracle.com/database/free/)
[![CI](https://img.shields.io/badge/CI-GitHub%20Actions-2088FF.svg)](.github/workflows/ci.yml)
[![Power BI](https://img.shields.io/badge/Power%20BI-Optional%20Kit-yellow.svg)](powerbi/README_powerbi.md)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)

An end-to-end retail and e-commerce analytics engineering project transforming `541,909` raw transactions into reconciled warehouse data, analytical SQL views, traceable business insights, and an interactive **6-page Streamlit & Plotly web dashboard**.

---

## 1. Live Dashboard Demo

- **Live Web Application:** [Sales Performance & BI Dashboard (Streamlit Cloud)](https://sales-performance-dashboard-3h72ix3zil5a9xcafottrg.streamlit.app/)
- **GitHub Repository:** [AmarjeetKushwaha21/Sales-Performance-Dashboard](https://github.com/AmarjeetKushwaha21/Sales-Performance-Dashboard)
- **Primary Deliverable:** The **Streamlit Web Dashboard** (`dashboard/app.py`) is the primary interactive deliverable for evaluation, demonstration, and cloud deployment. An optional **Power BI Build Kit** (`powerbi/`) is also included for reference; a compiled `.pbix` file is **not** required for project submission.

---

## 2. Project Overview

Raw retail exports frequently contain duplicate scans, missing customer IDs, invalid unit prices, and cancellation lines that cause discrepancies across source spreadsheets, SQL warehouses, and BI reports. This project implements a complete, audited analytics workflow:

1. **Profiles** the raw Online Retail CSV (`541,909` rows) and records baseline row/sales truth before transformations.
2. **Cleans & quarantines** invalid or duplicate records (`7,780` rows) using config-driven rules in Python (`pandas` + `Decimal`), maintaining an exact bridge identity (`raw = clean + rejected + adjustments`).
3. **Optimizes** the cleaned dataset (`534,129` rows) from `92.82 MiB` CSV to a `6.97 MiB` Snappy-compressed Parquet file (`92.49%` size reduction) with verified metric parity.
4. **Models & loads** clean records into an **Oracle Database** star schema (`DIM_DATE`, `DIM_PRODUCT`, `DIM_CUSTOMER`, `DIM_REGION`, `FACT_SALES`) via thin-mode `python-oracledb` `MERGE` pipelines.
5. **Analyzes & reconciles** metrics through 13 Oracle SQL queries, 7 `VW_*` presentation views, and cross-system `Decimal` checks (`0.00` variance).
6. **Visualizes & explains** performance through a 6-page interactive **Streamlit + Plotly** application featuring a four-tier data-loading fallback chain (`Oracle -> Remote Parquet -> Local Parquet -> Local CSV`).

---

## 3. Business Problem

Retail leadership, regional managers, and analysts struggle with raw transactional files where:
- Exact duplicates inflate revenue totals and zero/negative unit prices corrupt average order value calculations.
- Product returns/cancellations (`C`-prefixed invoices / negative quantities) skew product and customer rankings unless explicitly tracked.
- Missing `CustomerID` records (`24.93%` of raw rows) break cohort attribution if dropped silently or collapsed carelessly into customer quartiles.
- Stakeholders lack mathematical proof that dashboard figures match source records and database tables.

Detailed problem scope: [`docs/problem_statement.md`](docs/problem_statement.md).

---

## 4. Project Objectives

- Enforce **zero silent data drops** by quarantining every rejected row with explicit reason codes (`DUP_EXACT`, `BAD_AMOUNT`).
- Guarantee **cross-system reconciliation** (`0` row variance; `0.00` sales variance between clean CSV, Parquet, and Oracle `FACT_SALES`).
- Implement a dimensional star schema and advanced Oracle analytical SQL (`JOIN`, `ROLLUP`, `HAVING`, `RANK`, `DENSE_RANK`, `LAG`, running totals, 3-month moving averages, `NTILE(4)`, cohorts, `RATIO_TO_REPORT`).
- Deliver a responsive, cloud-ready **Streamlit** dashboard with verified KPI parity and full insight traceability back to SQL outputs.

---

## 5. Key Features

- **Config-Driven ETL & Quarantine Pipeline**: YAML-managed cleaning, date parsing, region mapping (`38` countries -> `6` macro-regions), flag-only IQR/MAD outlier detection, and return flagging (`is_return_flag = 1`).
- **Four-Tier Resilient Data Loader**: Automatically resolves `Oracle VW_SALES_DETAIL -> Remote Parquet -> Local Parquet -> Local CSV fallback` with `@st.cache_data` caching and sanitized error handling.
- **Six Interactive Streamlit Pages**: Global Date Range, Region, Return-Exclusion filters, one-click `Clear Filters`, responsive KPI cards, and interactive Plotly charts.
- **Automated Quality Gates**: `47` unit/dashboard tests (`pytest -m "not integration"`), `3` Oracle integration tests, `ruff check .` linting, and GitHub Actions CI.

---

## 6. Technology Stack

| Layer | Technology | Role in Project |
|---|---|---|
| **Language & Runtime** | Python `3.11+` (`3.14.6` local / `3.12` CI) | Pipeline orchestration, cleaning, reconciliation, optimization, testing |
| **Data Processing** | `pandas`, `numpy`, `pyyaml`, `python-dotenv` | Profiling, rule-based transformations, `Decimal` validation, YAML config |
| **Storage Optimization** | `PyArrow`, Apache Parquet (`Snappy`) | Lossless schema optimization (`92.82 MiB` CSV -> `6.97 MiB` Parquet) |
| **Data Warehouse** | Oracle Database (`26ai`/`23` Free Docker), Oracle SQL | Staging (`STG_SALES_RAW`), star schema (`DIM_*`, `FACT_SALES`), `VW_*` views, `RECON_RESULT` |
| **Database Driver** | `python-oracledb` (thin mode) | Batched `executemany(..., batcherrors=True)` and SQL analytics execution |
| **Primary Dashboard** | `Streamlit`, `Plotly`, custom HTML/CSS | 6-page interactive enterprise analytics web app (`dashboard/app.py`) |
| **Optional BI Kit** | Power BI Build Kit (DAX, Power Query M, Corporate Theme) | Supplemental desktop design specs in `powerbi/` (`.pbix` optional / not required) |
| **QA & CI/CD** | `Pytest`, `Ruff`, GitHub Actions | Unit/AppTest/reconciliation suite, static linting, automated push/PR checks |

---

## 7. System Architecture

```mermaid
flowchart TD
    RAW["Raw Kaggle CSV (data/raw/data.csv - gitignored)"] --> PROF["Python Profiling (src/profiling.py)"]
    PROF --> BASE["Baseline Truth (reports/baseline.json)"]
    PROF --> CLEAN["Python Cleaning Engine (src/cleaning.py)"]
    CLEAN --> QUAR["Quarantine & DQ Reports (data/quarantine/rejects.csv, reports/data_quality_report.md)"]
    CLEAN --> CLEANCSV["Clean CSV (data/processed/sales_clean.csv - 92.82 MiB, gitignored)"]
    CLEANCSV --> OPT["Dataset Optimizer (src/optimize_dataset.py)"]
    OPT --> PARQ["Optimized Parquet (data/processed/sales_clean.parquet - 6.97 MiB, tracked)"]
    CLEANCSV --> STG["Oracle Staging (STG_SALES_RAW, DQ_REJECTS, ETL_RUN_LOG)"]
    QUAR --> STG
    STG --> STAR["Oracle Star Schema (DIM_DATE, DIM_PRODUCT, DIM_CUSTOMER, DIM_REGION, FACT_SALES)"]
    STAR --> VIEWS["SQL Views (7 VW_* views in sql/06_views.sql)"]
    VIEWS --> CSVOUT["SQL Snapshots (reports/sql_outputs/*.csv)"]
    VIEWS -. "Tier 1: Oracle" .-> APP["Streamlit Dashboard (dashboard/app.py)"]
    PARQ -. "Tier 2/3: Remote or Local Parquet" .-> APP
    CLEANCSV -. "Tier 4: Local CSV Fallback" .-> APP
    BASE -.-> RECON["Reconciliation Engine (src/reconcile.py -> RECON_RESULT)"]
    CLEANCSV -.-> RECON
    STAR -.-> RECON
    VIEWS -. "Optional Supplement" .-> PBI["Power BI Build Kit (powerbi/)"]
```

Architecture & data model documentation: [`docs/architecture.md`](docs/architecture.md) and [`docs/erd.md`](docs/erd.md).

---

## 8. Repository Structure

```text
Sales-Performance-Dashboard/
├── .github/workflows/ci.yml            # GitHub Actions CI: ruff check . & pytest -m "not integration"
├── .streamlit/config.toml              # Light theme & hides duplicate multipage sidebar nav
├── .env.example                        # Safe environment variable template (no credentials)
├── .gitignore                          # Excludes .env, raw/quarantine/CSV processed data & other *.parquet
├── CONTRIBUTING.md                     # Branch naming, commit conventions, PR guidelines
├── LICENSE                             # MIT License
├── Makefile                            # Convenience targets: setup, profile, clean, ddl, load, recon, dashboard, test, lint
├── README.md                           # Project documentation
├── docker-compose.yml                  # Oracle Free container (port 1521, healthcheck, persistent volume)
├── pytest.ini                          # Registers @pytest.mark.integration marker
├── requirements.txt                    # Core + Streamlit Cloud deployment dependencies
├── ruff.toml                           # Shared Ruff linter configuration
├── config/
│   ├── config.yaml                     # Pipeline paths, date formats, cleaning rules, region mappings
│   └── column_mapping.yaml             # Raw CSV header -> canonical schema mapping
├── dashboard/                          # Primary interactive Streamlit + Plotly application
│   ├── README.md                       # Dashboard quick-start and structure overview
│   ├── requirements.txt                # Dashboard runtime dependencies
│   ├── app.py                          # Entrypoint, 6-page sidebar navigation, filters & active source badge
│   ├── config.py                       # UI palette tokens, schemas, SALES_PARQUET_URL & config paths
│   ├── data_loader.py                  # Cached 4-tier loader (Oracle -> Remote Parquet -> Local Parquet -> CSV)
│   ├── calculations.py                 # KPI, monthly trend, regional, product, customer & return logic
│   ├── components.py                   # Responsive KPI grid, neutral formatters & Plotly chart builders
│   ├── assets/style.css                # Enterprise light theme (#F5F7FB canvas, #142D4E sidebar)
│   └── pages/                          # 6 analytical page modules (overview .. data_quality)
├── data/
│   ├── raw/                            # Excluded from Git (raw data.csv placed locally)
│   ├── interim/                        # Excluded from Git
│   ├── processed/                      # sales_clean.parquet (6.97 MiB) tracked; sales_clean.csv (92.82 MiB) excluded
│   ├── quarantine/                     # Excluded from Git (rejects.csv generated locally)
│   └── sample/sales_sample_1000.csv    # Tracked 1,000-row sample from the raw dataset
├── docs/                               # Architecture, data dictionary, KPI defs, audit & optimization reports
├── notebooks/                          # Exploratory & pipeline-backed Jupyter notebooks (01_profiling, 02_cleaning)
├── powerbi/                            # Optional Power BI Desktop build kit (.pbix not required for submission)
├── reports/
│   ├── figures/*.png                   # 4 matplotlib Data Quality visualizations
│   ├── sql_outputs/*.csv               # 10 verified Oracle SQL output snapshots
│   └── *.json / *.md                   # Baseline, cleaning summary, DQ report, insights & reconciliation reports
├── sql/                                # 00_user_and_grants .. 07_reconciliation + 99_drop_all
├── src/                                # ETL, Oracle loader, SQL analysis, reconciliation & Parquet optimizer
└── tests/                              # 47 unit/dashboard tests + 3 Oracle integration tests
```

---

## 9. Dataset Information

- **Source**: Kaggle Online Retail dataset (`541,909` rows, `8` raw columns: `InvoiceNo`, `StockCode`, `Description`, `Quantity`, `InvoiceDate`, `UnitPrice`, `CustomerID`, `Country`; `ISO-8859-1` encoding).
- **Git Tracking vs Exclusions (`.gitignore`)**:
  - **Excluded from Git**: `data/raw/data.csv` (~43.5 MiB), `data/processed/sales_clean.csv` (`92.82 MiB`), `data/quarantine/rejects.csv` (~1.21 MiB), intermediate exports, `.env`, and any other `*.parquet` files.
  - **Intentionally Tracked in Git**: `data/processed/sales_clean.parquet` (`6.97 MiB`, `534,129` clean rows) via explicit negation `!data/processed/sales_clean.parquet` so Streamlit Community Cloud can run immediately from the repository without requiring an external database or object store.
  - **Tracked Sample**: [`data/sample/sales_sample_1000.csv`](data/sample/sales_sample_1000.csv) (`1,000` raw sample rows).
- **Privacy Check**: `customer_name`, `state`, `city`, `postal_code`, and `profit` are `100% NULL` across all `534,129` rows (`0` email or phone patterns found); `customer_id` holds opaque 5-digit numeric codes plus `"UNKNOWN"`.
- **Reproducing Raw Cleaning Locally**: Download the Online Retail CSV into `data/raw/data.csv` (or via Kaggle API credentials in `.env`) and run `--stage profile` and `--stage clean`.

---

## 10. Data Cleaning Methodology

Implemented in [`src/cleaning.py`](src/cleaning.py) and driven by [`config/config.yaml`](config/config.yaml):

1. **Standardization**: Maps raw headers to `snake_case`, strips whitespace, normalizes `CustomerID` float artifacts (`17850.0` -> `"17850"`), and maps `Country` to `region` / `country`.
2. **Date Validation**: Parses `InvoiceDate` (`%m/%d/%Y %H:%M`, `dayfirst: false`); quarantines unparseable/`< 2010-01-01` dates (`BAD_DATE`) and future dates (`FUTURE_DATE`).
3. **Null Handling**: Quarantines missing critical fields (`NULL_CRITICAL`); imputes `product_name` (`"Unknown Product"`, `1,454` raw rows), `customer_id` (`"UNKNOWN"`, `135,080` raw rows), and default taxonomy attributes.
4. **Deduplication**: Quarantines exact duplicate rows (`DUP_EXACT`: `5,268` rows) while retaining the first record.
5. **Amounts, Returns & Outliers**: Quarantines `unit_price <= 0` or `quantity == 0` (`BAD_AMOUNT`: `2,512` rows); keeps negative-quantity / `C`-prefixed return lines with positive unit prices as `is_return_flag = 1` (`9,251` rows); flags statistical outliers via IQR (`n >= 4`, `45,114` flagged) and MAD Modified Z-score (`n == 3`) without deleting valid orders.
6. **Region Normalization**: Maps `38` countries into `6` macro-regions (`United Kingdom`, `Europe`, `Asia-Pacific`, `Middle East & Africa`, `Americas`, `Unknown` for `442` `"Unspecified"` rows).
7. **Bridge Assertions**: Verifies exact row and `Decimal` sales bridges before writing `sales_clean.csv`, `rejects.csv`, and [`reports/cleaning_summary.json`](reports/cleaning_summary.json).

---

## 11. Oracle Database Architecture

Configured in [`docker-compose.yml`](docker-compose.yml) (Oracle Free `FREEPDB1`, port `1521`, persistent volume `oracle_data`):

- **Staging & Audit ([`sql/01_ddl_staging.sql`](sql/01_ddl_staging.sql))**: `STG_SALES_RAW` (`534,129` rows), `DQ_REJECTS` (`7,780` rows), `ETL_RUN_LOG`, and `RECON_RESULT`.
- **Star Schema ([`sql/02_ddl_star_schema.sql`](sql/02_ddl_star_schema.sql))**:
  - `DIM_DATE` (`374` calendar days from `2010-12-01` to `2011-12-09`)
  - `DIM_PRODUCT` (`3,938` unique SKUs)
  - `DIM_CUSTOMER` (`4,372` records, including `UNKNOWN`)
  - `DIM_REGION` (`38` region/country combinations)
  - `FACT_SALES` (`534,129` order lines with `PK_FACT_SALES`, unique `(order_id, order_line_no)`, 4 foreign keys, domain `CHECK` constraints, and FK indexes; `0` orphan FKs).
- **Idempotent Loads**: [`sql/03_load_dimensions.sql`](sql/03_load_dimensions.sql) and [`sql/04_load_fact.sql`](sql/04_load_fact.sql) use `MERGE INTO` so repeated `--stage load` runs produce zero duplicates.

---

## 12. SQL Analytics

- **Analytical Queries ([`sql/05_analysis_queries.sql`](sql/05_analysis_queries.sql))**: 13 queries covering star-schema joins, `LEFT JOIN` orphan checks, `GROUP BY / HAVING / ROLLUP`, Top 10 by revenue & units (`RANK()`, `DENSE_RANK()`, `FETCH FIRST 10 ROWS ONLY`), `LAG()` MoM growth %, `SUM() OVER` running totals, 3-month moving averages, yearly regional ranking (`RANK() OVER (PARTITION BY year ...)`), `NTILE(4)` spend quartiles, `ROW_NUMBER()` latest orders, first-order cohorts, and `RATIO_TO_REPORT()`.
- **Seven Presentation Views ([`sql/06_views.sql`](sql/06_views.sql))**: `VW_SALES_DETAIL`, `VW_KPI_SUMMARY`, `VW_MONTHLY_TREND`, `VW_TOP_PRODUCTS`, `VW_REGION_PERFORMANCE`, `VW_CATEGORY_PERFORMANCE`, and `VW_CUSTOMER_SEGMENTS`.
- **Snapshots**: All 10 exported query CSVs are stored in [`reports/sql_outputs/`](reports/sql_outputs/).

---

## 13. Interactive Streamlit Dashboard (Primary Deliverable)

Implemented in [`dashboard/`](dashboard/) using Streamlit and Plotly with a custom enterprise light theme (`#F5F7FB` canvas, `#142D4E` sidebar, `#2878B5` primary blue, `#20A39E` secondary teal):

### Six Dashboard Pages
1. **Executive Overview ([`overview.py`](dashboard/pages/overview.py))**: 6 KPI cards (`Total Sales`, `Total Orders`, `Units Sold`, `Avg Order Value`, `Unique Customers`, `Return Rate`), Monthly Sales Trend + 3-Month Moving Average, Sales by Region, Top 10 Products, and Order Line Composition.
2. **Sales Trends ([`sales_trends.py`](dashboard/pages/sales_trends.py))**: Peak (`2011-11`) & lowest full month (`2011-04`), MoM Growth % bar chart, Order Volume, and Units Sold trends.
3. **Regional Analysis ([`regional_analysis.py`](dashboard/pages/regional_analysis.py))**: Macro-region revenue & share donut, interactive region-to-country drill-down, and comparison tables.
4. **Product Analysis ([`product_analysis.py`](dashboard/pages/product_analysis.py))**: Top 10 by revenue & units, Bottom 10 by net sales, Top 50 volume-vs-revenue scatter, and searchable SKU table.
5. **Customer Analysis ([`customer_analysis.py`](dashboard/pages/customer_analysis.py))**: Identified (`4,371`, `84.92%`) vs Anonymous (`UNKNOWN`, `15.08%`) breakdown, `NTILE(4)` spend quartiles (`Q1`–`Q4`), and first-order monthly cohorts.
6. **Data Quality ([`data_quality.py`](dashboard/pages/data_quality.py))**: Raw/Clean/Rejects bridge, Cross-System Reconciliation table, returns analysis, 5 verified findings, and 5 data-backed recommendations.

### Four-Tier Data-Loading Architecture ([`dashboard/data_loader.py`](dashboard/data_loader.py))
1. **Oracle Database (`VW_SALES_DETAIL`)**: Used first when `.env` credentials are configured and Oracle is reachable.
2. **Remote Parquet (`SALES_PARQUET_URL`)**: Optional HTTPS Parquet URL configured via environment variable or Streamlit Secrets (`30s` timeout + `PAR1` header/footer validation).
3. **Local Parquet (`data/processed/sales_clean.parquet`)**: Primary cloud & fast local source (`6.97 MiB`, `0.227s` load).
4. **Local CSV Fallback (`data/processed/sales_clean.csv`)**: Verified `92.82 MiB` CSV fallback.

- **Optional Power BI Build Kit**: [`powerbi/`](powerbi/) provides [`theme.json`](powerbi/theme.json), [`measures.dax`](powerbi/measures.dax), [`data_model.md`](powerbi/data_model.md), [`report_layout_spec.md`](powerbi/report_layout_spec.md), and Power Query M scripts ([`queries_oracle.pq`](powerbi/queries_oracle.pq), [`queries_csv_fallback.pq`](powerbi/queries_csv_fallback.pq)) as an optional supplement; a `.pbix` file has not been manually compiled and is **not** required for project submission.

---

## 14. Dataset Optimization (`CSV -> Parquet`)

Implemented in [`src/optimize_dataset.py`](src/optimize_dataset.py) and documented in [`docs/dataset_optimization_report.md`](docs/dataset_optimization_report.md):

| Metric | Original CSV (`sales_clean.csv`) | Optimized Parquet (`sales_clean.parquet`) | Result |
|---|---:|---:|---|
| File Size | `92.82 MiB` (`97,326,432` bytes) | **`6.97 MiB`** (`7,312,265` bytes) | **`92.49%` compression** (`~13.3x` smaller) |
| Row / Column Count | `534,129` rows / `26` cols | `534,129` rows / `26` cols | **100% preserved** |
| Cold Dashboard Load (19-col slice) | `1.300 s` | **`0.227 s`** | **~5.7x faster** |
| Dashboard Slice Memory (`deep=True`) | `129.90 MB` | **`62.93 MB`** | **51.6% less RAM** |
| Metric & Null Reconciliation | Baseline | Exact `Decimal` & KPI match | **PASS (`0` variance)** |

*(Safe lossless downcasting: `int32`/`int16`/`int8` for bounded integers, `datetime64` for timestamps, `category` for low-cardinality text, `string` preserved for alphanumeric IDs, and `float64` retained unchanged for `sales_amount`, `unit_price`, `discount`, and `profit`.)*

---

## 15. Key Business KPIs (`2010-12-01` to `2011-12-09`)

Source: [`reports/sql_outputs/kpi_summary.csv`](reports/sql_outputs/kpi_summary.csv), [`reports/cleaning_summary.json`](reports/cleaning_summary.json), [`reports/reconciliation_report.md`](reports/reconciliation_report.md).

| Metric | Verified Value |
|---|---:|
| Raw Records | `541,909` |
| Clean Records (`FACT_SALES` / Parquet) | `534,129` |
| Rejected Records (`DQ_REJECTS`) | `7,780` (`5,268` `DUP_EXACT`, `2,512` `BAD_AMOUNT`) |
| Total Net Sales | `9,748,131.07` |
| Total Orders | `23,796` |
| Units Sold | `5,296,860` |
| Average Order Value (AOV) | `409.65` |
| Identified Customers (`!= "UNKNOWN"`) | `4,371` |
| Return Lines (`is_return_flag = 1`) | `9,251` (`1.732%`) |
| Return Sales Value | `-893,979.73` |
| CSV-to-Oracle Reconciliation Variance | `0.00` (`0.000000%` — **PASS**) |

---

## 16. Business Insights

Full report: [`reports/business_insights.md`](reports/business_insights.md) · Traceability: [`reports/insights_traceability.md`](reports/insights_traceability.md).

1. **Q4 Acceleration (`Sep–Nov 2011`)**: Combined sales across `2011-09`–`2011-11` reached `3,543,110.71` (`36.35%` of total revenue), peaking in **`2011-11` (`1,456,145.80`, `3,210` orders)** vs lowest full month **`2011-04` (`492,367.84`, AOV `331.34`)**.
2. **Customer Spend Concentration**: Top quartile (`Q1`, `1,093` customers) generated `6,508,604.42` (`78.62%` of identified sales), while transactions lacking `CustomerID` (`UNKNOWN`, `132,565` clean rows) accounted for `15.08%` (`1,469,611.65`).
3. **UK Volume vs Export Basket Size**: `United Kingdom` contributed `84.21%` (`8,209,328.69`, AOV `383.18`), whereas `Europe` (`13.57%`, AOV `600.53`, led by `Netherlands` at `284,661.54`) and `Asia-Pacific` (`1.96%`, AOV `1,568.68`) recorded higher AOVs.
4. **Long-Tail SKU Distribution**: Top 10 SKUs represent `9.93%` (`968,109.68`) across `3,938` SKUs, with postage codes `DOT` (`206,245.48`, #1) and `POST` (`66,230.64`, #7) ranking alongside top physical SKU `22423` (`REGENCY CAKESTAND 3 TIER`, `164,459.49`).
5. **Return Impact**: Return lines account for `1.732%` of rows (`9,251`) but offset `8.40%` of positive gross sales (`-893,979.73` vs `10,642,110.80`).

---

## 17. Data Quality & Reconciliation

- **DQ Scorecard ([`reports/data_quality_report.md`](reports/data_quality_report.md))**: Completeness `96.85% -> 100.00%`, Uniqueness `99.03% -> 100.00%`, Validity `99.54% -> 100.00%`, Consistency `99.92% -> 100.00%`.
- **Row & Sales Bridges**: `541,909 raw = 534,129 clean + 7,780 rejected`; `9,747,747.93 raw = 9,748,131.07 clean + (-383.14) rejected + 0.00 adjustments`.
- **Cross-System Verification ([`reports/reconciliation_report.md`](reports/reconciliation_report.md) & [`docs/dashboard_validation.md`](docs/dashboard_validation.md))**: `31 PASS / 0 FAIL` across Clean CSV, Oracle `STG_SALES_RAW`, Oracle `FACT_SALES`, all `6` regions, and all `13` months (`24` optional Power BI checks remain `PENDING`).

---

## 18. Installation & Setup (Windows PowerShell)

```powershell
git clone https://github.com/AmarjeetKushwaha21/Sales-Performance-Dashboard.git
cd Sales-Performance-Dashboard

python -m venv .venv

# If script execution is restricted in PowerShell:
# Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\.venv\Scripts\Activate.ps1

python -m pip install --upgrade pip
pip install -r requirements.txt
pip install -r dashboard/requirements.txt
```

---

## 19. Environment Configuration

- **Local Streamlit Dashboard (Parquet Mode)**: Works immediately with `data/processed/sales_clean.parquet`—no `.env` or Docker setup required.
- **Optional Oracle Warehouse Mode**:
  1. Copy `.env.example` to `.env` (never commit `.env`):
     ```powershell
     Copy-Item .env.example .env
     ```
  2. Set `ORACLE_USER=SALES_DW`, `ORACLE_PASSWORD`, `ORACLE_SYSTEM_PASSWORD`, `ORACLE_HOST=localhost`, `ORACLE_PORT=1521`, `ORACLE_SERVICE=FREEPDB1`, and `ORACLE_DSN=localhost:1521/FREEPDB1`.
  3. Start Oracle in Docker (`docker compose up -d` and wait for `docker compose ps` -> `healthy`).
- **Optional Remote Parquet Override**: Set `SALES_PARQUET_URL` in `.env` or Streamlit Cloud Secrets to load Parquet from a signed HTTPS URL (Priority 2).

---

## 20. Running the Project

```powershell
# Launch the primary interactive Streamlit Web Dashboard (local Parquet / Oracle)
.\.venv\Scripts\python.exe -m streamlit run dashboard/app.py
```

Full ETL, Oracle Warehouse, SQL Analytics, Optimization, and Reconciliation CLI commands:

```powershell
# 1. Profile raw CSV (requires data/raw/data.csv)
.\.venv\Scripts\python.exe -m src.pipeline --stage profile

# 2. Clean raw CSV and generate rejects + cleaning summary
.\.venv\Scripts\python.exe -m src.pipeline --stage clean

# 3. Generate Data Quality report and PNG figures
.\.venv\Scripts\python.exe -m src.profiling --report

# 4. Initialize Oracle user & star-schema tables (first run)
.\.venv\Scripts\python.exe -m src.oracle_loader --init-user --ddl

# 5. Load clean CSV, dimensions, fact table, and rejects into Oracle
.\.venv\Scripts\python.exe -m src.pipeline --stage load

# 6. Create 7 SQL views, run 13 analysis queries, and export reports/sql_outputs/*.csv
.\.venv\Scripts\python.exe -m src.sql_analysis

# 7. Run cross-system reconciliation (exits non-zero on FAIL)
.\.venv\Scripts\python.exe -m src.pipeline --stage recon

# 8. Export optimized Snappy Parquet & verify CSV metric parity
.\.venv\Scripts\python.exe -m src.optimize_dataset
```

*(GNU `make` targets in [`Makefile`](Makefile): `setup`, `profile`, `clean`, `ddl`, `load`, `recon`, `dashboard`, `test`, `lint`, `all`.)*

---

## 21. Testing & Linting

```powershell
# Unit, cleaning, SQL-parity, Parquet, and Streamlit AppTest suite (47 tests, no Oracle needed)
.\.venv\Scripts\python.exe -m pytest -m "not integration" -v

# Ruff linter across the repository
.\.venv\Scripts\python.exe -m ruff check .

# Live Oracle integration tests (3 tests; requires running Docker Oracle container)
.\.venv\Scripts\python.exe -m pytest -m integration -v
```

Latest verified offline run: **`47 passed, 3 deselected`** (`All checks passed!` under Ruff; GitHub Actions CI validated via [`.github/workflows/ci.yml`](.github/workflows/ci.yml)).

---

## 22. Project Limitations

- **No Profit or Cost Data**: `profit` is `NULL` across all rows; profitability and margin analysis cannot be performed.
- **Missing Customer Identifiers**: `135,080` raw rows (`132,565` clean rows, `15.08%` of net sales) lack `CustomerID` and are attributed to `"UNKNOWN"` (excluded from unique customer count `4,371` and spend quartiles).
- **Placeholder Taxonomy & Sub-Country Fields**: `category` (`General Retail`), `sub_category` (`Unspecified`), and `segment` (`Unknown`) are single default placeholders; `state`, `city`, and `postal_code` are `NULL`.
- **Truncated Reporting Window**: Covers `2010-12-01` through `2011-12-09` (`9` days in Dec 2011), blocking full-year YoY comparisons.
- **Neutral Currency Formatting**: The source dataset does not specify currency; values are formatted neutrally without `INR` or `USD` symbols.
- **Optional Power BI Supplement**: Power BI build kit artifacts exist in `powerbi/`, while `.pbix` manual assembly is optional and not included.

---

## 23. Future Improvements

- Enrich dataset with SKU unit costs, product categories, and B2B/B2C customer segments for margin and mix modeling.
- Capture checkout customer identifiers and postal/city metadata upstream to close anonymous attribution gaps.
- Add multi-year transaction history and automated RFM churn scoring.

---

## 24. Author & Contact

- **Developer:** Amarjeet Kushwaha
- **Institution:** ABES Engineering College, Ghaziabad
- **Program:** B.Tech – Computer Science & Engineering
- **GitHub:** [github.com/AmarjeetKushwaha21](https://github.com/AmarjeetKushwaha21)
- **LinkedIn:** [linkedin.com/in/amarjeet-kushwaha-2627a7397](https://www.linkedin.com/in/amarjeet-kushwaha-2627a7397/)

---

## 25. License & Contributions

- Licensed under the **MIT License** — see [`LICENSE`](LICENSE).
- Contribution guidelines and code standards — see [`CONTRIBUTING.md`](CONTRIBUTING.md).
