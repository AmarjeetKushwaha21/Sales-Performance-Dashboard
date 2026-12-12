# Power BI Report Layout Specification

Canvas size: **16:9 (1280 x 720 px)** on all report pages; **320 x 240 px** on Tooltip page.
Theme: [`powerbi/theme.json`](theme.json) (`SalesPerformanceCorporate` — Professional Corporate Design: White `#FFFFFF` background, Navy `#17365D`, Blue `#2878B5`, Teal `#20A39E`, `Segoe UI`).

> **Measure Traceability:** Every DAX measure referenced below is defined verbatim in [`powerbi/measures.dax`](measures.dax) and aligns with [`docs/kpi_definitions.md`](../docs/kpi_definitions.md). No profit metrics or INR currency symbols are used.

---

## Global Slicers, Navigation & Interactivity

### Synced Slicers (Synced across Pages 1, 2, and 3; **Not synced** to Page 4)
1. **Region Slicer**: `VW_SALES_DETAIL[region]` (Dropdown or Tile list: `United Kingdom`, `Europe`, `Asia-Pacific`, `Middle East & Africa`, `Americas`, `Unknown`).
2. **Date / Year-Month Slicer**: `DIM_DATE[year_month]` (Dropdown/Between or Hierarchy slicer using `DIM_DATE[Date Hierarchy]`: `year` -> `quarter` -> `month_name`).
3. **Category Slicer**: `VW_SALES_DETAIL[category]` (Dropdown — note: currently shows single value `General Retail` for `data.csv`; kept for schema completeness).
4. **Optional Segment / Customer Type Slicer**: `VW_CUSTOMER_SEGMENTS[customer_type]` (`Identified` vs `Anonymous`).

> **Important Interaction Rule:** Keep Page 4 (**Data Quality & Reconciliation**) unsynced from the global slicers so its reconciliation cards always display full-dataset totals matching `FACT_SALES` (`534,129` rows, `9,748,131.07` net sales).

### Bookmarks, Tooltips & Drill Behavior
- **Reset Filters Bookmark**: Create a button (`Reset Filters`) in the top-right header of Pages 1–3 linked to a bookmark capturing the cleared slicer state (all selections cleared, **Data** + **Display** + **Current Page** unchecked so it resets filters on whichever page the user is viewing).
- **Custom Tooltip Page (`Tooltip — KPI Context`)**: `320 x 240 px`, enabled as a Tooltip page (`Page information -> Allow use as tooltip = On`), showing `[Total Sales]`, `[Total Orders]`, `[Units Sold]`, `[Avg Order Value]`, `[Return Rate %]`, and `[Sales MoM %]`. Attach to charts on Pages 1–3.
- **Drill-Down Hierarchies**:
  - Monthly Trend chart uses `DIM_DATE[Date Hierarchy]` (`year` -> `quarter` -> `month_name`) so users can drill down from Year to Quarter to Month.
  - Regional Matrix on Page 2 uses `Geography Hierarchy` (`region` -> `country` -> `state` -> `city`; note `state`/`city` are blank for `data.csv`).
- **Drill-Through Page (`Order Line Detail`)**: Hidden detail page with `VW_SALES_DETAIL[region]` and `VW_SALES_DETAIL[product_id]` added to **Drill through fields**, displaying a detail table (`order_id`, `order_line_no`, `full_date`, `product_id`, `product_name`, `customer_id`, `country`, `quantity`, `unit_price`, `sales_amount`, `is_return_flag`) plus Back button.
- **Visual Interactions**: Set bar/column/donut charts to **Filter** (rather than Highlight) sibling visuals on the same page for crisp comparison.

---

## Page 1 — Executive Overview

**Layout:** Top header bar (`Title` + `Reset Filters` button + 3 synced slicers) -> Row of 6 KPI cards -> 2x2 visual grid.

