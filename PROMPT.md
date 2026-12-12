# PROMPT.md — Sales Performance Dashboard (Retail & E-commerce)

> Give this whole file to Antigravity (or any coding agent). Work **phase by phase**.
> At the end of every phase: run the checks, write a short summary to `docs/phase_log.md`, then **STOP and wait for me to say "continue"**.

---

## 0. Role and Mission

You are a senior data engineer / analytics engineer. Build an end-to-end **Sales Performance Dashboard** project for **retail and e-commerce** with this pipeline:

```
Kaggle CSV  ->  Python (pandas) cleaning  ->  Oracle DB (star schema, SQL, views)  ->  Power BI dashboard
                       |                              |                                     |
                 quarantine + DQ report         reconciliation SQL               reconciliation page
```

The three systems (CSV, Oracle, Power BI) must **reconcile on row counts and total sales**.

## 1. Non-Negotiable Rules

1. **Never fabricate numbers.** Every figure in the insights summary, DQ report and README must be produced by code/SQL you actually ran. Save outputs to `reports/`.
2. **Never silently drop data.** Every removed or altered row goes to `data/quarantine/` with a `reject_reason` code.
3. **Everything is reproducible**: one command per stage, config-driven (`config/config.yaml`), no hard-coded absolute paths, no secrets in Git (use `.env`, ship `.env.example`).
4. **Be honest about limits.** You cannot create a `.pbix` file or run Power BI Desktop. Produce everything needed to build it (data model, DAX, layout spec, checklist) and list it under *Manual Tasks* in README. Do not pretend a `.pbix` exists.
5. If the dataset schema differs from my assumptions, **adapt via `config/column_mapping.yaml`** and document the change. Do not edit code to fit one dataset.
6. Ask me only when blocked. Otherwise state your assumption in `docs/assumptions.md` and proceed.
7. Add tests (pytest) for cleaning rules and reconciliation logic.

## 2. Project Requirements (from the brief)

| Item | Requirement |
|---|---|
| Domain | Retail and e-commerce |
| Skills to demonstrate | pandas cleaning; Oracle tables, joins, GROUP BY, window functions; Power BI KPI cards, trend and regional charts |
| Data | Kaggle retail sales CSV; **reconcile row counts and total sales across CSV, Oracle and Power BI** |
| Known challenges | null/duplicate rows, negative amounts, date-format errors, region slicer |
| Acceptance | Top 10 products and monthly trend correct; total sales matches source within **0.1%**; **>= 5 KPIs** and **>= 3 slicers** |
| Deliverables | Problem statement + KPI definitions; ER/star-schema diagram; Python cleaning script/notebook; Oracle SQL scripts (DDL, load, queries, views); Power BI dashboard (.pbix) with slicers and drill-down; data-quality report; insights summary; README; GitHub repository |

## 3. Target Architecture

### 3.1 Tech stack
- Python 3.11+, pandas, numpy, pyyaml, python-dotenv, **python-oracledb** (thin mode, no Oracle client needed), SQLAlchemy (optional), pytest, matplotlib (for report charts), `ydata-profiling` optional.
- Oracle Database **Free 23ai** or **XE 21c** via Docker (`docker-compose.yml`). Provide fallback notes for an existing local Oracle install.
- Power BI Desktop (Windows) for the final dashboard.
- Git + GitHub; GitHub Actions for lint + tests (no DB needed in CI; mark Oracle tests as integration).

### 3.2 Layers
| Layer | Location | Purpose |
|---|---|---|
| Raw | `data/raw/` | Untouched Kaggle CSV (gitignored if large; keep a 1k-row sample in `data/sample/`) |
| Staging | Oracle `STG_SALES_RAW` | Cleaned flat file loaded as-is, plus lineage columns |
| Warehouse | Oracle star schema | `DIM_DATE`, `DIM_PRODUCT`, `DIM_CUSTOMER`, `DIM_REGION`, `FACT_SALES` |
| Presentation | Oracle views `VW_*` | KPI and chart-ready views consumed by Power BI |
| Quarantine | `data/quarantine/` + Oracle `DQ_REJECTS` | Rejected rows with reasons |
| Audit | Oracle `ETL_RUN_LOG`, `RECON_RESULT` | Run metadata and reconciliation results |

