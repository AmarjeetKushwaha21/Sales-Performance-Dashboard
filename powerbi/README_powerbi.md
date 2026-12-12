# Power BI Desktop Build Guide

This guide walks through connecting **Power BI Desktop (Windows)** to the live **Oracle Database (`SALES_DW` on `localhost:1521/FREEPDB1`)**, importing the verified views and calendar dimension, building the star-schema model, and preparing reconciliation values.

> **Important Scope Note:** Power BI `.pbix` binary files cannot be generated programmatically from Python. You will assemble and save `powerbi/SalesPerformance.pbix` manually using this guide and the other assets in `powerbi/`.

---

## 1. Prerequisites

1. **Power BI Desktop (64-bit, Windows)**
   - Verified installed on this workstation: **`Microsoft.MicrosoftPowerBIDesktop` (`2.160.1233.0`)**.
2. **Oracle Container Running & Healthy**
   - Verify Docker Oracle Free is running (`docker compose ps` shows `healthy`) and Phase 6/7 loads and views are present (`534,129` rows in `FACT_SALES` / `VW_SALES_DETAIL`).
3. **Oracle Client / ODAC Requirement (for Power BI Desktop)**
   - Unlike Python (`python-oracledb` thin mode), Power BI Desktop's native **Oracle database** connector requires **64-bit Oracle Data Access Components (ODAC) / Oracle Client** (matching your 64-bit Power BI Desktop architecture) installed on Windows.
   - **Workstation Audit Finding**: A Windows check confirmed `C:\Program Files\Oracle` and `HKLM:\SOFTWARE\Oracle` are **not currently present** (only the built-in legacy `OracleClient Data Provider` appears without 64-bit ODAC/ODP.NET).
   - If **Get Data -> Oracle database** displays *"The recommended provider ('Oracle.DataAccess.Client') is not installed"* or fails to connect:
     1. **Path A (Live Oracle)**: Install **64-bit Oracle ODAC / ODP.NET** from Oracle's official download page, restart Power BI Desktop, and use [`powerbi/queries_oracle.pq`](queries_oracle.pq).
     2. **Path B (Immediate CSV Fallback)**: Import the verified local CSV datasets immediately using [`powerbi/queries_csv_fallback.pq`](queries_csv_fallback.pq) (`data/processed/sales_clean.csv`, `data/quarantine/rejects.csv`, `reports/sql_outputs/*.csv`) with identical column names and DAX measures while keeping Oracle `SALES_DW` as the primary architecture.

---

## 2. Connect to Oracle Database (`SALES_DW`)

1. Open Power BI Desktop -> **Home -> Get data -> Database -> Oracle database -> Connect**.
2. Enter **Server**:
   ```text
   localhost:1521/FREEPDB1
   ```
   *(If you configured Oracle XE 21c via `.env`, use `localhost:1521/XEPDB1` instead.)*
3. Choose **Data Connectivity mode**: **`Import`** (recommended for full DAX time-intelligence support and fast in-memory slicing across 534k rows).
4. Click **OK**.
5. When prompted for credentials, select **Database** authentication:
   - **User name**: `SALES_DW`
   - **Password**: Enter the `ORACLE_PASSWORD` value from your local `.env` file (never store passwords inside docs or Git).
   - **Select which level to apply these settings to**: `localhost:1521/FREEPDB1`.
6. Click **Connect**.

---

## 3. Load Required Views & Tables

In the **Navigator** window, expand schema **`SALES_DW`** and select:

### Required Presentation Views (`VW_*`)
1. `VW_SALES_DETAIL` (`534,129` rows — primary order-line fact view)
2. `VW_KPI_SUMMARY` (`1` row — Oracle baseline KPI snapshot)
3. `VW_MONTHLY_TREND` (`13` rows — monthly SQL trend reference)
4. `VW_TOP_PRODUCTS` (`3,938` rows — product ranking & share reference)
5. `VW_REGION_PERFORMANCE` (`6` rows — regional summary reference)
6. `VW_CATEGORY_PERFORMANCE` (`1` row — category summary reference)
7. `VW_CUSTOMER_SEGMENTS` (`4,372` rows — customer `NTILE(4)` quartiles & cohorts)

### Required Supporting Tables (for Time Intelligence & Page 4 Audit)
8. `DIM_DATE` (`374` continuous calendar days `2010-12-01` to `2011-12-09` — required for DAX `SAMEPERIODLASTYEAR` and `DATEADD` time intelligence)
9. `DQ_REJECTS` (`7,780` rows — quarantine records by `reject_reason` for Page 4)
10. `RECON_RESULT` (Oracle reconciliation check history for Page 4)

Click **Transform Data** to verify data types before loading.

---

## 4. Verify Data Types in Power Query

Confirm the following column types in **Power Query Editor** (especially on `VW_SALES_DETAIL` and `DIM_DATE`), then click **Close & Apply**:

| Table / View | Column(s) | Required Power BI Type |
|---|---|---|
| `DIM_DATE` | `date_key`, `year`, `quarter`, `month_no`, `week_of_year`, `is_weekend` | Whole Number |
| `DIM_DATE` | `full_date` | Date |
| `VW_SALES_DETAIL` | `sales_key`, `order_line_no`, `date_key`, `product_key`, `customer_key`, `region_key`, `source_row_id`, `is_return_flag` | Whole Number |
| `VW_SALES_DETAIL` | `quantity`, `unit_price`, `discount`, `sales_amount` | Decimal Number (or Fixed Decimal Number for `sales_amount`) |
| `VW_SALES_DETAIL` | `full_date` | Date |
| `VW_SALES_DETAIL` | `order_id`, `year_month`, `product_id`, `product_name`, `category`, `sub_category`, `customer_id`, `segment`, `region`, `country` | Text |
| `VW_CUSTOMER_SEGMENTS` | `customer_key`, `spend_quartile` | Whole Number |
| `DQ_REJECTS` | `reject_id`, `source_row_id` | Whole Number |
| `DQ_REJECTS` | `sales_amount` | Decimal Number |

> **Important:** Because `data.csv` does not include `profit` or `cost`, `profit` is `NULL` across all rows. Do not convert `profit` into a dummy zero or build profit visuals.

---

## 5. Configure Data Model & Mark Date Table

Follow [`powerbi/data_model.md`](data_model.md) in **Model view**:
1. Create the single-direction `1:*` relationships (`DIM_DATE[date_key] -> VW_SALES_DETAIL[date_key]` and `VW_CUSTOMER_SEGMENTS[customer_key] -> VW_SALES_DETAIL[customer_key]`).
2. Keep pre-aggregated views (`VW_KPI_SUMMARY`, `VW_MONTHLY_TREND`, `VW_TOP_PRODUCTS`, `VW_REGION_PERFORMANCE`, `VW_CATEGORY_PERFORMANCE`) and audit tables (`DQ_REJECTS`, `RECON_RESULT`) **disconnected**.
3. Right-click **`DIM_DATE`** -> **Mark as date table** -> choose **`full_date`**.
4. Hide surrogate FK columns (`date_key`, `product_key`, `customer_key`, `region_key`, `sales_key`, `source_row_id`) from Report view.
5. Create the Date, Geography, and Product hierarchies specified in [`powerbi/data_model.md`](data_model.md).

---

## 6. Recommended Build Sequence

1. Import theme [`powerbi/theme.json`](theme.json) via **View -> Themes -> Browse for themes**.
2. Create all DAX measures from [`powerbi/measures.dax`](measures.dax) in the specified tables and display folders.
3. Build Pages 1–4, tooltips page, synced slicers, and Reset Filters bookmark per [`powerbi/report_layout_spec.md`](report_layout_spec.md).
4. Save the workbook as `powerbi/SalesPerformance.pbix`.
5. Capture Page 4 reconciliation values into [`reports/powerbi_values.json`](../reports/powerbi_values.json) and re-run:
   ```powershell
   python -m src.pipeline --stage recon
   ```
6. Capture screenshots per [`powerbi/screenshot_checklist.md`](screenshot_checklist.md) into `docs/images/`.

---

## 7. Refresh Instructions

Whenever `python -m src.pipeline --stage clean` and `--stage load` are re-run against Oracle:
1. Open `powerbi/SalesPerformance.pbix` in Power BI Desktop.
2. Click **Home -> Refresh**.
3. Verify Page 4 **Data Quality & Reconciliation** numbers match [`reports/reconciliation_report.md`](../reports/reconciliation_report.md).
4. Save the `.pbix` file.

---

## 8. Power BI Automation Investigation (Phase 12 Audit)

An environment audit checked the local workstation for Power BI Desktop automation options:
- **Installed Power BI Desktop**: Microsoft Store package `Microsoft.MicrosoftPowerBIDesktop` (`2.160.1233.0`), which supports **Power BI Project (`.pbip`) + TMDL** format inside the desktop application.
- **Third-Party CLI Tools**: `pbi-tools` and `tabular-editor` are not installed on this machine.
- **Oracle ODAC Status**: `C:\Program Files\Oracle` and `HKLM:\SOFTWARE\Oracle` are absent on this machine, so Path A live Oracle refresh requires installing 64-bit ODAC first.
- **Programmatic `.pbix` / Unverified `.pbip` Limitation**: Microsoft Power BI Desktop does **not** provide a headless CLI or supported local API to build a `.pbix` binary from scratch, inject Oracle `SALES_DW` Database credentials, or refresh/save reports without interactive GUI execution. Rather than shipping unvalidated hand-written PBIP/TMDL files that have not been opened in Power BI Desktop, this kit provides verified Power Query M scripts ([`powerbi/queries_oracle.pq`](queries_oracle.pq) and [`powerbi/queries_csv_fallback.pq`](queries_csv_fallback.pq)).
- **Recommended Workflow**:
  1. Connect Power BI Desktop manually via Path A (`queries_oracle.pq` after 64-bit ODAC install) or Path B (`queries_csv_fallback.pq` immediately), apply [`powerbi/theme.json`](theme.json) and [`powerbi/measures.dax`](measures.dax), and save as `powerbi/SalesPerformance.pbix`.
  2. Optionally use **File -> Save as -> Power BI Project (`.pbip`)** inside Power BI Desktop if you want text-based TMDL/PBIR version control verified directly by Desktop `2.160.1233.0`.
