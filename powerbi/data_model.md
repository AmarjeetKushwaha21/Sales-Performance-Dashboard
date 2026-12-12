# Power BI Data Model Specification

## 1. Model Architecture Overview

The Power BI Import model centers on **`VW_SALES_DETAIL`** (`534,129` order-line rows) as the analytical fact table, joined to **`DIM_DATE`** (contiguous calendar table for time intelligence) and **`VW_CUSTOMER_SEGMENTS`** (for `spend_quartile`, `customer_type`, and `cohort_month` slicing). Pre-aggregated summary views and audit tables remain **disconnected** so filter propagation stays unambiguous and avoids many-to-many or circular filter paths.

```mermaid
flowchart LR
    DD["DIM_DATE\n(374 days, Date Table)"] -->|"1 : * (Single)"| VSD["VW_SALES_DETAIL\n(534,129 order lines)"]
    VCS["VW_CUSTOMER_SEGMENTS\n(4,372 customers)"] -->|"1 : * (Single)"| VSD
    VK["VW_KPI_SUMMARY (Disconnected)"]
    VM["VW_MONTHLY_TREND (Disconnected)"]
    VT["VW_TOP_PRODUCTS (Disconnected)"]
    VR["VW_REGION_PERFORMANCE (Disconnected)"]
    VC["VW_CATEGORY_PERFORMANCE (Disconnected)"]
    DQR["DQ_REJECTS (Disconnected - Page 4)"]
    REC["RECON_RESULT (Disconnected - Page 4)"]
```

---

## 2. Imported Views & Supporting Tables

| Object Name | Source Type | Row Count | Grain | Role in Model & Key Columns |
|---|---|---|---|---|
| `VW_SALES_DETAIL` | Oracle View | 534,129 | One order line (`order_id`, `order_line_no`) | **Core analytical table** holding all measures (`sales_amount`, `quantity`, `unit_price`, `discount`, `is_return_flag`) and dimensional attributes (`order_id`, `product_id`, `product_name`, `category`, `sub_category`, `customer_id`, `segment`, `region`, `country`, `state`, `city`, `postal_code`). |
| `DIM_DATE` | Oracle Table | 374 | One calendar day (`2010-12-01`..`2011-12-09`) | **Marked Date Table** (`full_date`) enabling `SAMEPERIODLASTYEAR`, `DATEADD`, and `Year > Quarter > Month` hierarchy. Columns: `date_key`, `full_date`, `year`, `quarter`, `month_no`, `month_name`, `year_month`, `week_of_year`, `day_of_week`, `is_weekend`. |
| `VW_CUSTOMER_SEGMENTS` | Oracle View | 4,372 | One customer (`customer_key`) | **Customer dimension enrichment** providing `customer_type` (`Identified` / `Anonymous`), `spend_quartile` (`1..4` for identified customers, `NULL` for `UNKNOWN`), `cohort_month`, `first_order_date`, `last_order_date`, `segment`. |
| `VW_KPI_SUMMARY` | Oracle View | 1 | Grand total | **Disconnected reference snapshot** of Oracle KPI totals (`total_lines`, `total_sales`, `total_orders`, `units_sold`, `avg_order_value`, `unique_customers`, `return_lines`, `return_rate_pct`, `return_sales_amount`, `min_order_date`, `max_order_date`). |
| `VW_MONTHLY_TREND` | Oracle View | 13 | Calendar month (`year_month`) | **Disconnected SQL trend reference** (`total_sales`, `mom_growth_pct`, `running_total_sales`, `moving_avg_3m_sales`). |
| `VW_TOP_PRODUCTS` | Oracle View | 3,938 | One product (`product_key`) | **Disconnected product rank reference** (`product_id`, `product_name`, `sales_rank`, `sales_dense_rank`, `units_rank`, `sales_share_pct`). |
| `VW_REGION_PERFORMANCE` | Oracle View | 6 | Macro-region (`region`) | **Disconnected regional reference** (`region`, `total_sales`, `region_share_pct`, `region_rank`). |
| `VW_CATEGORY_PERFORMANCE` | Oracle View | 1 | Category/Sub-category | **Disconnected category reference** (`General Retail` / `Unspecified` placeholder in `data.csv`). |
| `DQ_REJECTS` | Oracle Table | 7,780 | One quarantined row | **Disconnected Page 4 audit table** (`reject_id`, `source_row_id`, `reject_reason`, `order_id`, `sales_amount`). |
| `RECON_RESULT` | Oracle Table | 43+ | One reconciliation check | **Disconnected Page 4 audit table** (`check_scope`, `check_name`, `bucket_key`, `source_stage`, `target_stage`, `source_row_count`, `target_row_count`, `source_total_sales`, `target_total_sales`, `diff_amount`, `diff_pct`, `status`). |