### 3.3 Star schema (adjust names to the real dataset)
- `FACT_SALES` (grain: **one order line**): `sales_key (PK)`, `order_id`, `order_line_no`, `date_key (FK)`, `product_key (FK)`, `customer_key (FK)`, `region_key (FK)`, `quantity`, `unit_price`, `discount`, `sales_amount`, `profit` (if available), `is_return_flag`, `source_row_id`, `load_batch_id`
- `DIM_DATE`: `date_key (YYYYMMDD)`, `full_date`, `year`, `quarter`, `month_no`, `month_name`, `year_month`, `week_of_year`, `day_of_week`, `is_weekend`
- `DIM_PRODUCT`: `product_key`, `product_id`, `product_name`, `category`, `sub_category`
- `DIM_CUSTOMER`: `customer_key`, `customer_id`, `customer_name`, `segment`
- `DIM_REGION`: `region_key`, `region`, `country`, `state`, `city`, `postal_code`
- Constraints: PKs, FKs, NOT NULL, CHECK (`quantity > 0`, `sales_amount >= 0` unless return flag), indexes on all FKs.
- Produce the diagram as **Mermaid** (`docs/erd.md`) **and** export PNG (`docs/erd.png`) if tooling allows.

## 4. Repository Layout (create exactly this)

```
sales-performance-dashboard/
├── README.md
├── PROMPT.md
├── .env.example
├── .gitignore
├── requirements.txt
├── Makefile                      # make setup | clean | load | recon | test | all
├── docker-compose.yml            # Oracle container
├── config/
│   ├── config.yaml               # paths, thresholds, date formats, region rules
│   └── column_mapping.yaml       # raw column -> standard column
├── data/
│   ├── raw/        (gitignored)
│   ├── interim/
│   ├── processed/  sales_clean.csv
│   ├── quarantine/ rejects.csv
│   └── sample/
├── src/
│   ├── profiling.py
│   ├── cleaning.py
│   ├── pipeline.py               # CLI entry: python -m src.pipeline --stage clean
│   ├── oracle_loader.py
│   ├── reconcile.py
│   └── utils.py
├── notebooks/
│   ├── 01_profiling.ipynb
│   └── 02_cleaning.ipynb
├── sql/
│   ├── 00_user_and_grants.sql
│   ├── 01_ddl_staging.sql
│   ├── 02_ddl_star_schema.sql
│   ├── 03_load_dimensions.sql
│   ├── 04_load_fact.sql
│   ├── 05_analysis_queries.sql   # joins, GROUP BY, window functions
│   ├── 06_views.sql
│   ├── 07_reconciliation.sql
│   └── 99_drop_all.sql
├── powerbi/
│   ├── README_powerbi.md         # step-by-step build guide
│   ├── data_model.md
│   ├── measures.dax
│   ├── report_layout_spec.md
│   ├── theme.json
│   └── (SalesPerformance.pbix)   # built manually by me
├── reports/
│   ├── data_quality_report.md
│   ├── reconciliation_report.md
│   ├── insights_summary.md
│   └── figures/
├── docs/
│   ├── problem_statement.md
│   ├── kpi_definitions.md
│   ├── architecture.md
│   ├── erd.md
│   ├── assumptions.md
│   ├── data_dictionary.md
│   └── phase_log.md
├── tests/
│   ├── test_cleaning.py
│   └── test_reconcile.py
└── .github/workflows/ci.yml
```

---

## PHASE 1 — Scaffolding, Problem Statement, KPI Definitions

