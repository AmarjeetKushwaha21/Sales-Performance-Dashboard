# Cross-System Reconciliation Report

- **Generated at (UTC)**: `2026-12-12T07:26:17.460247+00:00`
- **Oracle Load Batch ID**: `batch_20261212_071113_ba62ad94`
- **Sales Tolerance**: `<= 0.1000%`
- **CSV <-> Oracle Status**: **PASS**
- **Power BI Status**: **PENDING**
- **Checks Summary**: `PASS = 31`, `FAIL = 0`, `PENDING = 24` (Total = `55`)

---

## 1. Stage Metrics Overview

| Stage | Row Count | Total Sales | Total Quantity | Distinct Orders | Min Date | Max Date |
|---|---:|---:|---:|---:|---|---|
| **A. Raw CSV (`baseline.json`)** | 541,909 | 9747747.93 | 5176450.00 | _N/A (not in baseline)_ | _N/A_ | _N/A_ |
| **A2. Quarantine (`rejects.csv`)** | 7,780 | -383.14 | — | — | — | — |
| **B. Clean CSV (`sales_clean.csv`)** | 534,129 | 9748131.07 | 5296860.00 | 23,796 | 2010-12-01 | 2011-12-09 |
| **C1. Oracle `STG_SALES_RAW`** | 534,129 | 9748131.07 | 5296860.00 | 23,796 | 2010-12-01 | 2011-12-09 |
| **C2. Oracle `FACT_SALES`** | 534,129 | 9748131.07 | 5296860.00 | 23,796 | 2010-12-01 | 2011-12-09 |
| **D. Power BI (`powerbi_values.json`)** | _PENDING_ | _PENDING_ | _PENDING_ | _PENDING_ | _PENDING_ | _PENDING_ |

---

## 2. Raw-to-Clean Bridge & Overall CSV <-> Oracle Checks

| Check | Source -> Target | Expected Rows | Actual Rows | Expected Sales | Actual Sales | Diff Amount | Diff % | Status |
|---|---|---:|---:|---:|---:|---:|---:|---|
| `RAW_TO_CLEAN_PLUS_REJECTS` | `RAW_CSV` -> `CLEAN_PLUS_REJECTS` | 541,909 | 541,909 | 9747747.93 | 9747747.93 | 0.00 | 0.000000% | **PASS** |
| `CLEAN_CSV_VS_ORACLE_STG` | `CLEAN_CSV` -> `ORACLE_STG` | 534,129 | 534,129 | 9748131.07 | 9748131.07 | 0.00 | 0.000000% | **PASS** |
| `CLEAN_CSV_VS_ORACLE_FACT` | `CLEAN_CSV` -> `ORACLE_FACT` | 534,129 | 534,129 | 9748131.07 | 9748131.07 | 0.00 | 0.000000% | **PASS** |
| `ORACLE_STG_VS_ORACLE_FACT` | `ORACLE_STG` -> `ORACLE_FACT` | 534,129 | 534,129 | 9748131.07 | 9748131.07 | 0.00 | 0.000000% | **PASS** |

### Additional Overall Metric Checks (Quantity, Distinct Orders, Date Bounds)

| Check | Source -> Target | Expected | Actual | Status |
|---|---|---|---|---|
| `TOTAL_QUANTITY:CLEAN_CSV_VS_ORACLE_STG` | `CLEAN_CSV` -> `ORACLE_STG` | `5296860.00` | `5296860.00` | **PASS** |
| `DISTINCT_ORDERS:CLEAN_CSV_VS_ORACLE_STG` | `CLEAN_CSV` -> `ORACLE_STG` | `23796` | `23796` | **PASS** |
| `MIN_DATE:CLEAN_CSV_VS_ORACLE_STG` | `CLEAN_CSV` -> `ORACLE_STG` | `2010-12-01` | `2010-12-01` | **PASS** |
| `MAX_DATE:CLEAN_CSV_VS_ORACLE_STG` | `CLEAN_CSV` -> `ORACLE_STG` | `2011-12-09` | `2011-12-09` | **PASS** |
| `TOTAL_QUANTITY:CLEAN_CSV_VS_ORACLE_FACT` | `CLEAN_CSV` -> `ORACLE_FACT` | `5296860.00` | `5296860.00` | **PASS** |
| `DISTINCT_ORDERS:CLEAN_CSV_VS_ORACLE_FACT` | `CLEAN_CSV` -> `ORACLE_FACT` | `23796` | `23796` | **PASS** |
| `MIN_DATE:CLEAN_CSV_VS_ORACLE_FACT` | `CLEAN_CSV` -> `ORACLE_FACT` | `2010-12-01` | `2010-12-01` | **PASS** |
| `MAX_DATE:CLEAN_CSV_VS_ORACLE_FACT` | `CLEAN_CSV` -> `ORACLE_FACT` | `2011-12-09` | `2011-12-09` | **PASS** |

