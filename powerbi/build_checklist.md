# Power BI Build Checklist

Follow these manual steps in order to build `powerbi/SalesPerformance.pbix` from the Phase 9 kit.

## 1. Environment & Oracle Connection (or CSV Fallback)
- [ ] Confirm Docker Oracle Free container is running and healthy (`docker compose ps`).
- [ ] Open installed **Power BI Desktop (`2.160.1233.0`, Windows 64-bit)**.
- [ ] Choose data source path:
  - **Path A (Live Oracle)**: Install **64-bit Oracle ODAC / ODP.NET** (not yet present under `C:\Program Files\Oracle`), then connect to `localhost:1521/FREEPDB1` (`SALES_DW`, Import mode) or paste [`powerbi/queries_oracle.pq`](queries_oracle.pq).
  - **Path B (Immediate CSV Fallback)**: Create text parameter `pProjectRoot` and paste [`powerbi/queries_csv_fallback.pq`](queries_csv_fallback.pq) into Power Query Blank Queries.

## 2. Import Tables & Views (`SALES_DW`)
- [ ] Load all 7 presentation views: `VW_SALES_DETAIL`, `VW_KPI_SUMMARY`, `VW_MONTHLY_TREND`, `VW_TOP_PRODUCTS`, `VW_REGION_PERFORMANCE`, `VW_CATEGORY_PERFORMANCE`, `VW_CUSTOMER_SEGMENTS`.
- [ ] Load supporting tables: `DIM_DATE`, `DQ_REJECTS`, `RECON_RESULT`.
- [ ] Open **Power Query Editor** and verify Whole Number, Decimal/Fixed Decimal, Date, and Text types per [`powerbi/README_powerbi.md`](README_powerbi.md), then click **Close & Apply**.

## 3. Data Model & Hierarchies
- [ ] Create active `1:*` single-direction relationship: `DIM_DATE[date_key]` -> `VW_SALES_DETAIL[date_key]`.
- [ ] Create active `1:*` single-direction relationship: `VW_CUSTOMER_SEGMENTS[customer_key]` -> `VW_SALES_DETAIL[customer_key]`.
- [ ] Confirm `VW_KPI_SUMMARY`, `VW_MONTHLY_TREND`, `VW_TOP_PRODUCTS`, `VW_REGION_PERFORMANCE`, `VW_CATEGORY_PERFORMANCE`, `DQ_REJECTS`, and `RECON_RESULT` remain **disconnected**.
- [ ] Mark `DIM_DATE` as **Date Table** using `DIM_DATE[full_date]`.
- [ ] Sort `DIM_DATE[month_name]` by `DIM_DATE[month_no]`.
- [ ] Hide technical/FK columns (`sales_key`, `date_key`, `product_key`, `customer_key`, `region_key`, `source_row_id`, `load_batch_id`, `profit`).
- [ ] Create **Date Hierarchy** (`year` -> `quarter` -> `month_name`), **Geography Hierarchy** (`region` -> `country` -> `state` -> `city`), and **Product Hierarchy** (`category` -> `sub_category` -> `product_name`).

## 4. Theme & DAX Measures
- [ ] Import [`powerbi/theme.json`](theme.json) (`SalesPerformanceCorporate`: `#FFFFFF` background, Navy `#17365D`, Blue `#2878B5`, Teal `#20A39E`, `Segoe UI`) via **View -> Themes -> Browse for themes**.
- [ ] Create all measures from [`powerbi/measures.dax`](measures.dax) inside `VW_SALES_DETAIL` (folders `01 Core KPIs`..`05 Reconciliation`) and `DQ_REJECTS` (`Rejected Rows (Recon)`, `Rejected Sales (Recon)`).
- [ ] Verify `Unique Customers` evaluates to `4,371` (excluding `"UNKNOWN"`) and `Return Rate %` evaluates to `1.73%` (`9,251 / 534,129`).

## 5. Report Pages & Interactivity
- [ ] Build **Page 1 — Executive Overview** (6 KPI cards, monthly trend with MoM% + drill-down, sales by region, top 10 products, sales composition).
- [ ] Build **Page 2 — Regional & Category Analysis** (Geography drill-down matrix, category treemap/bar, yearly regional comparison).
- [ ] Build **Page 3 — Product & Customer Analysis** (top 10 & bottom 10 products, customer type donut, spend quartile table).
- [ ] Build **Page 4 — Data Quality & Reconciliation** (recon cards, `RECON_RESULT` table, status summary, `DQ_REJECTS` by reason, region/month recon matrices).
- [ ] Build **Tooltip page** (`Tooltip — KPI Context`) and **Drill-through page** (`Order Line Detail`).
- [ ] Add 3+ synced slicers (`Region`, `Year/Month`, `Category`, optional `Customer Type`) across Pages 1–3 only (unsynced on Page 4).
- [ ] Create **Reset Filters** bookmark and button across Pages 1–3.

## 6. Reconciliation Verification & Save
- [ ] Save workbook as `powerbi/SalesPerformance.pbix`.
- [ ] Copy Page 4 card and matrix values into [`reports/powerbi_values.json`](../reports/powerbi_values.json).
- [ ] Re-run `python -m src.pipeline --stage recon` and confirm Power BI checks transition from `PENDING` to `PASS` in [`reports/reconciliation_report.md`](../reports/reconciliation_report.md).
- [ ] Capture screenshots per [`powerbi/screenshot_checklist.md`](screenshot_checklist.md) into `docs/images/`.
