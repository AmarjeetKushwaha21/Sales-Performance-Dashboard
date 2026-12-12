# KPI Definitions

All KPIs below are defined at a single source of truth so that Oracle SQL views (`sql/06_views.sql`) and Power BI DAX measures (`powerbi/measures.dax`) produce identical numbers.

> **Note on Returns Policy (`negative_amount_policy`):** By default (`flag_as_return`), returned/credit lines are retained in `FACT_SALES` with `is_return_flag = 1`. Unless noted otherwise, net sales KPIs aggregate across all valid rows in `FACT_SALES` (positive sales plus negative return adjustments, or net `sales_amount`), while `Return / Cancellation Rate %` isolates `is_return_flag = 1`. If `negative_amount_policy` is switched to `reject` in `config/config.yaml`, all negative rows are quarantined and `is_return_flag = 0` for all loaded rows.

---

## KPI Summary Matrix

| # | KPI Name | DAX Measure Name | Primary SQL View | Target Dashboard Page |
|---|---|---|---|---|
| 1 | Total Sales | `Total Sales` | `VW_KPI_SUMMARY` | Page 1 (Executive Overview) |
| 2 | Total Orders | `Total Orders` | `VW_KPI_SUMMARY` | Page 1 (Executive Overview) |
| 3 | Units Sold | `Units Sold` | `VW_KPI_SUMMARY` | Page 1 (Executive Overview) |
| 4 | Average Order Value (AOV) | `Avg Order Value` | `VW_KPI_SUMMARY` | Page 1 (Executive Overview) |
| 5 | Unique Customers | `Unique Customers` | `VW_KPI_SUMMARY` | Page 1 (Executive Overview) |
| 6 | Sales MoM Growth % | `Sales MoM %` | `VW_MONTHLY_TREND` | Page 1 (Executive Overview) |
| 7 | Region Share % | `Region Share %` | `VW_REGION_PERFORMANCE` | Page 1 & Page 2 |
| 8 | Return / Cancellation Rate % | `Return Rate %` | `VW_KPI_SUMMARY` | Page 1 & Page 3 |
| 9 | Profit Margin % *(conditional)* | `Profit Margin %` | `VW_KPI_SUMMARY` | Page 1 & Page 2 |

---

## Detailed Definitions

### 1. Total Sales
- **Business Meaning**: Net recognized revenue across all valid order lines in the selected filter context (period, region, category, segment).
- **Exact Formula**:
  $$\text{Total Sales} = \sum_{i \in \text{filtered rows}} \text{sales\_amount}_i$$
  Rounded to 2 decimal places (`NUMBER(18,2)` in Oracle; Currency `$#,##0.00` or dataset currency in Power BI).
- **Grain**: Aggregated from `FACT_SALES` at the **order line** grain.
- **Source Table / Column**: `FACT_SALES.sales_amount`
- **DAX Name**: `Total Sales` (`SUM(VW_SALES_DETAIL[sales_amount])`)
- **SQL View**: `VW_KPI_SUMMARY` (overall), `VW_MONTHLY_TREND`, `VW_REGION_PERFORMANCE`, `VW_CATEGORY_PERFORMANCE`, `VW_TOP_PRODUCTS`

---

### 2. Total Orders
- **Business Meaning**: Count of unique customer purchase transactions (orders) in the selected filter context, regardless of how many line items each order contains.
- **Exact Formula**:
  $$\text{Total Orders} = \left|\{\text{order\_id}_i : i \in \text{filtered rows}\}\right|$$
  (Count of distinct non-null `order_id` values.)
- **Grain**: Distinct `order_id` aggregated from `FACT_SALES`.
- **Source Table / Column**: `FACT_SALES.order_id`
- **DAX Name**: `Total Orders` (`DISTINCTCOUNT(VW_SALES_DETAIL[order_id])`)
- **SQL View**: `VW_KPI_SUMMARY`, `VW_MONTHLY_TREND`, `VW_REGION_PERFORMANCE`

---

### 3. Units Sold
- **Business Meaning**: Total physical quantity of items transacted across all valid order lines in the selected filter context.
- **Exact Formula**:
  $$\text{Units Sold} = \sum_{i \in \text{filtered rows}} \text{quantity}_i$$
- **Grain**: Aggregated from `FACT_SALES` at the **order line** grain.
- **Source Table / Column**: `FACT_SALES.quantity`
- **DAX Name**: `Units Sold` (`SUM(VW_SALES_DETAIL[quantity])`)
- **SQL View**: `VW_KPI_SUMMARY`, `VW_TOP_PRODUCTS`, `VW_CATEGORY_PERFORMANCE`

---

### 4. Average Order Value (AOV)
- **Business Meaning**: Mean revenue generated per distinct order; measures basket size and upsell/cross-sell effectiveness.
- **Exact Formula**:
  $$\text{AOV} = \begin{cases} \dfrac{\text{Total Sales}}{\text{Total Orders}}, & \text{if } \text{Total Orders} > 0 \\ \text{BLANK / NULL}, & \text{if } \text{Total Orders} = 0 \end{cases}$$
- **Grain**: Ratio of `SUM(sales_amount)` to `COUNT(DISTINCT order_id)` within the active filter context.
- **Source Table / Column**: `FACT_SALES.sales_amount`, `FACT_SALES.order_id`
- **DAX Name**: `Avg Order Value` (`DIVIDE([Total Sales], [Total Orders])`)
- **SQL View**: `VW_KPI_SUMMARY`, `VW_REGION_PERFORMANCE`, `VW_CUSTOMER_SEGMENTS`

---