**Do**
1. Create the repo layout above, `requirements.txt`, `.gitignore`, `.env.example`, `Makefile`, `config/*.yaml` skeletons, empty module stubs.
2. Write `docs/problem_statement.md`: business context, stakeholders (sales head, regional managers, category managers), questions the dashboard answers, scope/out-of-scope.
3. Write `docs/kpi_definitions.md` with **at least 8 KPIs** (we need >= 5 on the dashboard). Each needs: name, business meaning, exact formula, grain, source table/column, DAX name, SQL view. Suggested set:
   - Total Sales
   - Total Orders (distinct `order_id`)
   - Units Sold
   - Average Order Value = Total Sales / Total Orders
   - Unique Customers
   - Sales MoM Growth %
   - Top-Region Share % (or Sales by Region %)
   - Return/Cancellation Rate % (if returns exist) or Profit Margin % (if profit exists)
4. Write `docs/architecture.md` with a Mermaid pipeline diagram and the layer table from section 3.2.

**Gate:** all files exist; KPI formulas unambiguous; `make setup` works. Log in `phase_log.md`. **STOP.**

---

## PHASE 2 — Data Acquisition and Profiling

**Do**
1. Document in README how to download the Kaggle dataset (manual or via `kaggle` CLI with `KAGGLE_USERNAME/KEY`). Do not commit the raw file if > 50 MB.
2. If the dataset is not present, **stop and ask me to place it in `data/raw/`**. Do not invent data. (You may generate a synthetic 1k-row sample into `data/sample/` *only* for tests and label it SYNTHETIC.)
3. `src/profiling.py` + `notebooks/01_profiling.ipynb`: row count, columns/dtypes, null % per column, duplicate count (full-row and on business key), numeric ranges, negative counts, date parse failure counts per format, distinct values of region/category, top/bottom values.
4. Save `reports/profiling_raw.json` and `reports/profiling_raw.md`.
5. Create `column_mapping.yaml` and `docs/data_dictionary.md` from what you actually find.
6. Record **baseline numbers** in `reports/baseline.json`: raw row count, raw total sales (sum of sales column as-is). These are the "source" truth for reconciliation.

**Gate:** baseline numbers saved; mapping file complete. **STOP.**

---

## PHASE 3 — Cleaning Pipeline (pandas)

Implement `src/cleaning.py` as small, testable functions, each returning `(clean_df, rejected_df)` and logging counts. Apply in this order:

1. **Standardize columns** (snake_case, mapping, trim whitespace, consistent casing for region/category).
2. **Dates**: try configured formats in order; handle mixed `dd/mm/yyyy` vs `mm/dd/yyyy` explicitly (config flag `dayfirst`); reject unparseable and out-of-range (future or < dataset min) dates with codes `BAD_DATE`, `FUTURE_DATE`.
3. **Nulls**: critical fields (order id, date, product, region, sales, quantity) -> reject `NULL_CRITICAL`. Non-critical -> impute only if rule is documented in config (e.g., `"Unknown"` for segment); log it.
4. **Duplicates**: exact duplicates -> keep first, reject rest `DUP_EXACT`. Business-key duplicates with conflicting values -> keep latest/most complete, reject others `DUP_KEY`.
5. **Negative / invalid amounts**: decide via config `negative_amount_policy`:
   - `flag_as_return` (default if the data has a returns/cancel indicator or credit-note id): keep, set `is_return_flag = 1`.
   - `reject`: quarantine `NEG_AMOUNT`.
   Also reject `quantity <= 0` (unless return) and non-numeric amounts `BAD_AMOUNT`. Optional outlier flag (IQR / z-score) as *flag only*, not reject.
6. **Derived columns**: `sales_amount = quantity * unit_price * (1 - discount)` only if not already present; add `year`, `month`, `year_month`; verify recomputed vs given amount and report mismatches.
7. **Region normalization**: fix typos/case, map to a canonical list in config; unknown region -> `Unknown` + logged.
8. Write `data/processed/sales_clean.csv`, `data/quarantine/rejects.csv`, `reports/cleaning_summary.json` (rows in, rows out, rows rejected per reason, sales in/out per reason).