---

## 3. Region-Wise Reconciliation (`CLEAN_CSV` vs `ORACLE_FACT`)

| Region | Clean CSV Rows | Oracle FACT Rows | Clean CSV Sales | Oracle FACT Sales | Diff Amount | Diff % | Status |
|---|---:|---:|---:|---:|---:|---:|---|
| `Americas` | 474 | 474 | 6540.90 | 6540.90 | 0.00 | 0.000000% | **PASS** |
| `Asia-Pacific` | 2,126 | 2,126 | 191379.02 | 191379.02 | 0.00 | 0.000000% | **PASS** |
| `Europe` | 42,031 | 42,031 | 1322961.51 | 1322961.51 | 0.00 | 0.000000% | **PASS** |
| `Middle East & Africa` | 493 | 493 | 13180.01 | 13180.01 | 0.00 | 0.000000% | **PASS** |
| `United Kingdom` | 488,563 | 488,563 | 8209328.69 | 8209328.69 | 0.00 | 0.000000% | **PASS** |
| `Unknown` | 442 | 442 | 4740.94 | 4740.94 | 0.00 | 0.000000% | **PASS** |

---

## 4. Month-Wise Reconciliation (`CLEAN_CSV` vs `ORACLE_FACT`)

| Year-Month | Clean CSV Rows | Oracle FACT Rows | Clean CSV Sales | Oracle FACT Sales | Diff Amount | Diff % | Status |
|---|---:|---:|---:|---:|---:|---:|---|
| `2010-12` | 41,710 | 41,710 | 746723.61 | 746723.61 | 0.00 | 0.000000% | **PASS** |
| `2011-01` | 34,760 | 34,760 | 558448.56 | 558448.56 | 0.00 | 0.000000% | **PASS** |
| `2011-02` | 27,352 | 27,352 | 497026.41 | 497026.41 | 0.00 | 0.000000% | **PASS** |
| `2011-03` | 36,193 | 36,193 | 682013.98 | 682013.98 | 0.00 | 0.000000% | **PASS** |
| `2011-04` | 29,440 | 29,440 | 492367.84 | 492367.84 | 0.00 | 0.000000% | **PASS** |
| `2011-05` | 36,538 | 36,538 | 722094.10 | 722094.10 | 0.00 | 0.000000% | **PASS** |
| `2011-06` | 36,425 | 36,425 | 689977.23 | 689977.23 | 0.00 | 0.000000% | **PASS** |
| `2011-07` | 39,079 | 39,079 | 680156.99 | 680156.99 | 0.00 | 0.000000% | **PASS** |
| `2011-08` | 34,931 | 34,931 | 703510.58 | 703510.58 | 0.00 | 0.000000% | **PASS** |
| `2011-09` | 49,701 | 49,701 | 1017596.68 | 1017596.68 | 0.00 | 0.000000% | **PASS** |
| `2011-10` | 59,731 | 59,731 | 1069368.23 | 1069368.23 | 0.00 | 0.000000% | **PASS** |
| `2011-11` | 83,077 | 83,077 | 1456145.80 | 1456145.80 | 0.00 | 0.000000% | **PASS** |
| `2011-12` | 25,192 | 25,192 | 432701.06 | 432701.06 | 0.00 | 0.000000% | **PASS** |

---

## 5. Power BI Reconciliation (`ORACLE_FACT` vs `POWER_BI`)

> Populate [`reports/powerbi_values.json`](powerbi_values.json) after building `powerbi/SalesPerformance.pbix` in Phase 9, then re-run `python -m src.pipeline --stage recon`.

