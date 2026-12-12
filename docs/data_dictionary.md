# Data Dictionary

> **Verified in Phase 2/3** from [`reports/profiling_raw.json`](../reports/profiling_raw.json), [`reports/baseline.json`](../reports/baseline.json), and [`config/column_mapping.yaml`](../config/column_mapping.yaml).

## 1. Source Dataset Metadata (Observed)

- **Source File**: `data/raw/data.csv`
- **Encoding**: `ISO-8859-1`
- **Raw Row Count**: `541,909`
- **Raw Column Count**: `8`
- **Baseline Total Sales (`computed:Quantity*UnitPrice`)**: `9,747,747.93`
- **Baseline Total Quantity**: `5,176,450`
- **Date Range (`InvoiceDate`)**: `2010-12-01 08:26:00` to `2011-12-09 12:50:00` (`%m/%d/%Y %H:%M`, 0 parse failures)

## 2. Observed Raw Columns

| Raw Column | Raw Dtype | Null Count | Null % | Distinct Non-Null | Notes from Profiling |
|---|---|---:|---:|---:|---|
| `InvoiceNo` | `str` | 0 | 0.00% | 25,900 | `532,618` numeric, `9,291` non-numeric (`C`-prefixed cancellations / `A` adjustments). |
| `StockCode` | `str` | 0 | 0.00% | 4,070 | Product/SKU code (`487,036` numeric, `54,873` alphanumeric). |
| `Description` | `str` | 1,454 | 0.27% | 4,223 | Product description; imputed to `"Unknown Product"` when null. |
| `Quantity` | `int64` | 0 | 0.00% | 722 | Range `-80,995` to `80,995`; `10,624` negative rows (returns/adjustments), `0` zeros. |
| `InvoiceDate` | `str` | 0 | 0.00% | 23,260 | 100% parseable under `%m/%d/%Y %H:%M`. |
| `UnitPrice` | `float64` | 0 | 0.00% | 1,630 | Range `-11,062.06` to `38,970.00`; `2` negative rows, `2,515` zero-price rows. |
| `CustomerID` | `float64` | 135,080 | 24.93% | 4,372 | Range `12346` to `18287`; imputed to `"UNKNOWN"` when null. |
| `Country` | `str` | 0 | 0.00% | 38 | Top: `United Kingdom` (`495,478`), `Germany` (`9,495`), `France` (`8,557`), `EIRE` (`8,196`). |

## 3. Canonical Star-Schema Mapping

| Canonical Column | Target Oracle Table(s) | Target Data Type | Nullable | Mapped Raw Column / Derivation | Business Meaning / Cleaning Rule |
|---|---|---|---|---|---|
| `source_row_id` | `STG_SALES_RAW`, `FACT_SALES` | `NUMBER(10)` | No | Derived (`1..541909`) | 1-based source row lineage number. |
| `order_id` | `FACT_SALES` | `VARCHAR2(50)` | No | `InvoiceNo` | Transaction/invoice identifier (`C`-prefixed -> `is_return_flag = 1`). |
| `order_line_no` | `FACT_SALES` | `NUMBER(10)` | No | Derived per `order_id` | Deterministic line sequence (`1, 2, ...`) within each `order_id`. |
| `order_date` | `FACT_SALES` -> `DIM_DATE` | `TIMESTAMP` / `DATE` | No | `InvoiceDate` | Parsed using `%m/%d/%Y %H:%M` (`dayfirst = false`). |
| `year`, `month`, `year_month` | `DIM_DATE` (via `date_key`) | `NUMBER` / `VARCHAR2(7)` | No | Derived from `order_date` | Calendar attributes (`YYYY-MM` for monthly trend). |
| `product_id` | `DIM_PRODUCT`, `FACT_SALES` | `VARCHAR2(50)` | No | `StockCode` | SKU / product identifier. |
| `product_name` | `DIM_PRODUCT` | `VARCHAR2(255)` | No | `Description` | Trimmed product description; nulls imputed to `"Unknown Product"`. |
| `category` | `DIM_PRODUCT` | `VARCHAR2(100)` | No | Default (`"General Retail"`) | Placeholder category when absent from raw CSV. |
| `sub_category` | `DIM_PRODUCT` | `VARCHAR2(100)` | No | Default (`"Unspecified"`) | Placeholder sub-category when absent from raw CSV. |
| `customer_id` | `DIM_CUSTOMER`, `FACT_SALES` | `VARCHAR2(50)` | No | `CustomerID` | Normalized integer string (`17315`); nulls imputed to `"UNKNOWN"`. |
| `customer_name` | `DIM_CUSTOMER` | `VARCHAR2(150)` | Yes | Absent in `data.csv` | Nullable in `DIM_CUSTOMER`. |
| `segment` | `DIM_CUSTOMER` | `VARCHAR2(50)` | No | Default (`"Unknown"`) | Customer segment placeholder when absent. |
| `region` | `DIM_REGION`, `FACT_SALES` | `VARCHAR2(100)` | No | Derived from `Country` | Normalized via `config.yaml` (`United Kingdom`, `Europe`, `Asia-Pacific`, `Middle East & Africa`, `Americas`, `Unknown`). |
| `country` | `DIM_REGION` | `VARCHAR2(100)` | No | `Country` | Source country name (trimmed). |
| `state`, `city`, `postal_code` | `DIM_REGION` | `VARCHAR2(...)` | Yes | Absent in `data.csv` | Nullable geography drill-down attributes. |
| `quantity` | `FACT_SALES` | `NUMBER(12,2)` | No | `Quantity` | Units per line (negative retained with `is_return_flag = 1`). |
| `unit_price` | `FACT_SALES` | `NUMBER(12,4)` | No | `UnitPrice` | Unit price (`<= 0` quarantined with `BAD_AMOUNT`). |
| `discount` | `FACT_SALES` | `NUMBER(6,4)` | No | Default (`0.0`) | Fractional discount (`0.0` when absent). |
| `sales_amount` | `FACT_SALES` | `NUMBER(18,2)` | No | Derived (`quantity * unit_price * (1 - discount)`) | Rounded to 2 decimal places. |
| `profit` | `FACT_SALES` | `NUMBER(18,2)` | Yes | Absent in `data.csv` | Nullable; `Profit Margin %` inactive for datasets without `profit`. |
| `is_return_flag` | `FACT_SALES` | `NUMBER(1)` | No | Derived (`0` or `1`) | `1` when `order_id` starts with `C`/`RET`, `quantity < 0`, or `sales_amount < 0`. |
| `is_outlier_flag` | `STG_SALES_RAW` | `NUMBER(1)` | No | Derived (`0` or `1`) | IQR outlier flag (`1.5 * IQR`); flag-only, never rejected. |