**Bridge identity (must hold, assert in code):**
`raw_row_count = clean_row_count + rejected_row_count`
`raw_total_sales = clean_total_sales + rejected_total_sales + adjustments` (adjustments = documented amount recomputations, ideally 0)

Provide both a script (`python -m src.pipeline --stage clean`) and `notebooks/02_cleaning.ipynb` that calls the same functions.

**Tests** (`tests/test_cleaning.py`): one test per rule with tiny hand-made frames; bridge identity test; idempotency test (running twice gives identical output).

**Gate:** tests pass; bridge identity holds. **STOP.**

---

## PHASE 4 — Data Quality Report

Generate `reports/data_quality_report.md` **from code** (`src/profiling.py --report`), containing:
- Before vs after table: rows, nulls %, duplicates, negatives, bad dates, distinct regions.
- Rejects by reason (count and sales value), with 5 example rows each (mask personal data).
- Rules applied and the config values used.
- Residual risks and assumptions.
- 3-4 charts in `reports/figures/` (null % by column, rejects by reason, sales before/after).
- A **DQ scorecard**: completeness, uniqueness, validity, consistency (%).

**Gate:** report renders, numbers match `cleaning_summary.json`. **STOP.**

---

## PHASE 5 — Oracle Environment and Data Model

**Do**
1. `docker-compose.yml` for Oracle Free/XE with a persistent volume, `ORACLE_PASSWORD` from `.env`, healthcheck, and port 1521. Document connect string (`localhost:1521/FREEPDB1` or `XEPDB1`).
2. `sql/00_user_and_grants.sql`: create schema user `SALES_DW` with quota and grants (run as SYSTEM).
3. `sql/01_ddl_staging.sql`: `STG_SALES_RAW` (all columns mapping the clean CSV, plus `load_batch_id`, `loaded_at`), `DQ_REJECTS`, `ETL_RUN_LOG`, `RECON_RESULT`.
4. `sql/02_ddl_star_schema.sql`: dimensions, fact, sequences/identity columns, PK/FK/CHECK/indexes, comments on tables and columns. Idempotent (drop-if-exists block in `99_drop_all.sql`).
5. `docs/erd.md` (Mermaid) and PNG.

**Gate:** all DDL runs cleanly on a fresh container (document the exact commands). **STOP.**

---

## PHASE 6 — Load into Oracle

**Do**
1. `src/oracle_loader.py`: connect with python-oracledb using `.env`; bulk insert with `executemany` in batches (config size), `batch_errors=True`; write each run to `ETL_RUN_LOG` (batch id, start/end, rows read/loaded/failed).
2. Load order: truncate staging -> load `STG_SALES_RAW` -> `03_load_dimensions.sql` (INSERT ... SELECT DISTINCT, surrogate keys, `DIM_DATE` generated from min to max date) -> `04_load_fact.sql` (joins to dims).
3. Load rejects into `DQ_REJECTS`.
4. Re-runnable (idempotent): second run does not duplicate rows.
5. Command: `python -m src.pipeline --stage load`.

**Gate:** row counts after load: `STG = clean_row_count`, `FACT = clean_row_count`, no orphan FKs (assert with SQL). **STOP.**

---

## PHASE 7 — SQL Analysis, Views, Window Functions

In `sql/05_analysis_queries.sql` write commented queries demonstrating each skill:
- **Joins**: fact + all dims, including a LEFT JOIN anti-check for orphans.
- **GROUP BY / HAVING / ROLLUP**: sales by year-month, by region, by category/sub-category, with `ROLLUP`.
- **Top 10 products** by sales (and by units) using `RANK()` / `DENSE_RANK()` and `FETCH FIRST 10 ROWS ONLY`.
- **Monthly trend**: `LAG()` for MoM change %, `SUM() OVER (ORDER BY ...)` running total, 3-month moving average.
- **Regional ranking**: `RANK() OVER (PARTITION BY year ORDER BY sales DESC)`.
- **Customer analysis**: `NTILE(4)` quartiles, `ROW_NUMBER()` latest order per customer, first-order-date cohort.
- **Contribution %**: `RATIO_TO_REPORT()` or `SUM() OVER ()`.

