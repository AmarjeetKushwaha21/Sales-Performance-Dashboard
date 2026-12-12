# Insights Summary

> **Traceable Summary** compiled strictly from executed Oracle SQL snapshots (`reports/sql_outputs/*.csv`), [`reports/cleaning_summary.json`](cleaning_summary.json), [`reports/data_quality_report.md`](data_quality_report.md), and [`reports/reconciliation_report.md`](reconciliation_report.md).
> See full narrative in [`reports/business_insights.md`](business_insights.md), interview-ready summary in [`reports/executive_summary.md`](executive_summary.md), and source-to-claim mapping in [`reports/insights_traceability.md`](insights_traceability.md).

## 1. Headline Metrics (`2010-12-01` to `2011-12-09`)

- **Total Net Sales**: **`9,748,131.07`** (`10,642,110.80` positive sales + `-893,979.73` return/credit lines) — *[`kpi_summary.csv`](sql_outputs/kpi_summary.csv) (`VW_KPI_SUMMARY`)*
- **Total Orders / Units / Lines**: **`23,796`** orders, **`5,296,860`** net units, **`534,129`** clean order lines — *[`kpi_summary.csv`](sql_outputs/kpi_summary.csv)*
- **Average Order Value (AOV)**: **`409.65`** — *[`kpi_summary.csv`](sql_outputs/kpi_summary.csv)*
- **Unique Identified Customers**: **`4,371`** (`8,278,519.42` / `84.92%` of net sales; remaining `1,469,611.65` / `15.08%` from `UNKNOWN` guest lines) — *[`kpi_summary.csv`](sql_outputs/kpi_summary.csv), [`customer_quartiles_summary.csv`](sql_outputs/customer_quartiles_summary.csv)*
- **Return Rate %**: **`1.732%`** (`9,251` lines) — *[`kpi_summary.csv`](sql_outputs/kpi_summary.csv)*

## 2. Key Findings

1. **Product Concentration (`top_10_products_by_sales.csv`, `top_10_products_by_units.csv`)**: Top 10 revenue SKUs total **`968,109.68`** (**`9.93%`** of net sales across `3,938` SKUs), led by postage code `DOT` (`206,245.48`) and physical SKU `22423` (`REGENCY CAKESTAND 3 TIER`, `164,459.49`). Four SKUs overlap both Top 10 revenue and Top 10 unit lists: `85123A`, `85099B`, `23084`, and `84879`.
2. **Monthly Trend (`monthly_trend.csv`)**: Peak month **`2011-11`** (`1,456,145.80`, `+36.17%` MoM); Q4 ramp `2011-09`–`2011-11` equals **`3,543,110.71`** (**`36.35%`** of total sales); weakest full month **`2011-04`** (`492,367.84`, `-27.81%` MoM); `2011-12` (`432,701.06`) is partial (Dec 1–9 only).
3. **Regional Performance (`region_performance.csv`, `region_country_rollup.csv`, `regional_ranking_by_year.csv`)**: `United Kingdom` leads at **`8,209,328.69` (`84.21%`)**, followed by `Europe` (**`1,322,961.51`**, `13.57%`, AOV `600.53`) and `Asia-Pacific` (**`191,379.02`**, `1.96%`, AOV `1,568.68`). Top export countries: `Netherlands` (`284,661.54`), `EIRE` (`262,993.38`), `Germany` (`221,509.47`), `France` (`197,317.11`), and `Australia` (`137,009.77`).
4. **Customer Quartiles & Cohorts (`customer_quartiles_summary.csv`, `customer_cohorts.csv`)**: Top quartile `Q1` (`1,093` customers) generates **`6,508,604.42`** (**`78.62%`** of identified sales; **`66.77%`** of total sales); `2010-12` cohort (`948` customers) contributes **`4,401,284.32`** (**`53.17%`** of identified sales).
5. **Data Quality Caveats (`cleaning_summary.json`, `data_quality_report.md`, `category_performance.csv`)**: `7,780` raw rows quarantined (`5,268` `DUP_EXACT` = `+21,740.98`; `2,512` `BAD_AMOUNT` = `-22,124.12`); `profit` absent; `category`/`sub_category`/`segment` are single placeholders; `state`/`city` are `NULL`; `442` `Unspecified` rows mapped to `Unknown`.

## 3. Five Actionable Recommendations (Tied to Numbers)

1. **Retain `Q1` Accounts (`1,093` customers = `78.62%` of identified sales)**: Add proactive RFM retention alerts and investigate negative-net accounts (`Q4` min `-4,287.63`).
2. **Grow High-AOV Europe & APAC Corridors (`600.53` & `1,568.68` AOV)**: Optimize wholesale fulfillment for `Netherlands`, `EIRE`, `Germany`, `France`, and `Australia` as non-UK share expanded from `9.61%` (`2010-12`) to `16.30%` (`2011`).
3. **Audit Large Return Lines (`-893,979.73` / `8.40%` gross drag) & Separate Postage Codes (`DOT` + `POST` = `272,476.12`)**: Track return reason codes and isolate non-merchandise shipping fees from physical SKU leaderboards.
4. **Pre-Stage Q4 Capacity (`36.35%` of sales in `Sep–Nov`) Around Dual-Leader SKUs (`85123A`, `85099B`, `23084`, `84879`)**: Build inventory buffers ahead of September and bundle high-volume items (`22197`, `84077`) in spring troughs (`2011-04`).
5. **Enforce Checkout `CustomerID` Capture (`1,469,611.65` / `15.08%` anonymous sales) & Upstream Order Validation**: Close the `24.93%` raw missing-ID gap and block duplicate/zero-price order lines at entry.