| Visual Slot | Visual Type | Fields / Measures | Notes |
|---|---|---|---|
| **KPI Card 1** | Card | `[Total Sales]` | Net sales across filtered selection (`9,748,131.07` unfiltered) |
| **KPI Card 2** | Card | `[Total Orders]` | Distinct `order_id` (`23,796` unfiltered) |
| **KPI Card 3** | Card | `[Units Sold]` | Sum of `quantity` (`5,296,860` unfiltered) |
| **KPI Card 4** | Card | `[Avg Order Value]` | `DIVIDE([Total Sales], [Total Orders])` (`409.65` unfiltered) |
| **KPI Card 5** | Card | `[Unique Customers]` | Distinct `customer_id <> "UNKNOWN"` (`4,371` unfiltered) |
| **KPI Card 6** | Card | `[Return Rate %]` | `Return Lines / Total Lines` (`1.73%` unfiltered) |
| **Trend Visual (Top-Left)** | Line and Clustered Column Chart | **X-axis**: `DIM_DATE[Date Hierarchy]` (`year` -> `quarter` -> `month_name`) or `DIM_DATE[year_month]`; **Column Y-axis**: `[Total Sales]`; **Line Y-axis**: `[Sales MoM %]` | Enables Year > Quarter > Month drill-down; also compare `[Sales LY]` when multi-year slice is selected. |
| **Regional Visual (Top-Right)** | Clustered Bar Chart (or Filled Map on `VW_SALES_DETAIL[country]`) | **Y-axis**: `VW_SALES_DETAIL[region]`; **X-axis**: `[Total Sales]`; **Tooltips**: `[Region Share %]`, `[Total Orders]` | Sorted descending by `[Total Sales]`. |
| **Top 10 Products (Bottom-Left)** | Clustered Bar Chart | **Y-axis**: `VW_SALES_DETAIL[product_name]`; **X-axis**: `[Total Sales]`; **Visual Filter**: `Top N = 10` on `product_name` by `[Total Sales]` | Tooltips include `[Product Sales Rank]`, `[Units Sold]`, `[Total Orders]`. |
| **Sales Composition / Returns (Bottom-Right)** | Clustered Column or KPI Summary Table | `[Positive Sales]`, `[Return Sales Value]`, `[Return Lines]` by `DIM_DATE[year_month]` | Keeps return sales value visually distinct from return line rate. |

---

## Page 2 — Regional & Category Analysis

**Layout:** Top header + synced slicers -> Left half Regional Matrix + Right half Country/Category breakdown.

| Visual Slot | Visual Type | Fields / Measures | Notes |
|---|---|---|---|
| **Regional Drill-Down Matrix (Left)** | Matrix | **Rows**: `VW_SALES_DETAIL[Geography Hierarchy]` (`region` -> `country` -> `state` -> `city`); **Values**: `[Total Sales]`, `[Region Share %]`, `[Total Orders]`, `[Units Sold]`, `[Avg Order Value]`, `[Return Rate %]` | Supports expand/collapse drill-down (`United Kingdom`, `Europe`, etc. -> 38 countries) and right-click **Drill through** to `Order Line Detail`. |
| **Category & Sub-Category Visual (Top-Right)** | Treemap or Stacked Bar Chart | **Category / Details**: `VW_SALES_DETAIL[category]`, `VW_SALES_DETAIL[sub_category]`; **Values**: `[Total Sales]`; **Tooltips**: `[Category Share %]`, `[Units Sold]` | **Honest Data Note:** For `data.csv`, `category` = `General Retail` and `sub_category` = `Unspecified` (single placeholder); visual validates category plumbing for richer datasets. |
| **Regional Year Comparison (Bottom-Right)** | Clustered Column Chart | **X-axis**: `VW_SALES_DETAIL[region]`; **Legend**: `DIM_DATE[year]`; **Y-axis**: `[Total Sales]` | Mirrors `regional_ranking_by_year.csv` (`2010` vs `2011`). |

---

## Page 3 — Product & Customer Analysis

**Layout:** Top header + synced slicers -> Top/Bottom products side by side + Customer Segment Donut + Customer Quartile Table.

| Visual Slot | Visual Type | Fields / Measures | Notes |
|---|---|---|---|
| **Top 10 Products Comparison (Top-Left)** | Clustered Bar Chart | **Y-axis**: `VW_SALES_DETAIL[product_name]`; **X-axis**: `[Total Sales]`; **Filter**: `Top N = 10` by `[Total Sales]` | Tooltips: `[Product Sales Rank]`, `[Units Sold]`, `[Return Rate %]`. |
| **Bottom 10 Products (Top-Right)** | Clustered Bar Chart | **Y-axis**: `VW_SALES_DETAIL[product_name]`; **X-axis**: `[Total Sales]`; **Filter**: `Bottom N = 10` by `[Total Sales]` | Surfaces negative/return-heavy or lowest-net-revenue SKUs. |
| **Customer Segment / Type Donut (Bottom-Left)** | Donut Chart | **Legend**: `VW_CUSTOMER_SEGMENTS[customer_type]` (`Identified` vs `Anonymous`, or `segment`); **Values**: `[Total Sales]` | Clearly shows share of sales from identified customers (`4,371`) vs `UNKNOWN` guest rows (`135,080` lines). *(Note: `segment` is uniform `"Unknown"` in `data.csv`, so `customer_type` provides meaningful split.)* |
| **Customer Spend Quartile Table (Bottom-Right)** | Table / Matrix | **Rows**: `VW_CUSTOMER_SEGMENTS[spend_quartile]` (`1`, `2`, `3`, `4`, `(Blank)` for `Anonymous`); **Values**: `COUNT(VW_CUSTOMER_SEGMENTS[customer_id])`, `[Total Sales]`, `[Total Orders]`, `[Units Sold]`, `[Avg Order Value]` | Mirrors `customer_quartiles_summary.csv` (`Q1`–`Q4` across identified customers). |
| **Product Performance Table (Optional Full Width / Drill Tab)** | Table | `VW_SALES_DETAIL[product_id]`, `VW_SALES_DETAIL[product_name]`, `[Product Sales Rank]`, `[Total Sales]`, `[Units Sold]`, `[Total Orders]`, `[Return Rate %]` | Searchable SKU comparison grid. |