In `sql/06_views.sql` create views Power BI will use (no business logic should live only in Power BI that is also in a KPI definition):
`VW_SALES_DETAIL`, `VW_KPI_SUMMARY`, `VW_MONTHLY_TREND`, `VW_TOP_PRODUCTS`, `VW_REGION_PERFORMANCE`, `VW_CATEGORY_PERFORMANCE`, `VW_CUSTOMER_SEGMENTS`.

Save query result snapshots (CSV) to `reports/sql_outputs/`.

**Gate:** every query runs; Top 10 and monthly trend verified against a pandas calculation on `sales_clean.csv` (write a test comparing both). **STOP.**

---

## PHASE 8 — Reconciliation (CSV <-> Oracle <-> Power BI)

1. `sql/07_reconciliation.sql` + `src/reconcile.py` compute, for each of the three stages, **row count, total sales, total quantity, distinct orders, min/max date**:
   - Stage A: raw CSV (baseline.json)
   - Stage B: clean CSV
   - Stage C: Oracle `STG` and `FACT_SALES`
   - Stage D: Power BI (values I paste into `reports/powerbi_values.json` — provide the template and the exact DAX measures to read them)
2. Rules:
   - Raw -> Clean + Rejects: exact bridge (section Phase 3).
   - Clean CSV vs Oracle vs Power BI: **row counts identical; total sales difference <= 0.1%** (target is exactly 0; use `Decimal` or `NUMBER(18,2)` to avoid float drift).
   - Also reconcile **by region and by month** (every bucket within 0.1%).
3. Output `reports/reconciliation_report.md` with PASS/FAIL per check, difference amount and %, and write results to Oracle `RECON_RESULT`.
4. `reconcile.py` exits non-zero on FAIL.

**Gate:** all checks PASS (Power BI stage may show PENDING until I fill the values). **STOP.**

---

## PHASE 9 — Power BI Build Kit

You cannot produce the `.pbix`. Produce a kit so I can build it in about 1-2 hours:

1. `powerbi/README_powerbi.md`: install Power BI Desktop, connect to Oracle (**Get Data -> Oracle database**; mention Oracle client/ODAC requirement and the connection string), choose **Import** mode, load the `VW_*` views, set data types, relationships (star schema, single-direction), mark `DIM_DATE` as date table, hide FK columns.
2. `powerbi/data_model.md`: tables, relationships, cardinality, hierarchies (Date: Year>Quarter>Month; Geography: Region>State>City; Product: Category>Sub-category>Product).
3. `powerbi/measures.dax`: all KPI measures with display folders, e.g. `Total Sales`, `Total Orders`, `Units Sold`, `Avg Order Value`, `Unique Customers`, `Sales LY`, `Sales MoM %`, `Region Share %`, `Return Rate %`, `Row Count (Recon)`, `Total Sales (Recon)`. Use `DIVIDE`, time-intelligence functions, and `ALLSELECTED` where appropriate.
4. `powerbi/report_layout_spec.md` — pages:
   - **Page 1 Executive Overview**: 5-6 KPI cards, monthly trend line (with MoM%), sales by region (map or filled map + bar), top 10 products bar.
   - **Page 2 Regional & Category**: region matrix with drill-down (Region>State>City), category treemap/stacked bar, drill-through to detail.
   - **Page 3 Product & Customer**: top/bottom products, customer segment donut, quartile table.
   - **Page 4 Data Quality & Reconciliation**: row counts and total sales across CSV/Oracle/Power BI, rejects by reason.
   - **Slicers (>= 3, synced across pages)**: Region, Year/Month (date), Category; optional Segment.
   - Drill-down on trend (Year>Quarter>Month) and region hierarchy; tooltips page; bookmarks to reset filters.
