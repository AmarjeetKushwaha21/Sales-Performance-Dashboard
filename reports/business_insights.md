# Business Insights & Analysis Report

> **Source Basis:** All metrics below are derived strictly from the executed Oracle SQL snapshots in [`reports/sql_outputs/`](sql_outputs/) (generated from `FACT_SALES` = `534,129` reconciled rows) and data quality artifacts ([`reports/cleaning_summary.json`](cleaning_summary.json), [`reports/data_quality_report.md`](data_quality_report.md), [`reports/reconciliation_report.md`](reconciliation_report.md)).
> **Epistemic Labels Used Throughout:**
> - **Observed Fact**: Direct value read from a SQL output CSV or audit JSON.
> - **Calculated Metric**: Deterministic arithmetic ratio/sum computed from observed values.
> - **Business Interpretation**: Hypothesis or context suggested by the pattern (not a proven causal claim).
> - **Recommendation**: Practical next step grounded in observed data plus validation needs.

---

## 1. Executive Summary

- **Overall Sales Performance** *(Observed Fact — `kpi_summary.csv`, `VW_KPI_SUMMARY`)*: Across `2010-12-01` to `2011-12-09`, the business generated **`9,748,131.07`** in net sales (`total_sales`) across **`534,129`** validated order lines (`total_lines`), composed of **`10,642,110.80`** in positive gross sales *(Calculated Metric: `total_sales - return_sales_amount`)* offset by **`-893,979.73`** in return/credit lines (`return_sales_amount`).
- **Order Volume & Basket Size** *(Observed Fact — `kpi_summary.csv`, `VW_KPI_SUMMARY`)*: Customers placed **`23,796`** distinct orders (`total_orders`) totaling **`5,296,860`** net units (`units_sold`), yielding an Average Order Value (`avg_order_value`) of **`409.65`** per order.
- **Customer Base** *(Observed Fact & Calculated Metric — `kpi_summary.csv`, `customer_quartiles_summary.csv`)*: There are **`4,371`** unique identified customers (`unique_customers`), generating **`8,278,519.42`** (**`84.92%`** of net sales). Top-quartile (`Q1`) customers (`1,093` accounts) contribute **`6,508,604.42`** (**`78.62%`** of identified sales; **`66.77%`** of total net sales).
- **Product Performance** *(Observed Fact & Calculated Metric — `top_10_products_by_sales.csv`, `top_10_products_by_units.csv`)*: The top 10 SKUs by revenue total **`968,109.68`** (**`9.93%`** of net sales) across `3,938` catalog SKUs, led by `DOT` (`DOTCOM POSTAGE`: `206,245.48`) and top physical product `22423` (`REGENCY CAKESTAND 3 TIER`: `164,459.49`).
- **Regional Performance** *(Observed Fact — `region_performance.csv`, `VW_REGION_PERFORMANCE`)*: `United Kingdom` accounts for **`8,209,328.69`** (**`84.21%`** of net sales), followed by `Europe` (**`1,322,961.51`**, **`13.57%`**) and `Asia-Pacific` (**`191,379.02`**, **`1.96%`**).
- **Return & Data Quality Performance** *(Observed Fact — `kpi_summary.csv`, `cleaning_summary.json`)*: Return/cancellation lines total **`9,251`** (**`1.732%`** of clean lines), representing `-893,979.73` in net revenue offset (`8.40%` of positive gross sales). Quarantine removed `7,780` defective/duplicate rows with `0.00` reconciliation variance between clean CSV and Oracle `FACT_SALES`.

---

## 2. Sales Performance (Temporal Trends)

### Observed Monthly Trajectory (`monthly_trend.csv` — `VW_MONTHLY_TREND`)

