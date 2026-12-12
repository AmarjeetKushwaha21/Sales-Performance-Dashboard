# Dataset Optimization & Streamlit Cloud Deployment Report

**Project:** Sales Performance & Business Intelligence Dashboard (`hcl_project`)  
**Optimization Module:** [`src/optimize_dataset.py`](../src/optimize_dataset.py)  
**Verified Loader:** [`dashboard/data_loader.py`](../dashboard/data_loader.py)

---

## 1. Executive Summary & Compression Results

| Metric | Result |
|---|---|
| **Original CSV Size** (`data/processed/sales_clean.csv`) | `97,326,432` bytes (`92.82 MiB`) |
| **New Parquet Size** (`data/processed/sales_clean.parquet`) | `7,312,265` bytes (`6.97 MiB`) |
| **Space Saved** | `90,014,167` bytes (`85.84 MiB`) |
| **Compression Percentage** `((CSV - Parquet) / CSV) * 100` | **`92.49%`** (`~13.3x` smaller) |
| **Original CSV Rows / Columns** | `534,129` rows / `26` columns |
| **Parquet Rows / Columns** | `534,129` rows / `26` columns |
| **Original CSV Unchanged?** | **YES** (`sales_clean.csv` untouched) |
| **Reconciliation Status** | **PASS** (`0` variance across all metrics, nulls & precision) |

---

## 2. Lossless Data Type Optimization & Schema Comparison

Every column in `data/processed/sales_clean.csv` was retained (`26 / 26` columns) using Snappy compression and PyArrow `26.0.1` dictionary encoding:

| Column(s) | Original CSV Dtype | Optimized Parquet Dtype | Safety Justification |
|---|---|---|---|
| `order_id`, `product_id`, `product_name`, `customer_id`, `customer_name`, `state`, `city`, `postal_code` | `string` / `float64` (null cols) | `string` (`pa.string()`) | Preserves alphanumeric IDs (`85123A`, `DOT`, `UNKNOWN`, leading zeros) and all-null columns losslessly |
| `order_date` | `str` (`%Y-%m-%d %H:%M:%S`) | `datetime64[ns]` (`timestamp[ns]`) | 100% lossless round-trip exact to the second across all `534,129` rows |
| `source_row_id` (`1`..`541,909`), `quantity` (`-80,995`..`80,995`) | `int64` | `int32` | Proven strict integer bounds within signed 32-bit range; preserves negative return quantities |
| `order_line_no` (`1`..`1,114`), `year` (`2010`..`2011`) | `int64` | `int16` | Proven strict integer bounds within signed 16-bit range |
| `month` (`1`..`12`), `is_return_flag` (`0`/`1`), `is_outlier_flag` (`0`/`1`) | `int64` | `int8` | Bounded integers within `[-128, 127]` |
| `unit_price`, `discount`, `sales_amount`, `profit` | `float64` | **`float64` (unchanged)** | Retained `float64` to guarantee zero IEEE-754 rounding drift on unit prices (`0.001`..`38,970`) and line sales (`-168,469.60`..`168,469.60`) |
| `year_month` (`13`), `category` (`1`), `sub_category` (`1`), `segment` (`1`), `region` (`6`), `country` (`38`) | `str` | `category` (dictionary-encoded) | Low-cardinality text labels compressed losslessly; `observed=True` enforced in all `groupby` calls |

- **Full-26-Column DataFrame Memory**: `171.29 MB` (raw CSV read) -> `85.85 MB` (optimized DataFrame before Parquet export).

---

## 3. CSV ↔ Parquet Metric Reconciliation (`PASS`)

Executed via `.\.venv\Scripts\python.exe -m src.optimize_dataset` (`validate_csv_vs_parquet`) and [`tests/test_dashboard.py`](../tests/test_dashboard.py):

| Metric | Baseline / CSV Value | Parquet Value | Status |
|---|---:|---:|---|
| Raw Records (`baseline.json`) | `541,909` | — | Reference Baseline |
| Clean Records | `534,129` | `534,129` | **PASS** |
| Rejected Records (`rejects.csv`) | `7,780` (`-383.14` sales) | — | Reference Baseline |
| Total Net Sales | `9,748,131.07` | `9,748,131.07` (`Decimal` exact) | **PASS** |
| Total Distinct Orders | `23,796` | `23,796` | **PASS** |
| Units Sold | `5,296,860` | `5,296,860` | **PASS** |
| Average Order Value (AOV) | `409.65` | `409.65` | **PASS** |
| Unique Identified Customers (`!= "UNKNOWN"`) | `4,371` | `4,371` | **PASS** |
| Return Lines (`is_return_flag = 1`) | `9,251` (`1.732%`) | `9,251` (`1.732%`) | **PASS** |
| Return Sales Amount | `-893,979.73` | `-893,979.73` | **PASS** |
| Monthly Sales (`13` months, `2010-12`..`2011-12`) | Exact match | Exact match | **PASS** |
| Regional Sales (`6` macro-regions) | Exact match | Exact match | **PASS** |
| Top 10 Products (Sales & Units) | Exact SKU order | Exact SKU order | **PASS** |
| Order Date Range | `2010-12-01` to `2011-12-09` | `2010-12-01` to `2011-12-09` | **PASS** |
| Per-Column Null Counts (`26 / 26` columns) | Exact match (`534,129` nulls on 5 empty cols; `0` elsewhere) | Exact match | **PASS** |

