# System Architecture

## 1. End-to-End Pipeline Overview

The Sales Performance Dashboard implements a four-stage batch analytics pipeline with automated data quarantine and cross-system reconciliation across CSV, Oracle Database, and Power BI.

```mermaid
flowchart LR
    RAW[("Raw Kaggle CSV\n(data/raw/)")] --> PROF["Phase 2: Profiling\n(src/profiling.py)"]
    PROF --> BASE["Baseline Truth\n(reports/baseline.json)"]
    RAW --> CLEAN["Phase 3: Cleaning & Validation\n(src/cleaning.py)"]
    CFG["Config & Mapping\n(config/config.yaml,\ncolumn_mapping.yaml)"] --> CLEAN

    CLEAN --> CLEANCSV[("Clean CSV\n(data/processed/sales_clean.csv)")]
    CLEAN --> QUAR[("Quarantine CSV\n(data/quarantine/rejects.csv)")]
    CLEAN --> DQREP["Phase 4: DQ Report\n(reports/data_quality_report.md)"]

    CLEANCSV --> LOADER["Phase 6: Bulk Loader\n(src/oracle_loader.py / python-oracledb)"]
    QUAR --> LOADER

    LOADER --> STG["Oracle Staging\nSTG_SALES_RAW\n+ DQ_REJECTS + ETL_RUN_LOG"]
    STG --> DIMS["Oracle Dimensions\nDIM_DATE, DIM_PRODUCT,\nDIM_CUSTOMER, DIM_REGION"]
    STG --> FACT["Oracle Fact\nFACT_SALES"]
    DIMS --> FACT

    FACT --> VIEWS["Phase 7: Presentation Views\nVW_SALES_DETAIL, VW_KPI_SUMMARY,\nVW_MONTHLY_TREND, VW_TOP_PRODUCTS,\nVW_REGION_PERFORMANCE, ..."]
    VIEWS --> PBI["Phase 9: Power BI Desktop\n(Import Mode -> SalesPerformance.pbix)"]

    BASE -.-> RECON["Phase 8: Reconciliation\n(src/reconcile.py + 07_reconciliation.sql)"]
    CLEANCSV -.-> RECON
    FACT -.-> RECON
    PBI -. "powerbi_values.json" .-> RECON
    RECON --> RECONREP["reports/reconciliation_report.md\n+ Oracle RECON_RESULT"]
```

---

## 2. Architecture Layers

| Layer | Location | Purpose |
|---|---|---|
| **Raw** | `data/raw/` | Untouched Kaggle CSV source file (gitignored if large; 1k-row sample tracked in `data/sample/`). |
| **Clean / Quarantine** | `data/processed/sales_clean.csv`, `data/quarantine/rejects.csv` | Validated standardized order-line records vs rejected rows tagged with explicit `reject_reason` codes (`NULL_CRITICAL`, `DUP_EXACT`, `DUP_KEY`, `BAD_DATE`, `FUTURE_DATE`, `NEG_AMOUNT`, `BAD_AMOUNT`). |
| **Staging** | Oracle `STG_SALES_RAW` | Cleaned flat dataset loaded in bulk via `python-oracledb` (`executemany`, `batch_errors=True`), enriched with `load_batch_id` and `loaded_at` lineage columns. |
| **Warehouse** | Oracle star schema (`DIM_DATE`, `DIM_PRODUCT`, `DIM_CUSTOMER`, `DIM_REGION`, `FACT_SALES`) | Conformed dimensional model at **one order line** grain with surrogate keys, PK/FK constraints, CHECK constraints, and FK indexes. |
| **Presentation** | Oracle views (`VW_*`) | Pre-joined, KPI-aligned views (`VW_SALES_DETAIL`, `VW_KPI_SUMMARY`, `VW_MONTHLY_TREND`, `VW_TOP_PRODUCTS`, `VW_REGION_PERFORMANCE`, `VW_CATEGORY_PERFORMANCE`, `VW_CUSTOMER_SEGMENTS`) consumed by Power BI. |
| **Quarantine (DB)** | Oracle `DQ_REJECTS` | Mirror of quarantined rows and reject codes loaded into Oracle for dashboard visibility on Page 4 (Data Quality & Reconciliation). |
| **Audit** | Oracle `ETL_RUN_LOG`, `RECON_RESULT` | Run execution timestamps, row counts read/loaded/failed, and PASS/FAIL reconciliation snapshots across stages. |

---

## 3. Technology Stack

| Component | Technology | Notes |
|---|---|---|
| **Data Profiling & Cleaning** | Python 3.11+, `pandas`, `numpy`, `pyyaml`, `python-dotenv` | Config-driven via `config/config.yaml` and `config/column_mapping.yaml`. |
| **Database** | Oracle Database Free 23ai / XE 21c (Docker via `docker-compose.yml`) | Thin-mode `python-oracledb` (no Oracle Instant Client needed for Python ETL). Local Oracle 19c+ supported via `.env`. |
| **Visualization & BI** | Power BI Desktop (Windows, Import mode) | Connects to Oracle `VW_*` views; 64-bit Oracle Client/ODAC documented as a manual prerequisite if prompted by Power BI. |
| **Reporting & Charts** | `matplotlib`, Markdown | Generates static DQ figures in `reports/figures/` and traceable reports in `reports/`. |
| **Testing & CI** | `pytest`, `ruff`, GitHub Actions | Unit tests run without DB (`pytest -m "not integration"`); Oracle tests marked `@pytest.mark.integration`. |

---

## 4. Reconciliation & Integrity Controls

1. **Zero Silent Drops (Bridge Identity)**:
   $$\text{raw\_row\_count} = \text{clean\_row\_count} + \text{rejected\_row\_count}$$
   $$\text{raw\_total\_sales} = \text{clean\_total\_sales} + \text{rejected\_total\_sales} + \text{adjustments}$$
2. **Cross-System Parity**:
   - Clean CSV (`sales_clean.csv`), Oracle `STG_SALES_RAW` & `FACT_SALES`, and Power BI (`reports/powerbi_values.json`) must have **identical row counts** and **total sales within <= 0.1%** (target `0.00%`), checked overall, by region, and by month.
3. **Orphan Prevention**:
   - All dimensions load prior to `FACT_SALES`; foreign keys and post-load anti-join checks verify zero orphan dimension keys.