| Check | Scope | Expected (`FACT_SALES`) | Actual (`Power BI`) | Diff Amount | Diff % | Status |
|---|---|---:|---:|---:|---:|---|
| `ORACLE_FACT_VS_POWERBI` | `POWERBI_OVERALL` | 534,129 rows / 9748131.07 | _PENDING_ | _N/A_ | _N/A_ | **PENDING** |
| `POWERBI_REGION:Americas` | `POWERBI_BY_REGION` | 6540.90 | _PENDING_ | _N/A_ | _N/A_ | **PENDING** |
| `POWERBI_REGION:Asia-Pacific` | `POWERBI_BY_REGION` | 191379.02 | _PENDING_ | _N/A_ | _N/A_ | **PENDING** |
| `POWERBI_REGION:Europe` | `POWERBI_BY_REGION` | 1322961.51 | _PENDING_ | _N/A_ | _N/A_ | **PENDING** |
| `POWERBI_REGION:Middle East & Africa` | `POWERBI_BY_REGION` | 13180.01 | _PENDING_ | _N/A_ | _N/A_ | **PENDING** |
| `POWERBI_REGION:United Kingdom` | `POWERBI_BY_REGION` | 8209328.69 | _PENDING_ | _N/A_ | _N/A_ | **PENDING** |
| `POWERBI_REGION:Unknown` | `POWERBI_BY_REGION` | 4740.94 | _PENDING_ | _N/A_ | _N/A_ | **PENDING** |
| `POWERBI_MONTH:2010-12` | `POWERBI_BY_MONTH` | 746723.61 | _PENDING_ | _N/A_ | _N/A_ | **PENDING** |
| `POWERBI_MONTH:2011-01` | `POWERBI_BY_MONTH` | 558448.56 | _PENDING_ | _N/A_ | _N/A_ | **PENDING** |
| `POWERBI_MONTH:2011-02` | `POWERBI_BY_MONTH` | 497026.41 | _PENDING_ | _N/A_ | _N/A_ | **PENDING** |
| `POWERBI_MONTH:2011-03` | `POWERBI_BY_MONTH` | 682013.98 | _PENDING_ | _N/A_ | _N/A_ | **PENDING** |
| `POWERBI_MONTH:2011-04` | `POWERBI_BY_MONTH` | 492367.84 | _PENDING_ | _N/A_ | _N/A_ | **PENDING** |
| `POWERBI_MONTH:2011-05` | `POWERBI_BY_MONTH` | 722094.10 | _PENDING_ | _N/A_ | _N/A_ | **PENDING** |
| `POWERBI_MONTH:2011-06` | `POWERBI_BY_MONTH` | 689977.23 | _PENDING_ | _N/A_ | _N/A_ | **PENDING** |
| `POWERBI_MONTH:2011-07` | `POWERBI_BY_MONTH` | 680156.99 | _PENDING_ | _N/A_ | _N/A_ | **PENDING** |
| `POWERBI_MONTH:2011-08` | `POWERBI_BY_MONTH` | 703510.58 | _PENDING_ | _N/A_ | _N/A_ | **PENDING** |
| `POWERBI_MONTH:2011-09` | `POWERBI_BY_MONTH` | 1017596.68 | _PENDING_ | _N/A_ | _N/A_ | **PENDING** |
| `POWERBI_MONTH:2011-10` | `POWERBI_BY_MONTH` | 1069368.23 | _PENDING_ | _N/A_ | _N/A_ | **PENDING** |
| `POWERBI_MONTH:2011-11` | `POWERBI_BY_MONTH` | 1456145.80 | _PENDING_ | _N/A_ | _N/A_ | **PENDING** |
| `POWERBI_MONTH:2011-12` | `POWERBI_BY_MONTH` | 432701.06 | _PENDING_ | _N/A_ | _N/A_ | **PENDING** |
| `POWERBI_TOTAL_QUANTITY` | `POWERBI_ATTR` | `5296860.00` | _PENDING_ | _N/A_ | _N/A_ | **PENDING** |
| `POWERBI_DISTINCT_ORDERS` | `POWERBI_ATTR` | `23796` | _PENDING_ | _N/A_ | _N/A_ | **PENDING** |
| `POWERBI_MIN_DATE` | `POWERBI_ATTR` | `2010-12-01` | _PENDING_ | _N/A_ | _N/A_ | **PENDING** |
| `POWERBI_MAX_DATE` | `POWERBI_ATTR` | `2011-12-09` | _PENDING_ | _N/A_ | _N/A_ | **PENDING** |

---

## 6. Failures & Exceptions

None — all evaluated CSV and Oracle reconciliation checks **PASSED**.

_Bridge adjustment note: `cleaning_summary.json` reports `adjustments = 0.00`._
