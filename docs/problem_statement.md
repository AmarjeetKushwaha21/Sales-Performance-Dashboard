# Problem Statement — Retail & E-Commerce Sales Performance Dashboard

## 1. Business Context

Retail and e-commerce leadership currently relies on raw transactional CSV exports for sales reporting. These source files suffer from recurring data-quality defects—missing identifiers or dates, duplicate order lines, negative or non-numeric amounts, mixed date formats (`dd/mm/yyyy` vs `mm/dd/yyyy`), and inconsistent regional labels. As a result, regional and category teams report conflicting revenue totals, cannot reliably track month-over-month performance, and lack confidence that executive dashboards match source extracts.

This project establishes an audited, reproducible analytics pipeline—from raw Kaggle CSV ingestion through Python (`pandas`) validation and quarantine, into an **Oracle Database** star schema, and finally to a **Power BI** executive dashboard—with automated row-count and revenue reconciliation across all three layers.

## 2. Stakeholders & Personas

| Stakeholder | Role / Decision Needs | Primary Dashboard Usage |
|---|---|---|
| **Head of Sales / Executive Leadership** | Needs a single, reconciled view of total revenue, order volume, average order value, and growth trajectory across the business. | Executive Overview KPI cards, monthly sales trend, MoM growth %, and top-10 product concentration. |
| **Regional Managers** | Need to compare performance across regions, states, and cities; identify underperforming territories; and track regional share of total revenue. | Regional & Category page, Geography hierarchy drill-down (`Region > State > City`), and Region slicers. |
| **Category & Merchandising Managers** | Need visibility into category/sub-category revenue mix, top/bottom performing SKUs, unit volumes, discounting/margin impacts, and return patterns. | Product & Customer page, Category treemap/bar charts, Top-10 SKU rankings, and customer segment breakdowns. |
| **Data & Analytics Engineering / Finance** | Need full lineage, zero silent row drops, and proof that dashboard numbers reconcile within 0.1% (target 0.00%) of cleaned source records. | Quarantine reports, Oracle audit tables (`ETL_RUN_LOG`, `RECON_RESULT`), and Data Quality & Reconciliation page. |

## 3. Key Business Questions Answered

1. **Overall Performance**: What are total sales, total orders, units sold, unique customers, and average order value (AOV) across the reporting period?
2. **Temporal Trends & Seasonality**: How do sales evolve month over month (`MoM %`), what is the cumulative running total, and when do seasonal peaks and troughs occur?
3. **Regional Contribution**: Which regions, states, and cities drive the largest share of revenue, and how do regional rankings shift year over year?
4. **Product & Category Performance**: Which top 10 products and categories account for the majority of sales (Pareto concentration), and which SKUs lag behind?
5. **Customer Value & Segments**: How are sales distributed across customer segments and spending quartiles?
6. **Returns & Margins**: What share of orders/sales are returns or cancellations (if present), and what is overall profit margin (if cost/profit is present)?
7. **Data Trust & Reconciliation**: How many raw rows were cleaned vs quarantined, why were rows rejected, and do CSV, Oracle `FACT_SALES`, and Power BI match on row counts and total sales?

## 4. Scope & Out-of-Scope

### In Scope
- Ingestion and profiling of a single Kaggle retail/e-commerce CSV placed in `data/raw/`.
- Config-driven `pandas` cleaning with explicit quarantine (`data/quarantine/rejects.csv`) and reason codes (`NULL_CRITICAL`, `DUP_EXACT`, `DUP_KEY`, `BAD_DATE`, `FUTURE_DATE`, `NEG_AMOUNT`, `BAD_AMOUNT`).
- Oracle Database star schema (`DIM_DATE`, `DIM_PRODUCT`, `DIM_CUSTOMER`, `DIM_REGION`, `FACT_SALES`), staging (`STG_SALES_RAW`), audit tables (`ETL_RUN_LOG`, `RECON_RESULT`), analytical SQL queries, and `VW_*` presentation views.
- Cross-system reconciliation verifying identical row counts and total sales within <= 0.1% overall, by region, and by month.
- Complete Power BI build kit (data model, DAX measures, 4-page layout specification with >= 5 KPIs, >= 3 synced slicers, and drill-downs, accessible theme, and step-by-step build checklist).
- Automated `pytest` unit suite and GitHub Actions CI (`ruff` + `pytest -m "not integration"`).

### Out of Scope
- Real-time streaming ingestion (pipeline operates in reproducible batch mode).
- Predictive demand forecasting or machine-learning price optimization models.
- Programmatic generation of the binary `.pbix` file or automated Power BI Service publishing (Power BI Desktop assembly and screenshots are manual steps documented in `powerbi/README_powerbi.md`).
- PII encryption/masking in production enterprise IAM (non-critical personal fields are masked only in sample reject excerpts within reports).

## 5. Acceptance Criteria Summary

- Top 10 products and monthly trend match identically between Oracle SQL and independent `pandas` verification.
- Total sales reconciles across clean CSV, Oracle `FACT_SALES`, and Power BI within **0.1%** (target 0.00%).
- Dashboard specification includes **>= 5 KPIs** on Page 1, **>= 3 synced slicers** (Region, Date, Category), and working drill-downs (`Year > Quarter > Month` and `Region > State > City`).
- Every metric reported in documentation and insights traces directly to executed code or SQL output in `reports/`.