---

## Page 4 — Data Quality & Reconciliation

**Layout:** Audit banner (No global sales slicers applied!) -> Reconciliation KPI cards -> 4 audit visuals.

| Visual Slot | Visual Type | Fields / Measures | Notes |
|---|---|---|---|
| **Reconciliation Cards (Top Row)** | 5 Cards | `[Row Count (Recon)]` (`534,129`), `[Total Sales (Recon)]` (`9,748,131.07`), `[Rejected Rows (Recon)]` (`7,780`), `[Rejected Sales (Recon)]` (`-383.14`), `[Min Order Date]` / `[Max Order Date]` (`2010-12-01`..`2011-12-09`) | Used directly to fill [`reports/powerbi_values.json`](../reports/powerbi_values.json). |
| **Stage Row & Sales Comparison (Top-Left)** | Table | Columns from `RECON_RESULT`: `check_scope`, `check_name`, `source_stage`, `target_stage`, `source_row_count`, `target_row_count`, `source_total_sales`, `target_total_sales`, `diff_amount`, `diff_pct`, `status` | Shows `PASS` for all CSV/Oracle checks and **`PENDING`** for Power BI checks until `powerbi_values.json` is populated and `recon` is re-run. |
| **Reconciliation Status Summary (Top-Right)** | Clustered Bar or Multi-Row Card | `RECON_RESULT[status]` (`PASS`, `PENDING`, `FAIL`), Count of `RECON_RESULT[recon_id]` | Highlights `0 FAIL` checks and pending Power BI verification status. |
| **Rejects by Reason (Bottom-Left)** | Clustered Bar Chart | **Y-axis**: `DQ_REJECTS[reject_reason]`; **X-axis**: `[Rejected Rows (Recon)]`; **Tooltips**: `[Rejected Sales (Recon)]` | Mirrors `DUP_EXACT` (`5,268`) and `BAD_AMOUNT` (`2,512`). |
| **Region & Month Recon Matrices (Bottom-Right)** | 2 Compact Matrices | **Matrix A**: `VW_SALES_DETAIL[region]` vs `[Total Sales (Recon)]`; **Matrix B**: `DIM_DATE[year_month]` vs `[Total Sales (Recon)]` | Provides exact region & month totals to paste into `reports/powerbi_values.json`. |

---

## Capturing Values for `reports/powerbi_values.json` (Phase 8 -> Phase 9 Closure)

After building Page 4 in Power BI Desktop:
1. Read these exact card values into `overall` in [`reports/powerbi_values.json`](../reports/powerbi_values.json):
   - `row_count` <- `[Row Count (Recon)]`
   - `total_sales` <- `[Total Sales (Recon)]` (full 2-decimal number without commas)
   - `total_quantity` <- `[Units Sold]`
   - `distinct_orders` <- `[Total Orders]`
   - `min_date` <- `[Min Order Date]` (`YYYY-MM-DD`)
   - `max_date` <- `[Max Order Date]` (`YYYY-MM-DD`)
2. Read Matrix A (`VW_SALES_DETAIL[region]` x `[Total Sales (Recon)]`) into `by_region`.
3. Read Matrix B (`DIM_DATE[year_month]` x `[Total Sales (Recon)]`) into `by_month`.
4. Update `"status": "CAPTURED"` (or leave `reconcile.py` to evaluate all populated numeric fields) and run:
   ```powershell
   python -m src.pipeline --stage recon
   ```
5. Verify [`reports/reconciliation_report.md`](../reports/reconciliation_report.md) flips Power BI checks from `PENDING` to `PASS` (diff `<= 0.1%`).
