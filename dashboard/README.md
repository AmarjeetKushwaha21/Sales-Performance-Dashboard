# Sales Performance Web Dashboard (Streamlit + Plotly)

Interactive six-page enterprise analytics dashboard built with **Streamlit** and **Plotly**, backed by live **Oracle (`SALES_DW` `VW_SALES_DETAIL`)** when available and automatic schema-validated fallback to verified local CSV datasets (`data/processed/sales_clean.csv` and `reports/sql_outputs/*.csv`).

---

## 1. Quick Start (Windows PowerShell)

From the repository root (`C:\Users\amarj\Desktop\hcl_project`):

```powershell
# Activate virtual environment
.\.venv\Scripts\Activate.ps1

# Install dashboard runtime dependencies (if not already installed)
pip install -r dashboard/requirements.txt

# Launch the web dashboard locally (primary run command)
.\.venv\Scripts\python.exe -m streamlit run dashboard/app.py
```

---

## 2. Folder Structure

```text
dashboard/
├── __init__.py
├── app.py                   # Entrypoint, 6-page sidebar routing, global filters & Clear button
├── config.py                # Enterprise palette (#F5F7FB, #142D4E, #2878B5, #20A39E), schemas, paths
├── data_loader.py           # @st.cache_data Oracle-first / CSV-fallback loaders + validation
├── calculations.py          # Deterministic KPI & trend aggregations matching docs/kpi_definitions.md
├── components.py            # Enterprise KPI cards, header badges, callouts & Plotly chart factory
├── requirements.txt         # Runtime Python packages (streamlit, plotly, pandas, oracledb, etc.)
├── README.md                # This file
├── assets/
│   └── style.css            # Custom enterprise CSS theme
└── pages/
    ├── __init__.py
    ├── overview.py          # Page 1: Executive Overview (6 KPIs, trend, region, top 10, composition)
    ├── sales_trends.py      # Page 2: Sales Trends (revenue, MoM %, orders, units, peak/low months)
    ├── regional_analysis.py # Page 3: Regional & Country Analysis (region share, country drill-down)
    ├── product_analysis.py  # Page 4: Product Analysis (top/bottom 10, units vs sales, catalog search)
    ├── customer_analysis.py # Page 5: Customer Analysis (unique accounts, UNKNOWN gap, Q1-Q4, cohorts)
    └── data_quality.py      # Page 6: Data Quality, Reconciliation & Verified Business Insights
```

---

## 3. Data Sources & Parity

- **Primary Source (when Docker Oracle + `.env` are available)**: Queries `VW_SALES_DETAIL` in `SALES_DW` via [`src/oracle_loader.py`](../src/oracle_loader.py) without exposing credentials in the UI.
- **Automatic Fallback Source**: Reads `data/processed/sales_clean.csv` (`534,129` rows), `data/quarantine/rejects.csv` (`7,780` rows), `reports/cleaning_summary.json`, `reports/reconciliation_report.md`, and `reports/sql_outputs/*.csv`.
- **Active Source Indicator**: Displayed in both the page header pill and sidebar (`Oracle Database (SALES_DW)` vs `CSV Fallback (Verified Local Data)`).
- **Metric Parity**: All calculations follow [`docs/kpi_definitions.md`](../docs/kpi_definitions.md) and omit unsupported metrics (`profit` is `NULL`, `category` is single placeholder `General Retail`, no currency symbol is fabricated).

---

## 4. Verification

- [`.streamlit/config.toml`](../.streamlit/config.toml) sets `showSidebarNavigation = false` alongside CSS suppression in `assets/style.css` so only the custom sidebar radio menu renders.

```powershell
.\.venv\Scripts\python.exe -m ruff check .
.\.venv\Scripts\python.exe -m pytest -m "not integration" -v
```