---

## 4. Measured Performance Comparison (Dashboard Load Slice)

Measured directly on this workstation across all `534,129` rows (`dashboard.data_loader.load_sales_dataset.__wrapped__` using the 19 dashboard columns):

| Operation | Local CSV (`sales_clean.csv`) | Local Parquet (`sales_clean.parquet`) | Improvement |
|---|---:|---:|---|
| Cold Data Load + Schema Validation | `1.300 s` | **`0.227 s`** | **~5.7x faster** |
| In-Memory RAM (`memory_usage(deep=True)`) | `129.90 MB` | **`62.93 MB`** | **51.6% less RAM** |
| All Core Dashboard Aggregations Combined | — | `0.801 s` | Sub-second analytics |

---

## 5. Four-Tier Dashboard Data Loader Priority

[`dashboard/data_loader.py`](../dashboard/data_loader.py) resolves data sources in strict priority order, caching the loaded DataFrame via `@st.cache_data(ttl=3600)` and displaying the active source badge without ever exposing `.env` credentials or query-string tokens:

1. **Oracle Database (`VW_SALES_DETAIL`)**: Used when `ORACLE_PASSWORD` is configured in `.env` and Oracle is reachable.
2. **Remote Parquet (`SALES_PARQUET_URL`)**: Used when `SALES_PARQUET_URL` is configured via environment variable or Streamlit Secrets (`[data].parquet_url` or top-level `SALES_PARQUET_URL`). Enforces `http`/`https` scheme validation, `30s` timeout, HTTP status checks, non-empty payload validation, and `PAR1` Parquet header/footer validation before falling back cleanly on error.
3. **Local Parquet (`data/processed/sales_clean.parquet`)**: Fast local Snappy Parquet file generated by `src/optimize_dataset.py`.
4. **Local CSV Fallback (`data/processed/sales_clean.csv`)**: Verified cleaned CSV fallback.

---

## 6. Streamlit Community Cloud Deployment Guide

1. **Parquet Tracked for Direct Deployment (`6.97 MB`)**:
   - [`.gitignore`](../.gitignore) excludes `data/raw/*`, `data/quarantine/*`, `data/processed/*` CSVs, and `*.parquet` **except** `!data/processed/sales_clean.parquet` (`6.97 MB`, verified zero direct PII).
   - When Oracle and `SALES_PARQUET_URL` are not configured, Streamlit Cloud automatically loads `data/processed/sales_clean.parquet` via Priority 3 (`Local Parquet`) using OS-independent relative paths (`dashboard/config.py` + `src/utils.py`).
2. **Deploy on Streamlit Community Cloud**:
   - **Repository**: `AmarjeetKushwaha21/Sales-Performance-Dashboard`
   - **Branch**: `main`
   - **Main file path**: `dashboard/app.py`
   - **Dependencies**: Both root [`requirements.txt`](../requirements.txt) and [`dashboard/requirements.txt`](../dashboard/requirements.txt) include `streamlit`, `plotly`, `pandas`, `numpy`, `pyarrow`, and `requests`.
3. *(Optional)* **Override with External Hosting**:
   - If you prefer external object storage later, set `SALES_PARQUET_URL = "https://<your-host>/sales_clean.parquet"` in Streamlit Cloud Secrets; the loader will use Priority 2 (`Remote Parquet`) automatically.

---

## 7. Remaining Limitations

- **External Hosting Step**: You must upload `data/processed/sales_clean.parquet` (`6.97 MB`) to your own cloud storage / signed HTTPS endpoint and add `SALES_PARQUET_URL` in Streamlit Cloud Secrets before public cloud launch.
- **Unchanged Analytical Boundaries**: `profit` remains `NULL`, `category` / `sub_category` / `segment` remain source placeholders, and `2011-12` ends on `2011-12-09`.