| Year-Month | Orders (`total_orders`) | Units (`units_sold`) | Net Sales (`total_sales`) | AOV (`avg_order_value`) | MoM % (`mom_growth_pct`) | 3M Moving Avg (`moving_avg_3m_sales`) |
|---|---:|---:|---:|---:|---:|---:|
| `2010-12` | 1,885 | 342,009 | 746,723.61 | 396.14 | — | 746,723.61 |
| `2011-01` | 1,346 | 307,255 | 558,448.56 | 414.89 | -25.21% | 652,586.09 |
| `2011-02` | 1,319 | 280,069 | 497,026.41 | 376.82 | -11.00% | 600,732.86 |
| `2011-03` | 1,772 | 371,424 | 682,013.98 | 384.88 | +37.22% | 579,162.98 |
| `2011-04` | 1,486 | 294,309 | 492,367.84 | 331.34 | -27.81% | 557,136.08 |
| `2011-05` | 1,995 | 389,133 | 722,094.10 | 361.95 | +46.66% | 632,158.64 |
| `2011-06` | 1,862 | 381,175 | 689,977.23 | 370.56 | -4.45% | 634,813.06 |
| `2011-07` | 1,745 | 393,666 | 680,156.99 | 389.77 | -1.42% | 697,409.44 |
| `2011-08` | 1,639 | 408,675 | 703,510.58 | 429.23 | +3.43% | 691,214.93 |
| `2011-09` | 2,170 | 562,243 | 1,017,596.68 | 468.94 | +44.65% | 800,421.42 |
| `2011-10` | 2,402 | 598,077 | 1,069,368.23 | 445.20 | +5.09% | 930,158.50 |
| `2011-11` | 3,210 | 738,782 | 1,456,145.80 | 453.63 | +36.17% | 1,181,036.90 |
| `2011-12` *(partial: Dec 1–9)* | 965 | 230,043 | 432,701.06 | 448.39 | -70.28% | 986,071.70 |

### Key Sales Findings
- **Peak Month** *(Observed Fact — `monthly_trend.csv`, `VW_MONTHLY_TREND`)*: **`2011-11`** recorded the highest net sales (**`1,456,145.80`**), highest order count (**`3,210`**), and highest unit volume (**`738,782`**), rising `+36.17%` (`+36.1688%`) from `2011-10` and lifting the 3-month moving average (`moving_avg_3m_sales`) to `1,181,036.90`.
- **Weakest Full Month vs Partial Month** *(Observed Fact — `monthly_trend.csv`, `kpi_summary.csv`)*: Excluding partial `2011-12` (which only includes `2011-12-01` through `2011-12-09`), the weakest full month was **`2011-04`** (**`492,367.84`**, `1,486` orders, lowest monthly AOV **`331.34`**). Overall minimum row in `monthly_trend.csv` is `2011-12` (`432,701.06`), directly attributable to the 9-day data cutoff.
- **Sharpest Monthly Swings** *(Observed Fact — `monthly_trend.csv`, column `mom_growth_pct`)*:
  - Largest positive MoM increases: **`2011-05` (`+46.66%` / `+46.6574%`)**, **`2011-09` (`+44.65%` / `+44.6455%`)**, **`2011-03` (`+37.22%`)**, and **`2011-11` (`+36.17%`)**.
  - Largest full-month MoM contractions: **`2011-04` (`-27.81%`)** and **`2011-01` (`-25.21%`)**.
- **Autumn / Q4 Acceleration** *(Calculated Metric & Business Interpretation — `monthly_trend.csv`)*: Combined `2011-09` through `2011-11` sales reached **`3,543,110.71`** (**`36.35%`** of 13-month total revenue), accompanied by higher AOV (`445.20`–`468.94` vs `331.34`–`429.23` in Jan–Aug 2011). *Interpretation*: Order volume and average basket value both expanded in Sep–Nov; however, without campaign, holiday-stocking, or B2B contract metadata, the underlying business drivers (e.g., seasonal gift demand vs wholesale restocking) cannot be proven from transactional CSV columns alone.
- **Year-over-Year (YoY) Comparison Limitation** *(Observed Fact — `kpi_summary.csv`, `monthly_trend.csv`)*: Only December overlaps across `2010` (`2010-12`: full month `746,723.61`) and `2011` (`2011-12`: 9-day partial month `432,701.06`). Full-year or full-month YoY growth cannot be computed reliably from this 12.3-month window.