### 5. Unique Customers
- **Business Meaning**: Count of distinct purchasing customers in the selected filter context; indicates active customer reach.
- **Exact Formula**:
  $$\text{Unique Customers} = \left|\{\text{customer\_key}_i : i \in \text{filtered rows and } \text{customer\_id}_i \text{ is known}\}\right|$$
  (If `customer_id` is absent or mapped to an `"Unknown"` placeholder in the source dataset, document in `docs/assumptions.md`.)
- **Grain**: Distinct `customer_key` (1:1 with `DIM_CUSTOMER.customer_id`) aggregated from `FACT_SALES`.
- **Source Table / Column**: `FACT_SALES.customer_key` / `DIM_CUSTOMER.customer_id`
- **DAX Name**: `Unique Customers` (`DISTINCTCOUNT(VW_SALES_DETAIL[customer_id])`)
- **SQL View**: `VW_KPI_SUMMARY`, `VW_CUSTOMER_SEGMENTS`

---

### 6. Sales MoM Growth %
- **Business Meaning**: Percentage change in Total Sales for a given calendar month compared to the immediately preceding calendar month (`year_month - 1`). Tracks short-term revenue momentum.
- **Exact Formula**:
  $$\text{Sales MoM Growth \%}_t = \begin{cases} \dfrac{\text{Total Sales}_t - \text{Total Sales}_{t-1}}{\left|\text{Total Sales}_{t-1}\right|}, & \text{if } \text{Total Sales}_{t-1} \neq 0 \text{ and } t-1 \text{ exists} \\ \text{NULL / BLANK}, & \text{otherwise} \end{cases}$$
  Expressed as a decimal ratio formatted as `0.00%` (e.g., `0.1250` displays as `12.50%`). In SQL, computed with `LAG(monthly_sales) OVER (ORDER BY year, month_no)` on contiguous `year_month` totals.
- **Grain**: Calendar month (`DIM_DATE.year_month` / `YYYY-MM`).
- **Source Table / Column**: `FACT_SALES.sales_amount` joined to `DIM_DATE.year_month` (`DIM_DATE.full_date` for DAX time intelligence `DATEADD(..., -1, MONTH)`).
- **DAX Name**: `Sales MoM %`
- **SQL View**: `VW_MONTHLY_TREND`

---

### 7. Region Share % (and Top-Region Share %)
- **Business Meaning**: Proportion of total net sales (within the current non-region filter context, e.g., selected year/category) contributed by a specific region. "Top-Region Share %" is the maximum `Region Share %` across regions for the active period.
- **Exact Formula**:
  $$\text{Region Share \%}_r = \begin{cases} \dfrac{\text{Total Sales}_r}{\sum_{k \in \text{all selected regions}} \text{Total Sales}_k}, & \text{if denominator} \neq 0 \\ \text{NULL / BLANK}, & \text{otherwise} \end{cases}$$
  In Oracle SQL, computed via `RATIO_TO_REPORT(SUM(sales_amount)) OVER ()` (or `SUM(sales_amount) / SUM(SUM(sales_amount)) OVER ()`). In DAX, computed via `DIVIDE([Total Sales], CALCULATE([Total Sales], ALLSELECTED(DIM_REGION[region])))`.
- **Grain**: Region (`DIM_REGION.region`).
- **Source Table / Column**: `FACT_SALES.sales_amount`, `DIM_REGION.region`
- **DAX Name**: `Region Share %`
- **SQL View**: `VW_REGION_PERFORMANCE`

---

### 8. Return / Cancellation Rate %
- **Business Meaning**: Share of total order lines (or gross order count) flagged as returns or cancellations (`is_return_flag = 1`), measuring fulfillment quality and reverse-logistics drag.
- **Exact Formula**:
  $$\text{Return Rate \%} = \begin{cases} \dfrac{\text{Count of rows where } \text{is\_return\_flag} = 1}{\text{Total row count in FACT\_SALES}}, & \text{if row count} > 0 \\ 0, & \text{otherwise} \end{cases}$$
  *(Also reported alongside Return Sales Value = $\sum_{\text{is\_return\_flag}=1} \text{sales\_amount}$ in `VW_KPI_SUMMARY` for financial impact visibility.)*
- **Grain**: Aggregated from `FACT_SALES` at the **order line** grain.
- **Source Table / Column**: `FACT_SALES.is_return_flag`, `FACT_SALES.sales_key`
- **DAX Name**: `Return Rate %`
- **SQL View**: `VW_KPI_SUMMARY`

---

### 9. Profit Margin % *(Conditional on `profit` column)*
- **Business Meaning**: Percentage of net sales retained as profit; identifies high-revenue vs high-margin categories and discount erosion. Active if the Phase 2 dataset includes `profit` (or `cost`).
- **Exact Formula**:
  $$\text{Profit Margin \%} = \begin{cases} \dfrac{\sum \text{profit}_i}{\sum \text{sales\_amount}_i}, & \text{if } \text{Total Sales} \neq 0 \\ \text{NULL / BLANK}, & \text{otherwise} \end{cases}$$
- **Grain**: Aggregated from `FACT_SALES` at the **order line** grain.
- **Source Table / Column**: `FACT_SALES.profit`, `FACT_SALES.sales_amount`
- **DAX Name**: `Profit Margin %`
- **SQL View**: `VW_KPI_SUMMARY`, `VW_CATEGORY_PERFORMANCE`, `VW_REGION_PERFORMANCE`

---

## Reconciliation Measures (Page 4 Audit KPIs)

To enforce cross-system parity in Power BI, `measures.dax` will also define:
- `Row Count (Recon)` = `COUNTROWS(VW_SALES_DETAIL)` -> must equal Oracle `FACT_SALES` row count and `sales_clean.csv` row count.
- `Total Sales (Recon)` = `[Total Sales]` -> must match Oracle `FACT_SALES` and `sales_clean.csv` within **<= 0.1%** (target `0.00%`).