5. `powerbi/theme.json`: accessible color palette (colorblind-safe), fonts.
6. A **build checklist** with checkboxes and a **screenshot checklist** (what to capture for README).

**Gate:** kit complete and internally consistent (every measure referenced in the layout exists in `measures.dax`; every KPI in `kpi_definitions.md` has a DAX measure and SQL view). **STOP.**

---

## PHASE 10 — Insights Summary

Write `reports/insights_summary.md` **only from real query outputs**:
- Headline: total sales, orders, AOV, period covered.
- Top 10 products and their share of sales (concentration / Pareto).
- Monthly trend: peaks, troughs, seasonality, growth.
- Regional performance: best/worst, share, gap analysis.
- Category/segment insights; return/cancellation observations if any.
- 5 actionable recommendations tied to numbers, plus caveats from data quality (what was rejected and its impact).
Each statement must cite its source (query name / file).

**Gate:** every number traceable. **STOP.**

---

## PHASE 11 — Documentation, CI and GitHub

1. Finalize `README.md` (use the template I supplied; fill in real numbers, screenshots paths, commands that actually work).
2. `.github/workflows/ci.yml`: install deps, run ruff/flake8 and `pytest -m "not integration"`.
3. Add `LICENSE` (MIT), `CONTRIBUTING.md` optional, issue labels not needed.
4. Prepare Git: `git init`, sensible commits per phase (conventional commits), tag `v1.0.0`. Provide the exact `git remote add` / `git push` commands but **do not push** (I will).
5. Make sure no secrets, no large raw data, and no `.env` are tracked.

**Gate:** clean clone test: follow README from scratch in a new folder and confirm commands work (note any manual step). **STOP.**

---

## PHASE 12 — Final QA Against Acceptance Criteria

Produce `docs/acceptance_checklist.md` with evidence links:

| Criterion | Evidence | Status |
|---|---|---|
| Top 10 products correct | SQL output vs pandas test | |
| Monthly trend correct | SQL output vs pandas test | |
| Total sales within 0.1% of source | reconciliation_report.md | |
| >= 5 KPIs | kpi_definitions.md + Power BI page 1 | |
| >= 3 slicers | report_layout_spec.md + screenshot | |
| Drill-down works | screenshot | |
| Row counts reconcile (CSV/Oracle/Power BI) | reconciliation_report.md | |
| Problem statement and KPI defs | docs/ | |
| ER/star schema diagram | docs/erd.* | |
| Python cleaning script/notebook | src/, notebooks/ | |
| Oracle SQL (DDL, load, queries, views) | sql/ | |
| Power BI .pbix | **manual** | |
| Data-quality report | reports/ | |
| Insights summary | reports/ | |
| README + GitHub repo | root | |

Mark anything depending on me as **BLOCKED-MANUAL** and list exactly what I must do.

---

## 5. Manual Tasks (things the agent cannot do — surface these to me clearly)

1. Download the Kaggle dataset into `data/raw/` (and tell the agent the file name).
2. Install Docker Desktop (or provide an existing Oracle instance) and set passwords in `.env`.
3. Install Power BI Desktop (Windows) and Oracle client/ODAC if Get Data -> Oracle fails.
4. Build the `.pbix` following `powerbi/`, save as `powerbi/SalesPerformance.pbix`.
5. Paste Power BI measure values into `reports/powerbi_values.json` and re-run reconciliation.
6. Capture screenshots into `docs/images/`.
7. Create the GitHub repo and push.

## 6. Definition of Done

All phases passed their gates; acceptance checklist fully green except items explicitly marked manual; `make all` runs clean -> load -> recon -> test on a fresh machine with only the documented manual steps.
