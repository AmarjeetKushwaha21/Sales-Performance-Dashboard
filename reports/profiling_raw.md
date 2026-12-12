# Raw Dataset Profiling Report

- **Source file**: `data.csv`
- **Encoding used**: `ISO-8859-1`
- **Generated at (UTC)**: `2026-12-10T18:32:29.877890+00:00`
- **Raw row count**: `541,909`
- **Raw column count**: `8`
- **Baseline total sales (`computed:Quantity*UnitPrice`)**: `9747747.93`

## 1. Columns, Data Types & Nulls

| Column | Dtype | Null Count | Null % | Distinct Non-Null |
|---|---|---:|---:|---:|
| `InvoiceNo` | `str` | 0 | 0.00% | 25,900 |
| `StockCode` | `str` | 0 | 0.00% | 4,070 |
| `Description` | `str` | 1,454 | 0.27% | 4,223 |
| `Quantity` | `int64` | 0 | 0.00% | 722 |
| `InvoiceDate` | `str` | 0 | 0.00% | 23,260 |
| `UnitPrice` | `float64` | 0 | 0.00% | 1,630 |
| `CustomerID` | `float64` | 135,080 | 24.93% | 4,372 |
| `Country` | `str` | 0 | 0.00% | 38 |

## 2. Duplicate Summary

- **Exact full-row extra duplicates**: `5,268`
- **Exact duplicate rows (all occurrences)**: `10,147`
- **Business key columns checked**: `['InvoiceNo', 'StockCode']`
- **Business key extra duplicates**: `10684`

## 3. Numeric Ranges & Negatives

| Column | Count | Non-Numeric | Min | Max | Mean | Median | Negatives | Zeros |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `InvoiceNo` | 532,618 | 9,291 | 536365.0 | 581587.0 | 559965.752 | 560688.0 | 0 | 0 |
| `StockCode` | 487,036 | 54,873 | 10002.0 | 90208.0 | 27089.2725 | 22560.0 | 0 | 0 |
| `Quantity` | 541,909 | 0 | -80995.0 | 80995.0 | 9.5522 | 3.0 | 10,624 | 0 |
| `UnitPrice` | 541,909 | 0 | -11062.06 | 38970.0 | 4.6111 | 2.08 | 2 | 2,515 |
| `CustomerID` | 406,829 | 0 | 12346.0 | 18287.0 | 15287.6906 | 15152.0 | 0 | 0 |

## 4. Date Parse Diagnostics

### Column `InvoiceDate`
- Non-empty values: `541,909`
- Combined unparseable count: `0`
- Min / Max parsed date: `2010-12-01 08:26:00` to `2011-12-09 12:50:00`

| Format | Parse Failure Count |
|---|---:|
| `%m/%d/%Y %H:%M` | 0 |
| `%d/%m/%Y %H:%M` | 308,950 |
| `%Y-%m-%d %H:%M:%S` | 541,909 |
| `%Y-%m-%d` | 541,909 |
| `%m/%d/%Y` | 541,909 |
| `%d/%m/%Y` | 541,909 |
| `%Y/%m/%d` | 541,909 |
| `%m-%d-%Y` | 541,909 |
| `%d-%m-%Y` | 541,909 |

## 5. Categorical Distributions (Top 10 / Bottom 10)

### Column `Country` (`38` distinct values)

- **Top 10**: `United Kingdom` (495,478), `Germany` (9,495), `France` (8,557), `EIRE` (8,196), `Spain` (2,533), `Netherlands` (2,371), `Belgium` (2,069), `Switzerland` (2,002), `Portugal` (1,519), `Australia` (1,259)
- **Bottom 10**: `Malta` (127), `United Arab Emirates` (68), `European Community` (61), `RSA` (58), `Lebanon` (45), `Lithuania` (35), `Brazil` (32), `Czech Republic` (30), `Bahrain` (19), `Saudi Arabia` (10)
