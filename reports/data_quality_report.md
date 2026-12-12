# Data Quality Report

- **Source file**: `data.csv` (`ISO-8859-1`)
- **Report generated (UTC)**: `2026-12-10T19:16:38.383882+00:00`
- **Cleaning run timestamp (UTC)**: `2026-12-10T19:06:46.743005+00:00`
- **Bridge Identity (Rows)**: `PASS` (`541,909 = 534,129 + 7,780`)
- **Bridge Identity (Sales)**: `PASS` (`9747747.93 = 9748131.07 + (-383.14) + 0.00`)

---

## 1. Data Quality Scorecard

| Dimension | Before (%) | After (%) | Change | Calculation Basis |
|---|---:|---:|---:|---|
| **Completeness** | 96.85% | 100.00% | +3.15 pp | Non-null cells / total cells across the 8 source-mapped columns |
| **Uniqueness** | 99.03% | 100.00% | +0.97 pp | (Rows - exact duplicate extra rows) / total rows |
| **Validity** | 99.54% | 100.00% | +0.46 pp | (Rows - invalid date/null/amount rows) / total rows |
| **Consistency** | 99.92% | 100.00% | +0.08 pp | Before: non-unmapped region rows / total rows; After: rows matching canonical region & recomputed sales |

![Data Quality Scorecard](figures/dq_scorecard.png)

---

## 2. Before vs After Data Quality Metrics

| Metric | Before (Raw CSV) | After (Clean CSV) | Notes |
|---|---:|---:|---|
| Row count | 541,909 | 534,129 | 7,780 rows quarantined (`100%` accounted for) |
| Overall null % (8 source-mapped columns) | 3.15% | 0.00% | Imputed `product_name` (`1,454`) & `customer_id` (`135,080`) |
| Exact duplicate extra rows | 5,268 | 0 | Quarantined under `DUP_EXACT` |
| Negative `quantity` rows | 10,624 | 9,251 | Retained as returns (`is_return_flag = 1`) when `unit_price > 0` |
| Negative `unit_price` rows | 2 | 0 | Quarantined under `BAD_AMOUNT` |
| Zero `unit_price` rows | 2,515 | 0 | Quarantined under `BAD_AMOUNT` |
| Unparseable `order_date` rows | 0 | 0 | All raw dates parsed via `%m/%d/%Y %H:%M` |
| Distinct `country` / macro-`region` | 38 countries | 38 countries / 6 macro-regions | `442` rows (`Unspecified`) mapped to `Unknown` |
| Flagged IQR sales outliers | — | 45,114 | Flag-only (`is_outlier_flag = 1`), zero rows dropped |
| Total net sales | 9747747.93 | 9748131.07 | Positive sales `10642110.80` + returns `-893979.73` |

### Column-Level Null Comparison (8 Source-Mapped Columns)

| Raw Column | Canonical Column | Raw Nulls | Raw Null % | Clean Nulls | Clean Null % |
|---|---|---:|---:|---:|---:|
| `InvoiceNo` | `order_id` | 0 | 0.00% | 0 | 0.00% |
| `StockCode` | `product_id` | 0 | 0.00% | 0 | 0.00% |
| `Description` | `product_name` | 1,454 | 0.27% | 0 | 0.00% |
| `Quantity` | `quantity` | 0 | 0.00% | 0 | 0.00% |
| `InvoiceDate` | `order_date` | 0 | 0.00% | 0 | 0.00% |
| `UnitPrice` | `unit_price` | 0 | 0.00% | 0 | 0.00% |
| `CustomerID` | `customer_id` | 135,080 | 24.93% | 0 | 0.00% |
| `Country` | `country` | 0 | 0.00% | 0 | 0.00% |

![Null Percentage by Column](figures/null_percentage_by_column.png)

---

## 3. Sales & Row Bridge Verification

| Stage | Row Count | Total Sales | Status |
|---|---:|---:|---|
| Raw CSV (`baseline.json`) | 541,909 | 9747747.93 | Baseline |
| Clean CSV (`sales_clean.csv`) | 534,129 | 9748131.07 | Validated |
| Quarantine CSV (`rejects.csv`) | 7,780 | -383.14 | Quarantined |
| Documented Adjustments | 0 | 0.00 | Rounding / recompute delta |

![Sales Before vs After Cleaning](figures/sales_before_vs_after.png)

---

## 4. Rejects by Reason & Masked Examples

| Reject Reason | Rejected Rows | % of Raw Rows | Sales Value |
|---|---:|---:|---:|
| `BAD_AMOUNT` | 2,512 | 0.46% | -22124.12 |
| `DUP_EXACT` | 5,268 | 0.97% | 21740.98 |

![Rejects by Reason](figures/rejects_by_reason.png)

### Sample Quarantined Rows (Up to 5 per Reason, Personal Data Masked)

#### `BAD_AMOUNT` (showing up to 5 examples; `customer_id` masked)

