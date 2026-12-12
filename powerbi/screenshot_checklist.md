# Power BI Screenshot Checklist

Save all captured screenshots into `docs/images/` using the exact filenames below so [`README.md`](../README.md) and [`docs/acceptance_checklist.md`](../docs/acceptance_checklist.md) can link to them cleanly in Phases 11–12.

| # | Filename (`docs/images/...`) | What to Capture | Acceptance Criterion Supported |
|---|---|---|---|
| 1 | `01_oracle_connection.png` | Power BI **Oracle database** dialog (`localhost:1521/FREEPDB1`, Import mode) and Navigator showing `SALES_DW` views loaded | Oracle -> Power BI integration |
| 2 | `02_power_query_tables.png` | Power Query Editor / Fields pane showing all 7 `VW_*` views + `DIM_DATE`, `DQ_REJECTS`, `RECON_RESULT` | Views & schema verification |
| 3 | `03_data_model_erd.png` | Power BI **Model view** showing `1:*` single-direction relationships (`DIM_DATE` & `VW_CUSTOMER_SEGMENTS` -> `VW_SALES_DETAIL`), hidden FKs, and hierarchies | Star-schema modeling |
| 4 | `04_dax_measures.png` | Fields pane expanded showing Display Folders (`01 Core KPIs`..`05 Reconciliation`) and formula bar for a core measure (e.g., `Sales MoM %` or `Region Share %`) | DAX implementation |
| 5 | `05_page1_executive_overview.png` | **Page 1 — Executive Overview** full canvas showing Corporate theme (`#17365D` / `#2878B5` / `#20A39E`), 6 KPI cards, monthly trend + MoM%, regional bar, top 10 products, and synced slicers | `>= 5 KPIs`, `>= 3 slicers`, Top 10 & Monthly trend |
| 6 | `06_page2_regional_drilldown.png` | **Page 2 — Regional & Category** showing Geography matrix **drilled down** (`Region > Country`, e.g., `Europe` expanded to Germany/France/EIRE/etc.) and synced slicers | Drill-down works + regional breakdown |
| 7 | `07_page3_product_customer.png` | **Page 3 — Product & Customer** showing top/bottom products, customer type donut, and `Q1`–`Q4` spend quartile table | Product & customer analysis |
| 8 | `08_page4_dq_reconciliation.png` | **Page 4 — Data Quality & Reconciliation** showing `534,129` rows, `9,748,131.07` total sales, `7,780` rejects by reason, and `RECON_RESULT` status | Cross-system reconciliation in BI |
| 9 | `09_reconciliation_pass.png` | Terminal or `reports/reconciliation_report.md` excerpt after filling `powerbi_values.json` and re-running `--stage recon` showing Power BI `PASS` | Row counts & total sales reconcile (`<= 0.1%`) |