---

## 3. Relationships

| From (One Side) | To (Many Side) | Cardinality | Cross-Filter Direction | Active | Rationale |
|---|---|---|---|---|---|
| `DIM_DATE[date_key]` | `VW_SALES_DETAIL[date_key]` | `1 : *` | Single (`DIM_DATE` filters `VW_SALES_DETAIL`) | Yes | Standard star-schema date join; avoids bidirectional ambiguity and enables contiguous time-intelligence functions (`SAMEPERIODLASTYEAR`, `DATEADD`). |
| `VW_CUSTOMER_SEGMENTS[customer_key]` | `VW_SALES_DETAIL[customer_key]` | `1 : *` | Single (`VW_CUSTOMER_SEGMENTS` filters `VW_SALES_DETAIL`) | Yes | Allows Page 3 `spend_quartile`, `customer_type`, and `cohort_month` visuals to dynamically slice `[Total Sales]`, `[Total Orders]`, and `[Unique Customers]` by Date and Region. |

### Why Summary Views (`VW_KPI_SUMMARY`, `VW_MONTHLY_TREND`, `VW_TOP_PRODUCTS`, `VW_REGION_PERFORMANCE`, `VW_CATEGORY_PERFORMANCE`) Stay Disconnected
- **Pre-aggregated grain mismatch**: `VW_MONTHLY_TREND` (`year_month`), `VW_REGION_PERFORMANCE` (`region`), and `VW_CATEGORY_PERFORMANCE` (`category`, `sub_category`) are already aggregated above order-line grain, which would create many-to-many relationships against `VW_SALES_DETAIL`.
- **Single-direction filter safety**: Connecting `VW_TOP_PRODUCTS` (`product_key`) to `VW_SALES_DETAIL` would invite confusion between static pre-computed columns (`VW_TOP_PRODUCTS[total_sales]`, unaffected by Date/Region slicers) and dynamic DAX measures (`[Total Sales]`, filtered by all slicers). Keeping all 5 summary views disconnected ensures interactive visuals always evaluate DAX measures against `VW_SALES_DETAIL`, while summary views remain available solely for static SQL cross-checking.
- **Audit isolation**: `DQ_REJECTS` and `RECON_RESULT` hold quarantined or summary audit records that do not join to valid order lines in `VW_SALES_DETAIL`.

---

## 4. Hierarchies

Create these hierarchies in **Model view** (right-click parent field -> **Create hierarchy**):

1. **Date Hierarchy** (in `DIM_DATE`):
   - `year` -> `quarter` -> `month_name` *(sort `month_name` by `month_no`!)*
   - *(Also configure `DIM_DATE[year_month]` sorted ascending for clean `YYYY-MM` axis labels.)*
2. **Geography Hierarchy** (in `VW_SALES_DETAIL`):
   - **Active dataset drill-down**: `region` -> `country` (all 6 macro-regions and 38 countries are populated in `data.csv`).
   - **Full schema hierarchy**: `region` -> `country` -> `state` -> `city` *(Note: in `data.csv`, `state`, `city`, and `postal_code` are `NULL`, so drilling past `country` shows `(Blank)` on this dataset while remaining schema-ready for Superstore-style datasets.)*
3. **Product Hierarchy** (in `VW_SALES_DETAIL`):
   - `category` -> `sub_category` -> `product_name`
   - *(Note: because `data.csv` lacks product taxonomy columns, `category` = `"General Retail"` and `sub_category` = `"Unspecified"` are uniform placeholders; `product_name` / `product_id` provides the real SKU-level breakdown.)*

---

## 5. Date Table & Column Hygiene

- **Mark as Date Table**: Select `DIM_DATE` -> **Mark as date table** -> **`full_date`**.
- **Sort By Column**:
  - `DIM_DATE[month_name]` -> sort by `DIM_DATE[month_no]`
  - `DIM_DATE[year_month]` -> sort by `DIM_DATE[year]` / chronological order (already `YYYY-MM` lexical order)
- **Hide Foreign-Key & Technical Columns** in Report view (right-click -> **Hide**):
  - In `VW_SALES_DETAIL`: `sales_key`, `date_key`, `product_key`, `customer_key`, `region_key`, `source_row_id`, `load_batch_id`, `profit` (all `NULL` in `data.csv`)
  - In `DIM_DATE`: `date_key`
  - In `VW_CUSTOMER_SEGMENTS`: `customer_key`