---

## 3. Product Performance

### Top 10 Products by Revenue (`top_10_products_by_sales.csv` — `VW_TOP_PRODUCTS`, Query 3a)

| Rank | Product ID | Product Name | Orders | Units Sold | Total Sales | Sales Share % |
|---:|---|---|---:|---:|---:|---:|
| 1 | `DOT` | `DOTCOM POSTAGE` | 707 | 705 | 206,245.48 | 2.1157% |
| 2 | `22423` | `REGENCY CAKESTAND 3 TIER` | 2,168 | 12,996 | 164,459.49 | 1.6871% |
| 3 | `47566` | `PARTY BUNTING` | 1,705 | 18,006 | 98,243.88 | 1.0078% |
| 4 | `85123A` | `CREAM HANGING HEART T-LIGHT HOLDER` | 2,240 | 35,063 | 97,838.45 | 1.0037% |
| 5 | `85099B` | `JUMBO BAG RED RETROSPOT` | 2,132 | 47,256 | 92,175.79 | 0.9456% |
| 6 | `23084` | `RABBIT NIGHT LIGHT` | 1,009 | 30,631 | 66,661.63 | 0.6838% |
| 7 | `POST` | `POSTAGE` | 1,250 | 3,003 | 66,230.64 | 0.6794% |
| 8 | `22086` | `PAPER CHAIN KIT 50'S CHRISTMAS` | 1,170 | 18,876 | 63,715.24 | 0.6536% |
| 9 | `84879` | `ASSORTED COLOUR BIRD ORNAMENT` | 1,467 | 36,282 | 58,792.42 | 0.6031% |
| 10 | `79321` | `CHILLI LIGHTS` | 667 | 10,222 | 53,746.66 | 0.5514% |

### Top 10 Products by Units Sold (`top_10_products_by_units.csv` — `VW_TOP_PRODUCTS`, Query 3b)

| Units Rank | Product ID | Product Name | Orders | Units Sold | Total Sales | Sales Share % |
|---:|---|---|---:|---:|---:|---:|
| 1 | `22197` | `POPCORN HOLDER` | 1,442 | 56,427 | 50,967.92 | 0.5228% |
| 2 | `84077` | `WORLD WAR 2 GLIDERS ASSTD DESIGNS` | 540 | 53,751 | 13,560.09 | 0.1391% |
| 3 | `85099B` | `JUMBO BAG RED RETROSPOT` | 2,132 | 47,256 | 92,175.79 | 0.9456% |
| 4 | `84879` | `ASSORTED COLOUR BIRD ORNAMENT` | 1,467 | 36,282 | 58,792.42 | 0.6031% |
| 5 | `21212` | `PACK OF 72 RETROSPOT CAKE CASES` | 1,334 | 36,016 | 21,047.07 | 0.2159% |
| 6 | `85123A` | `CREAM HANGING HEART T-LIGHT HOLDER` | 2,240 | 35,063 | 97,838.45 | 1.0037% |
| 7 | `23084` | `RABBIT NIGHT LIGHT` | 1,009 | 30,631 | 66,661.63 | 0.6838% |
| 8 | `22492` | `MINI PAINT SET VINTAGE` | 390 | 26,437 | 16,810.42 | 0.1724% |
| 9 | `22616` | `PACK OF 12 LONDON TISSUES` | 514 | 26,095 | 7,967.82 | 0.0817% |
| 10 | `21977` | `PACK OF 60 PINK PAISLEY CAKE CASES` | 875 | 24,719 | 12,170.77 | 0.1249% |

