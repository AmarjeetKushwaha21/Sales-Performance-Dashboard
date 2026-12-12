# Web Dashboard Architecture & User Guide

**Application Entrypoint:** [`dashboard/app.py`](../dashboard/app.py)  
**Primary Run Command:** `.\.venv\Scripts\python.exe -m streamlit run dashboard/app.py`

---

## 1. Architecture & Data Flow

1. **Configuration ([`dashboard/config.py`](../dashboard/config.py))**:
   - Reads dataset and report locations dynamically from [`config/config.yaml`](../config/config.yaml) using [`src/utils.py`](../src/utils.py).
   - Enforces canonical column contracts (`SALES_REQUIRED_COLUMNS`, `REJECTS_REQUIRED_COLUMNS`) and enterprise UI tokens (`#F5F7FB` canvas, `#142D4E` sidebar, `#2878B5` primary blue, `#20A39E` secondary teal, `#FFFFFF` cards).
2. **Cached Multi-Tier Data Ingestion ([`dashboard/data_loader.py`](../dashboard/data_loader.py))**:
   - Uses `@st.cache_data(show_spinner=False, ttl=3600)` so `534,129` rows are loaded and normalized once rather than re-read or re-downloaded on widget changes.
   - Enforces strict 4-tier priority: (1) Oracle `VW_SALES_DETAIL` when reachable, (2) Remote Parquet (`SALES_PARQUET_URL` via env or Streamlit Secrets with timeout & `PAR1` header validation), (3) Local Snappy Parquet (`data/processed/sales_clean.parquet`, `6.97 MB`, `0.227s` load), and (4) Local CSV fallback (`data/processed/sales_clean.csv`).
   - Normalizes Oracle column names (`full_date` -> `order_date`, `month_no` -> `month`) and preserves categorical efficiency across Parquet/CSV backends.
   - Sanitizes all exceptions so `.env` credentials, DSNs, or secret URL query tokens never appear in error banners or UI source badges.
3. **Deterministic & Zero-Copy Calculations ([`dashboard/calculations.py`](../dashboard/calculations.py))**:
   - Pure `pandas` / `Decimal` functions implementing exact definitions from [`docs/kpi_definitions.md`](kpi_definitions.md) with safe zero-denominator and empty-DataFrame guards.
   - Unfiltered selections return the cached DataFrame without cloning 534,129 rows (`filter_sales_data`), and aggregations slice only required columns.
4. **Enterprise Styling & Single-Nav Configuration ([`.streamlit/config.toml`](../.streamlit/config.toml), [`dashboard/assets/style.css`](../dashboard/assets/style.css))**:
   - `client.showSidebarNavigation = false` disables Streamlit's automatic multipage menu so users see only the clean navy sidebar navigation, paired with a responsive CSS-grid KPI layout (`.kpi-grid`) and centered Plotly legends.

---

## 2. Global Sidebar Controls

Available across all pages in the dark navy (`#142D4E`) sidebar:
- **Navigation Radio**: Switch cleanly between all 6 analytical pages.
- **Date Range**: Inclusive filter across `2010-12-01` to `2011-12-09`.
- **Region Multiselect**: Filter by any combination of macro-regions (`United Kingdom`, `Europe`, `Asia-Pacific`, `Middle East & Africa`, `Americas`, `Unknown`).
- **Exclude Return / Credit Lines**: Optional toggle (`is_return_flag == 0`) to inspect gross positive demand separately from net revenue.
- **Clear Filters**: One-click reset button restoring full date bounds, empty region selection, and net return inclusion.
- **Active Data Source Card**: Shows active mode, backing view/file, and row count.

---

## 3. Page-by-Page Breakdown

1. **Page 1 — Executive Overview ([`overview.py`](../dashboard/pages/overview.py))**:
   - **6 KPI Cards**: `Total Sales`, `Total Orders`, `Units Sold`, `Avg Order Value`, `Unique Customers` (excl. `UNKNOWN`), and `Return Rate`.
   - **Visuals**: Monthly Sales Trend + 3-Month Moving Average line chart, Sales by Region horizontal bar chart, Top 10 Products horizontal bar chart, and Order Line Composition donut (with placeholder-category disclosure).
2. **Page 2 — Sales Trends ([`sales_trends.py`](../dashboard/pages/sales_trends.py))**:
   - Highlights Peak Month (`2011-11`), Lowest Full Month (`2011-04`), Lowest Overall Month (`2011-12` partial 9-day truncation), and Cumulative Sales.
   - Includes Revenue + 3M Moving Average line, MoM Growth % bar chart, Monthly Order Volume line, Units Sold line, and full breakdown table.
3. **Page 3 — Regional Analysis ([`regional_analysis.py`](../dashboard/pages/regional_analysis.py))**:
   - Interactive page-level region selector drilling into country-level performance alongside Regional Share % donut and Regional/Country comparison tables.
4. **Page 4 — Product Analysis ([`product_analysis.py`](../dashboard/pages/product_analysis.py))**:
   - Displays Top 10 by Sales, Top 10 by Units Sold, Bottom 10 by Net Sales, Top 50 Unit Volume vs Net Sales scatter, `DOT`/`POST` service-code note, and searchable catalog table.
5. **Page 5 — Customer Analysis ([`customer_analysis.py`](../dashboard/pages/customer_analysis.py))**:
   - Contrasts `4,371` identified accounts (`84.92%` of sales) vs anonymous `UNKNOWN` rows (`15.08%` of sales / `24.93%` of raw lines), renders dynamic `NTILE(4)` spend quartiles (`Q1`–`Q4`), and tracks first-order monthly cohorts.
6. **Page 6 — Data Quality & Insights ([`data_quality.py`](../dashboard/pages/data_quality.py))**:
   - Presents the Raw (`541,909`) -> Clean (`534,129`) -> Quarantined (`7,780`) bridge, CSV↔Oracle reconciliation status (`31 PASS / 0 FAIL / 24 PENDING Power BI`), rejects by reason, returns drag (`-893,979.73`), 5 verified insights, and 5 data-backed recommendations.

---

## 4. Documented Data Boundaries

- **No Profit Metrics**: `profit` is `NULL` in the source dataset; zero margin figures are computed or fabricated.
- **Placeholder Taxonomy**: `category = 'General Retail'`, `sub_category = 'Unspecified'`, and `segment = 'Unknown'` are single defaults; category splits are omitted rather than invented.
- **Neutral Currency Formatting**: Monetary figures use locale-neutral numeric formatting (`#,##0.00`) without assuming `INR` or `USD`.
- **Partial `2011-12` Month**: Data ends `2011-12-09`, explicitly flagged on trend views.