| source_row_id | reject_reason | order_id | order_date | product_id | quantity | unit_price | sales_amount | customer_id | country |
|---|---|---|---|---|---|---|---|---|---|
| `623` | `BAD_AMOUNT` | `536414` | `2010-12-01 11:52:00` | `22139` | `56` | `0.0` | `0.0` | `UNKNOWN` | `United Kingdom` |
| `1971` | `BAD_AMOUNT` | `536545` | `2010-12-01 14:32:00` | `21134` | `1` | `0.0` | `0.0` | `UNKNOWN` | `United Kingdom` |
| `1972` | `BAD_AMOUNT` | `536546` | `2010-12-01 14:33:00` | `22145` | `1` | `0.0` | `0.0` | `UNKNOWN` | `United Kingdom` |
| `1973` | `BAD_AMOUNT` | `536547` | `2010-12-01 14:33:00` | `37509` | `1` | `0.0` | `0.0` | `UNKNOWN` | `United Kingdom` |
| `1988` | `BAD_AMOUNT` | `536549` | `2010-12-01 14:34:00` | `85226A` | `1` | `0.0` | `0.0` | `UNKNOWN` | `United Kingdom` |

#### `DUP_EXACT` (showing up to 5 examples; `customer_id` masked)

| source_row_id | reject_reason | order_id | order_date | product_id | quantity | unit_price | sales_amount | customer_id | country |
|---|---|---|---|---|---|---|---|---|---|
| `518` | `DUP_EXACT` | `536409` | `2010-12-01 11:45:00` | `21866` | `1` | `1.25` | `1.25` | `***08` | `United Kingdom` |
| `528` | `DUP_EXACT` | `536409` | `2010-12-01 11:45:00` | `22866` | `1` | `2.1` | `2.1` | `***08` | `United Kingdom` |
| `538` | `DUP_EXACT` | `536409` | `2010-12-01 11:45:00` | `22900` | `1` | `2.95` | `2.95` | `***08` | `United Kingdom` |
| `540` | `DUP_EXACT` | `536409` | `2010-12-01 11:45:00` | `22111` | `1` | `4.95` | `4.95` | `***08` | `United Kingdom` |
| `556` | `DUP_EXACT` | `536412` | `2010-12-01 11:49:00` | `22327` | `1` | `2.95` | `2.95` | `***20` | `United Kingdom` |

---

## 5. Cleaning Rules & Configuration Applied

| Rule Category | Config Key | Active Value | Behavior |
|---|---|---|---|
| Date parsing | `cleaning.date_formats`, `dayfirst` | `['%m/%d/%Y %H:%M', '%d/%m/%Y %H:%M', '%Y-%m-%d %H:%M:%S', '%Y-%m-%d', '%m/%d/%Y', '%d/%m/%Y', '%Y/%m/%d', '%m-%d-%Y', '%d-%m-%Y']`, `dayfirst=False` | Rejects unparseable or `< 2010-01-01` as `BAD_DATE`; future dates (`allow_future_dates=False`) as `FUTURE_DATE` |
| Critical nulls | `cleaning.critical_columns` | `['order_id', 'order_date', 'product_id', 'region', 'sales_amount', 'quantity']` | Missing critical attributes quarantined as `NULL_CRITICAL` |
| Imputations | `cleaning.imputations` | `{'product_name': 'Unknown Product', 'customer_id': 'UNKNOWN', 'segment': 'Unknown', 'category': 'General Retail', 'sub_category': 'Unspecified', 'discount': 0.0, 'country': 'Unknown'}` | Imputed non-critical attributes and missing taxonomy columns |
| Deduplication | `cleaning.business_key` | `['order_id', 'order_line_no']` | Exact full-row duplicates quarantined as `DUP_EXACT`; key conflicts as `DUP_KEY` |
| Negative / invalid amounts | `negative_amount_policy`, `reject_non_positive_unit_price` | `flag_as_return`, `reject_non_positive_unit_price=True` | `unit_price <= 0` or `quantity == 0` quarantined as `BAD_AMOUNT`; negative qty / `C`-prefixed orders flagged `is_return_flag = 1` |
| Outlier detection | `cleaning.outlier_detection` | `{'enabled': True, 'method': 'iqr', 'iqr_multiplier': 1.5}` | IQR (`1.5x`) for `n >= 4`, MAD Modified Z-score (`> 3.5`) for `n = 3`; flag-only (`is_outlier_flag`) |
| Region normalization | `region_normalization.canonical_regions` | `10 canonical regions`, fallback `Unknown` | Mapped `38` countries via `column_mapping.yaml` (`country`) and aliases |

---

## 6. Assumptions & Residual Risks

1. **Anonymous Customer Share (`135,080` rows / `24.93%`)**: Missing `customer_id` rows were imputed to `"UNKNOWN"` rather than dropped, preserving revenue reconciliation. Customer-level metrics (`Unique Customers`, quartile analysis) must distinguish `"UNKNOWN"` from identified customers.
2. **Absent Product & Customer Taxonomy Columns**: Because `data.csv` lacks `category`, `sub_category`, and `segment`, default placeholders (`"General Retail"`, `"Unspecified"`, `"Unknown"`) are assigned via `config/config.yaml`. Category drill-downs reflect single-category placeholders unless enriched externally.
3. **Absent `profit` Column**: `data.csv` does not include cost or profit, so `Profit Margin %` remains inactive.
4. **Retained Returns (`9,251` rows)**: Under `negative_amount_policy = flag_as_return`, returns/credit lines remain in clean data with `is_return_flag = 1` and negative `sales_amount` (`-893979.73`), so `Total Sales` represents **net** revenue.
5. **Unmapped Region (`442` rows)**: Raw region values (`Unspecified`) mapped to `region = "Unknown"`. 
6. **Flagged Outliers (`45,114` rows)**: Wholesale/bulk line items exceeding `1.5 * IQR` are flagged (`is_outlier_flag = 1`) and kept in clean sales so total revenue matches source baseline.