### Product Insights
- **Broad Revenue Distribution (Long-Tail Catalog)** *(Calculated Metric — `top_10_products_by_sales.csv`, `kpi_summary.csv`)*: The Top 10 SKUs by sales combine for **`968,109.68`** (**`9.93%`** of total net sales across `3,938` SKUs), and the Top 10 by units combine for **`372,677`** units (**`7.04%`** of total units). No single product exceeds `2.12%` of total revenue.
- **Non-Merchandise Fee Lines in Revenue Top 10** *(Observed Fact — `top_10_products_by_sales.csv`)*: `#1` (`DOT` / `DOTCOM POSTAGE`: `206,245.48`, `2.12%`) and `#7` (`POST` / `POSTAGE`: `66,230.64`, `0.68%`) are shipping/postage service codes rather than physical goods, together totaling **`272,476.12`** (**`2.80%`** of net sales). Among physical products, **`22423` (`REGENCY CAKESTAND 3 TIER`)** leads revenue at **`164,459.49`** (`1.69%`).
- **Revenue vs Volume Divergence & 4-SKU Overlap** *(Observed Fact & Calculated Metric)*:
  - **4 SKUs appear in both Top 10 lists**: `85123A` (`CREAM HANGING HEART T-LIGHT HOLDER`: #4 revenue, #6 units), `85099B` (`JUMBO BAG RED RETROSPOT`: #5 revenue, #3 units), `23084` (`RABBIT NIGHT LIGHT`: #6 revenue, #7 units), and `84879` (`ASSORTED COLOUR BIRD ORNAMENT`: #9 revenue, #4 units).
  - **High-volume / low-price vs higher-ticket items**: `22616` (`PACK OF 12 LONDON TISSUES`) sells `26,095` units (#9 volume) for only `7,967.82` (`~0.31` implied avg unit price), and `84077` (`WORLD WAR 2 GLIDERS`) sells `53,751` units (#2 volume) for `13,560.09` (`~0.25` implied avg unit price). By contrast, `22423` (`REGENCY CAKESTAND 3 TIER`) reaches #2 revenue (`164,459.49`) on `12,996` units (`~12.65` implied avg net realization per unit).
- **Category Limitation** *(Observed Fact — `category_performance.csv`)*: `category` = `General Retail` and `sub_category` = `Unspecified` (`100%` share) because raw `data.csv` lacks taxonomy attributes.

---

## 4. Regional Performance

### Regional Summary (`region_performance.csv` — `VW_REGION_PERFORMANCE`)

| Rank | Region | Orders | Units Sold | Total Sales | Avg Order Value | Region Share % |
|---:|---|---:|---:|---:|---:|---:|
| 1 | `United Kingdom` | 21,424 | 4,395,335 | 8,209,328.69 | 383.18 | 84.2144% |
| 2 | `Europe` | 2,203 | 769,177 | 1,322,961.51 | 600.53 | 13.5714% |
| 3 | `Asia-Pacific` | 122 | 118,496 | 191,379.02 | 1,568.68 | 1.9632% |
| 4 | `Middle East & Africa` | 20 | 6,404 | 13,180.01 | 659.00 | 0.1352% |
| 5 | `Americas` | 14 | 4,153 | 6,540.90 | 467.21 | 0.0671% |
| 6 | `Unknown` | 13 | 3,295 | 4,740.94 | 364.69 | 0.0486% |

### Regional & Country Insights (`region_country_rollup.csv`, `regional_ranking_by_year.csv`)
- **Domestic UK Concentration** *(Observed Fact — `region_performance.csv`, `region_country_rollup.csv`)*: `United Kingdom` generates **`84.21%`** (`8,209,328.69`) of net sales (`United Kingdom` country = `8,189,252.30`; `Channel Islands` = `20,076.39`).
- **European & International High-AOV Markets** *(Observed Fact & Calculated Metric — `region_performance.csv`, `region_country_rollup.csv`)*:
  - `Europe` (`13.57%` share) has a **`56.7%` higher AOV** (`600.53` vs `383.18` in UK), led by **`Netherlands`** (`284,661.54` across `100` orders, implied AOV `2,846.62`), **`EIRE`** (`262,993.38`, `360` orders), **`Germany`** (`221,509.47`, `603` orders), and **`France`** (`197,317.11`, `461` orders).
  - `Asia-Pacific` (`1.96%` share) has the highest regional AOV at **`1,568.68`** (`191,379.02` across `122` orders), led by **`Australia`** (`137,009.77` across `69` orders, implied AOV `1,985.65`).
  - *Business Interpretation*: High order values and high unit-per-order ratios in `Netherlands` (`1,995.5` units/order) and `Australia` (`1,207.7` units/order) suggest bulk/wholesale purchasing behavior in those export markets compared with domestic UK orders (`205.2` units/order), though buyer type (B2B vs B2C) is not explicitly labeled in `data.csv`.
- **Regional Rankings Across 2010 vs 2011** *(Observed Fact — `regional_ranking_by_year.csv`, Query 5)*: In both `2010` (1 month) and `2011` (11+ months), the top-4 regional hierarchy remained unchanged (`1. United Kingdom`, `2. Europe`, `3. Asia-Pacific`, `4. Middle East & Africa`). UK share shifted from **`90.39%`** (`2010`) to **`83.70%`** (`2011`) while `Europe` expanded from **`8.45%`** to **`14.00%`** and `Asia-Pacific` from **`1.16%`** to **`2.03%`**. `Americas` (`6,540.90`, rank 5) and `Unknown` (`4,740.94`, rank 6) appear only in `2011`.

---

## 5. Customer Analysis

### Spending Quartiles (`customer_quartiles_summary.csv` — `NTILE(4)`, Query 6a)

| Quartile (`spend_quartile`) | Customers | Orders | Units Sold | Min Sales | Max Sales | Avg Sales / Customer | Quartile Total Sales | Share of Identified Sales |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `1` (Top 25%) | 1,093 | 13,800 | 3,779,216 | 1,610.15 | 279,489.02 | 5,954.81 | 6,508,604.42 | 78.62% |
| `2` | 1,093 | 4,491 | 682,582 | 644.24 | 1,607.73 | 1,026.33 | 1,121,783.63 | 13.55% |
| `3` | 1,093 | 2,338 | 302,593 | 291.88 | 643.90 | 443.11 | 484,318.05 | 5.85% |
| `4` (Bottom 25%) | 1,092 | 1,557 | 114,576 | -4,287.63 | 291.54 | 150.01 | 163,813.32 | 1.98% |

### Customer & Cohort Insights (`customer_quartiles_summary.csv`, `customer_cohorts.csv`, `kpi_summary.csv`)
- **Extreme Top-Quartile Concentration** *(Observed Fact & Calculated Metric — `customer_quartiles_summary.csv`)*: Across `4,371` identified customers (`8,278,519.42` combined sales), **Quartile 1 (`1,093` customers)** generates **`6,508,604.42`** (**`78.62%`** of identified sales; **`66.77%`** of total company net sales), averaging **`5,954.81`** per customer vs `150.01` in `Q4`. Together, `Q1 + Q2` (`50%` of identified customers) account for **`92.17%`** (`7,630,388.05`) of identified sales.
- **Negative Net Customers in `Q4`** *(Observed Fact — `customer_quartiles_summary.csv`)*: `Q4` minimum customer net sales is **`-4,287.63`**, indicating identified accounts whose returns/cancellations exceeded positive purchases within the observed window.
- **Identified vs Anonymous Share** *(Calculated Metric — `kpi_summary.csv`, `customer_quartiles_summary.csv`, `cleaning_summary.json`)*: Identified customers (`4,371`) account for **`8,278,519.42` (`84.92%`)** of net sales; the remaining **`1,469,611.65` (`15.08%`)** comes from transactions missing `CustomerID` (imputed to `"UNKNOWN"`, `135,080` raw rows / `24.93%` of raw lines).
- **Cohort Observations (`customer_cohorts.csv` — Query 6c)**: The earliest **`2010-12`** first-order cohort (`948` customers = `21.69%` of identified accounts) generated **`4,401,284.32`** (**`53.17%`** of identified sales) across `10,317` orders. Between `2011-01` and `2011-11`, new monthly cohorts ranged between **`167`** (`2011-08`) and **`440`** (`2011-03`) newly acquired customers, with a secondary uptick in `2011-09` (`298`) and `2011-10` (`352`). *(Note: cumulative cohort sales naturally decline for later cohorts because their observation window up to `2011-12-09` is shorter; cohort tenure bias prevents concluding retention quality directly from raw cumulative totals without month-N survival curves.)*

---

## 6. Returns & Data Quality

- **Returns Impact** *(Observed Fact & Calculated Metric — `kpi_summary.csv`, `cleaning_summary.json`)*: **`9,251`** lines (`1.732%` of `534,129` clean lines) have `is_return_flag = 1`, totaling **`-893,979.73`** (`return_sales_amount`). Relative to positive gross sales (`10,642,110.80`), returns offset **`8.40%`** of gross revenue.
- **Quarantined Records (`cleaning_summary.json`, `data_quality_report.md`)**:
  - `DUP_EXACT`: **`5,268`** exact duplicate rows (`+21,740.98` sales value removed to prevent double counting).
  - `BAD_AMOUNT`: **`2,512`** rows with `unit_price <= 0` (`2,510+` zero-price & `2` negative bad-debt adjustments totaling `-22,124.12`).
  - Net bridge reconciliation (`reconciliation_report.md`): `541,909` raw = `534,129` clean + `7,780` rejected; `9,747,747.93` raw = `9,748,131.07` clean + `-383.14` rejected + `0.00` adjustments (**PASS** across CSV and Oracle).
- **Key Data Limitations Affecting Business Interpretation**:
  1. **No Cost / Profit Data**: `profit` is `NULL` across all rows; revenue leaders cannot be evaluated on gross margin or net profitability.
  2. **Placeholder Product & Segment Taxonomy**: `category` (`General Retail`), `sub_category` (`Unspecified`), and `segment` (`Unknown`) are single default values; category/segment mix analysis cannot be performed from `data.csv`.
  3. **Missing State / City Fields**: `state`, `city`, and `postal_code` are `NULL`, restricting geography to macro-region and country (`38` countries, including `442` `Unspecified` rows mapped to `Unknown`).
  4. **Anonymous Customer Share (`15.08%` of net sales)**: `CustomerID` is missing on `24.93%` of raw rows, preventing customer-level attribution or cohort tracking for those transactions.
  5. **12.3-Month Window & Partial `2011-12`**: Data ends `2011-12-09`, making `2011-12` incomplete and blocking true full-year YoY comparisons.

---

## 7. Business Recommendations

### Recommendation 1: Protect and Retain `Q1` High-Value Accounts (Targeted Account Management)
1. **What the data shows**: `Q1` (`1,093` customers, `25%` of identified accounts) generates **`6,508,604.42`** (**`78.62%`** of identified sales; avg `5,954.81` per customer), and the `2010-12` cohort alone drives `53.17%` of identified revenue (`customer_quartiles_summary.csv`, `customer_cohorts.csv`).
2. **Why it matters**: Losing even a small fraction of `Q1` accounts poses outsized revenue concentration risk.
3. **Action to consider**: Implement proactive account check-ins, reorder reminders, and tiered loyalty/volume incentives for `Q1` customers—especially accounts showing declining order frequency or negative net balances (`Q4` min `-4,287.63`).
4. **Additional information needed to validate**: Customer-level recency/frequency/monetary (RFM) churn flags, B2B vs B2C account classification, and product-level return reasons for negative-net customers.

### Recommendation 2: Expand High-AOV European & Asia-Pacific Export Markets
1. **What the data shows**: `Europe` (`AOV = 600.53`, `13.57%` share) and `Asia-Pacific` (`AOV = 1,568.68`, `1.96%` share) exhibit substantially higher AOV than `United Kingdom` (`383.18`, `84.21%` share), led by `Netherlands` (`284,661.54` across `100` orders), `EIRE` (`262,993.38`), `Germany` (`221,509.47`), `France` (`197,317.11`), and `Australia` (`137,009.77`) (`region_performance.csv`, `region_country_rollup.csv`).
2. **Why it matters**: Non-UK markets expanded from `9.61%` of sales in `2010-12` to `16.30%` in `2011` (`regional_ranking_by_year.csv`) while delivering 1.6x–4.1x higher order values.
3. **Action to consider**: Evaluate localized export catalogs, dedicated wholesale fulfillment tiers, and shipping-rate optimization (note `POST`/`DOT` postage lines total `272,476.12`) for top European and APAC corridors (`Netherlands`, `Germany`, `France`, `EIRE`, `Australia`).
4. **Additional information needed to validate**: Cross-border shipping cost vs `POST` fee recovery, customs/return logistics costs by country, and net margin per region.

### Recommendation 3: Audit High-Value Returns & Separate Postage/Service Codes in Merchandising KPIs
1. **What the data shows**: Although return lines are only **`1.732%`** of rows (`9,251 / 534,129`), their financial impact is **`-893,979.73`**, offsetting **`8.40%`** of gross positive sales (`10,642,110.80`), with average return line magnitude (`~96.64`) more than 4.8x larger than average positive line value (`~20.28`) (`kpi_summary.csv`). Additionally, `DOT` and `POST` postage codes rank #1 and #7 in product revenue (`top_10_products_by_sales.csv`).
2. **Why it matters**: Large-value cancellations disproportionately erode net revenue and distort SKU merchandising rankings when postage fees are mixed with physical products.
3. **Action to consider**: (a) Separate non-merchandise codes (`DOT`, `POST`, manual adjustments) into a distinct service category in future reporting so physical SKU rankings (`22423`, `47566`, `85123A`, `85099B`) are tracked cleanly; (b) investigate root causes of large-quantity cancellations (noting raw min quantity `-80,995` in `profiling_raw.md`) and introduce pre-shipment confirmation for bulk orders.
4. **Additional information needed to validate**: Explicit cancellation reason codes (stockout, damaged goods, data-entry error, customer remorse) and gross margin impact per SKU.

### Recommendation 4: Plan Inventory & Fulfillment Capacity Around Q4 (`Sep–Nov`) Surge and Promote Overlapping Core SKUs
1. **What the data shows**: `2011-09` through `2011-11` generated **`3,543,110.71`** (**`36.35%`** of 13-month net sales), peaking in `2011-11` (`1,456,145.80`, `3,210` orders), while `4` core SKUs (`85123A`, `85099B`, `23084`, `84879`) appear in both Top 10 revenue and Top 10 units (`monthly_trend.csv`, `top_10_products_by_sales.csv`, `top_10_products_by_units.csv`).
2. **Why it matters**: Order volume more than doubled from `2011-04` (`1,486` orders) to `2011-11` (`3,210` orders), creating seasonal stockout and warehouse-throughput risk on high-velocity core SKUs.
3. **Action to consider**: Pre-build safety stock ahead of September for the 4 dual-leader SKUs (`85123A`, `85099B`, `23084`, `84879`) plus seasonal item `22086` (`PAPER CHAIN KIT 50'S CHRISTMAS`), and test bundling low-ticket volume leaders (`22197`, `84077`, `21212`) with higher-ticket items (`22423`) during slower spring months (`2011-04`).
4. **Additional information needed to validate**: Supplier lead times, SKU unit cost/gross margin, and multi-year seasonality data beyond December 2011.

### Recommendation 5: Enforce Checkout `CustomerID` Capture to Close the `15.08%` Anonymous Revenue Gap
1. **What the data shows**: `135,080` raw rows (`24.93%` of raw lines) lacked `CustomerID`, representing **`1,469,611.65`** (**`15.08%`**) of net revenue (`cleaning_summary.json`, `kpi_summary.csv`, `customer_quartiles_summary.csv`).
2. **Why it matters**: One in four order lines cannot be linked to retention cohorts, churn alerts, or repeat-purchase attribution.
3. **Action to consider**: Require lightweight account/guest-ID linkage at POS/checkout and add upstream validation rules at order capture (preventing duplicate scans `DUP_EXACT = 5,268` and zero-price entries `BAD_AMOUNT = 2,512`).
4. **Additional information needed to validate**: Split of `UNKNOWN` transactions by channel (POS/in-store vs web guest checkout) and conversion friction metrics if login prompts are added.
