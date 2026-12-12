# Entity-Relationship Diagram (Star Schema)

## 1. Warehouse Star Schema (`SALES_DW`)

Grain of `FACT_SALES`: **one order line** (`order_id`, `order_line_no`).

```mermaid
erDiagram
    DIM_DATE ||--o{ FACT_SALES : "date_key"
    DIM_PRODUCT ||--o{ FACT_SALES : "product_key"
    DIM_CUSTOMER ||--o{ FACT_SALES : "customer_key"
    DIM_REGION ||--o{ FACT_SALES : "region_key"

    DIM_DATE {
        NUMBER(8) date_key PK "YYYYMMDD"
        DATE full_date UK
        NUMBER(4) year
        NUMBER(1) quarter "1..4"
        NUMBER(2) month_no "1..12"
        VARCHAR2(20) month_name
        VARCHAR2(7) year_month "YYYY-MM"
        NUMBER(2) week_of_year
        VARCHAR2(15) day_of_week
        NUMBER(1) is_weekend "0 or 1"
    }

    DIM_PRODUCT {
        NUMBER product_key PK "Identity"
        VARCHAR2(50) product_id UK "StockCode"
        VARCHAR2(500) product_name
        VARCHAR2(100) category
        VARCHAR2(100) sub_category
    }

    DIM_CUSTOMER {
        NUMBER customer_key PK "Identity"
        VARCHAR2(50) customer_id UK "UNKNOWN if null"
        VARCHAR2(200) customer_name "Nullable"
        VARCHAR2(50) segment
    }

    DIM_REGION {
        NUMBER region_key PK "Identity"
        VARCHAR2(100) region UK "Macro-region"
        VARCHAR2(100) country UK
        VARCHAR2(100) state UK "Nullable"
        VARCHAR2(100) city UK "Nullable"
        VARCHAR2(30) postal_code UK "Nullable"
    }

    FACT_SALES {
        NUMBER sales_key PK "Identity"
        VARCHAR2(50) order_id UK "Composite UK w/ order_line_no"
        NUMBER(10) order_line_no UK
        NUMBER(8) date_key FK
        NUMBER product_key FK
        NUMBER customer_key FK
        NUMBER region_key FK
        NUMBER(12_2) quantity "CHECK > 0 or return"
        NUMBER(12_4) unit_price "CHECK > 0"
        NUMBER(6_4) discount "0..1"
        NUMBER(18_2) sales_amount "CHECK >= 0 or return"
        NUMBER(18_2) profit "Nullable"
        NUMBER(1) is_return_flag "0 or 1"
        NUMBER(10) source_row_id
        VARCHAR2(64) load_batch_id
    }
```

## 2. Staging, Quarantine, and Audit Tables

```mermaid
erDiagram
    STG_SALES_RAW {
        NUMBER(10) source_row_id
        VARCHAR2(50) order_id
        NUMBER(10) order_line_no
        TIMESTAMP order_date
        VARCHAR2(50) product_id
        VARCHAR2(50) customer_id
        VARCHAR2(100) region
        VARCHAR2(100) country
        NUMBER(12_2) quantity
        NUMBER(12_4) unit_price
        NUMBER(18_2) sales_amount
        NUMBER(1) is_return_flag
        NUMBER(1) is_outlier_flag
        VARCHAR2(64) load_batch_id
        TIMESTAMP loaded_at
    }

    DQ_REJECTS {
        NUMBER reject_id PK "Identity"
        NUMBER(10) source_row_id
        VARCHAR2(50) reject_reason
        VARCHAR2(100) order_id
        VARCHAR2(100) order_date
        NUMBER(18_2) sales_amount
        VARCHAR2(64) load_batch_id
        TIMESTAMP loaded_at
    }

    ETL_RUN_LOG {
        NUMBER run_id PK "Identity"
        VARCHAR2(64) load_batch_id
        VARCHAR2(50) stage_name
        TIMESTAMP started_at
        TIMESTAMP ended_at
        VARCHAR2(20) status "RUNNING|SUCCESS|FAILED"
        NUMBER(12) rows_read
        NUMBER(12) rows_loaded
        NUMBER(12) rows_failed
    }

    RECON_RESULT {
        NUMBER recon_id PK "Identity"
        TIMESTAMP run_timestamp
        VARCHAR2(64) load_batch_id
        VARCHAR2(100) check_scope
        VARCHAR2(150) check_name
        VARCHAR2(100) bucket_key
        VARCHAR2(50) source_stage
        VARCHAR2(50) target_stage
        NUMBER(12) source_row_count
        NUMBER(12) target_row_count
        NUMBER(18_2) source_total_sales
        NUMBER(18_2) target_total_sales
        NUMBER(18_2) diff_amount
        NUMBER(10_6) diff_pct
        VARCHAR2(20) status "PASS|FAIL|PENDING"
    }
```

## 3. Exporting `docs/erd.png`

If Mermaid CLI (`mmdc`) is installed locally, export the PNG diagram with:

```powershell
npx -y @mermaid-js/mermaid-cli -i docs/erd.md -o docs/erd.png
```
