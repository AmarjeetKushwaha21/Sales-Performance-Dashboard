# Executive Summary — Retail & E-Commerce Sales Performance Dashboard

## 1. Project Overview

This project delivers an end-to-end, reconciled analytics pipeline transforming `541,909` raw retail order lines (`data/raw/data.csv`) through `pandas` data validation and quarantine (`7,780` defective/duplicate rows isolated), into an **Oracle 26ai Free** star schema (`534,129` clean rows across `FACT_SALES` and 4 dimensions), exposed via 7 SQL presentation views (`VW_*`) and a 4-page **Power BI Build Kit**. Every metric is cross-checked across CSV and Oracle with **`0.00` variance** (`reconciliation_report.md`).

---

## 2. Key Verified KPIs (`2010-12-01` to `2011-12-09`)

| KPI | Verified Value | Source (`reports/sql_outputs/` / Audit) |
|---|---:|---|
| **Total Net Sales** | **9,748,131.07** | `kpi_summary.csv` (`VW_KPI_SUMMARY`) |
| **Total Orders** | **23,796** | `kpi_summary.csv` (`VW_KPI_SUMMARY`) |
| **Units Sold** | **5,296,860** | `kpi_summary.csv` (`VW_KPI_SUMMARY`) |
| **Average Order Value (AOV)** | **409.65** | `kpi_summary.csv` (`VW_KPI_SUMMARY`) |
| **Unique Identified Customers** | **4,371** | `kpi_summary.csv` (`VW_KPI_SUMMARY`) |
| **Return Lines / Return Rate %** | **9,251** (**1.732%**) | `kpi_summary.csv` (`VW_KPI_SUMMARY`) |
| **Return Sales Value** | **-893,979.73** | `kpi_summary.csv` (`VW_KPI_SUMMARY`) |
| **Clean / Quarantined Rows** | **534,129** / **7,780** | `cleaning_summary.json` / `reconciliation_report.md` |

---

## 3. Five Strongest Data-Backed Insights

1. **Q4 Acceleration (`Sep–Nov 2011`) Drives `36.35%` of Net Sales**:
   Sales rose from `703,510.58` in `2011-08` to `1,017,596.68` in `2011-09` (`+44.65%` MoM) and peaked in **`2011-11` (`1,456,145.80`, `3,210` orders)**—nearly 3x the weakest full month **`2011-04` (`492,367.84`, AOV `331.34`)** (`monthly_trend.csv`).
2. **High Top-Quartile Customer Concentration (`78.62%` of Identified Revenue)**:
   Among `4,371` identified customers (`8,278,519.42` total), **`Q1` (`1,093` accounts) generates `6,508,604.42` (`78.62%` of identified sales; `66.77%` of company net sales)**, averaging `5,954.81` per customer vs `150.01` in `Q4`, while `1,469,611.65` (`15.08%`) lacks `CustomerID` (`customer_quartiles_summary.csv`, `kpi_summary.csv`).
3. **UK Dominates (`84.21%`), While Europe (`13.57%`) & APAC (`1.96%`) Deliver Higher AOVs**:
   `United Kingdom` contributes `8,209,328.69` (`AOV = 383.18`), whereas `Europe` (`1,322,961.51`, `AOV = 600.53`, led by `Netherlands` at `284,661.54`) and `Asia-Pacific` (`191,379.02`, `AOV = 1,568.68`, led by `Australia` at `137,009.77`) achieve 1.6x–4.1x higher order values (`region_performance.csv`, `region_country_rollup.csv`).
4. **Long-Tail Product Mix (`9.93%` Top-10 Share) & Postage Fees Inside Top 10**:
   The Top 10 SKUs by revenue total `968,109.68` (`9.93%` of net sales across `3,938` SKUs), with non-merchandise postage codes `DOT` (`206,245.48`, #1) and `POST` (`66,230.64`, #7) ranking alongside top physical item `22423` (`REGENCY CAKESTAND 3 TIER`, `164,459.49`), top unit-volume SKU `22197` (`POPCORN HOLDER`, `56,427` units), and 4 dual revenue/volume leaders (`85123A`, `85099B`, `23084`, `84879`) (`top_10_products_by_sales.csv`, `top_10_products_by_units.csv`).
5. **Low Return Line Rate (`1.732%`), Disproportionate Financial Drag (`8.40%` of Gross Sales)**:
   Although only `9,251` of `534,129` clean lines are returns, they total `-893,979.73` against `10,642,110.80` positive sales, and `Q4` customer minimum net sales drops to `-4,287.63` (`kpi_summary.csv`, `customer_quartiles_summary.csv`).

---

## 4. Three Practical Recommendations

1. **Protect `Q1` Core Accounts & Audit High-Value Returns**:
   Deploy account-retention monitoring for the `1,093` `Q1` customers (`78.62%` of identified revenue), capture explicit cancellation reason codes on large orders, and separate postage fees (`DOT`, `POST`) from physical SKU rankings. *Validate with*: customer RFM churn flags, return reason logs, and SKU gross margins.
2. **Scale High-AOV European & APAC Export Fulfillment + Q4 Stocking**:
   Prioritize wholesale/export fulfillment in `Netherlands`, `EIRE`, `Germany`, `France`, and `Australia`, and pre-stage safety stock before September for the 4 dual-leader SKUs (`85123A`, `85099B`, `23084`, `84879`). *Validate with*: international freight cost vs postage recovery, supplier lead times, and regional margin data.
3. **Mandate Checkout `CustomerID` & Upstream Price/Duplicate Validation**:
   Capture customer identifiers on the `15.08%` anonymous sales (`135,080` raw rows) and enforce POS/order-entry checks to prevent exact duplicates (`5,268`) and zero/negative unit prices (`2,512`). *Validate with*: channel split (web guest vs POS) and checkout conversion impact.

---

## 5. Data Limitations

- **No cost or profit data**: `profit` is `NULL` across all rows; profitability cannot be evaluated.
- **Placeholder taxonomy & missing sub-country geography**: `category` (`General Retail`), `sub_category` (`Unspecified`), and `segment` (`Unknown`) are defaults; `state` and `city` are `NULL` (`442` `Unspecified` country rows mapped to `Unknown`).
- **12.3-month window**: Covers `2010-12-01` to `2011-12-09` (partial Dec 2011), preventing full-year YoY comparison.
- **Power BI reconciliation pending**: CSV and Oracle reconcile at `0.00` diff; Power BI checks remain `PENDING` until manual `.pbix` values are entered in `reports/powerbi_values.json`.

---

## 6. Conclusion

By enforcing strict quarantine (`7,780` rows), exact `Decimal` bridge accounting (`0.00` adjustment), and Oracle star-schema reconciliation (`534,129` rows, `9,748,131.07` net sales), this project delivers trustworthy executive metrics ready for interactive Power BI reporting while transparently documenting every data boundary.
