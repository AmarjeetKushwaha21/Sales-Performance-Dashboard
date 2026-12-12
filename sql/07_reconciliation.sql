-- 07_reconciliation.sql
-- Purpose: Cross-stage Oracle reconciliation queries comparing STG_SALES_RAW and FACT_SALES
--          overall, by region, and by month.

-- =============================================================================
-- 1. Overall metrics comparison: STG_SALES_RAW vs FACT_SALES
-- =============================================================================
SELECT 'ORACLE_STG' AS stage_name,
       COUNT(*) AS row_count,
       ROUND(SUM(sales_amount), 2) AS total_sales,
       ROUND(SUM(quantity), 2) AS total_quantity,
       COUNT(DISTINCT order_id) AS distinct_orders,
       TO_CHAR(MIN(TRUNC(order_date)), 'YYYY-MM-DD') AS min_date,
       TO_CHAR(MAX(TRUNC(order_date)), 'YYYY-MM-DD') AS max_date,
       MAX(load_batch_id) AS load_batch_id
  FROM STG_SALES_RAW
UNION ALL
SELECT 'ORACLE_FACT' AS stage_name,
       COUNT(*) AS row_count,
       ROUND(SUM(f.sales_amount), 2) AS total_sales,
       ROUND(SUM(f.quantity), 2) AS total_quantity,
       COUNT(DISTINCT f.order_id) AS distinct_orders,
       TO_CHAR(MIN(d.full_date), 'YYYY-MM-DD') AS min_date,
       TO_CHAR(MAX(d.full_date), 'YYYY-MM-DD') AS max_date,
       MAX(f.load_batch_id) AS load_batch_id
  FROM FACT_SALES f
  JOIN DIM_DATE d ON f.date_key = d.date_key;

-- =============================================================================
-- 2. Region-wise reconciliation: STG_SALES_RAW vs FACT_SALES
-- =============================================================================
WITH stg_reg AS (
    SELECT region,
           COUNT(*) AS row_count,
           ROUND(SUM(sales_amount), 2) AS total_sales,
           ROUND(SUM(quantity), 2) AS total_quantity,
           COUNT(DISTINCT order_id) AS distinct_orders
      FROM STG_SALES_RAW
     GROUP BY region
),
fact_reg AS (
    SELECT r.region,
           COUNT(*) AS row_count,
           ROUND(SUM(f.sales_amount), 2) AS total_sales,
           ROUND(SUM(f.quantity), 2) AS total_quantity,
           COUNT(DISTINCT f.order_id) AS distinct_orders
      FROM FACT_SALES f
      JOIN DIM_REGION r ON f.region_key = r.region_key
     GROUP BY r.region
)
SELECT COALESCE(s.region, f.region) AS region,
       NVL(s.row_count, 0) AS stg_row_count,
       NVL(f.row_count, 0) AS fact_row_count,
       NVL(s.total_sales, 0) AS stg_total_sales,
       NVL(f.total_sales, 0) AS fact_total_sales,
       NVL(f.total_sales, 0) - NVL(s.total_sales, 0) AS diff_amount
  FROM stg_reg s
  FULL OUTER JOIN fact_reg f ON s.region = f.region
 ORDER BY COALESCE(s.region, f.region);

-- =============================================================================
-- 3. Month-wise reconciliation: STG_SALES_RAW vs FACT_SALES
-- =============================================================================
WITH stg_mon AS (
    SELECT year_month,
           COUNT(*) AS row_count,
           ROUND(SUM(sales_amount), 2) AS total_sales,
           ROUND(SUM(quantity), 2) AS total_quantity,
           COUNT(DISTINCT order_id) AS distinct_orders
      FROM STG_SALES_RAW
     GROUP BY year_month
),
fact_mon AS (
    SELECT d.year_month,
           COUNT(*) AS row_count,
           ROUND(SUM(f.sales_amount), 2) AS total_sales,
           ROUND(SUM(f.quantity), 2) AS total_quantity,
           COUNT(DISTINCT f.order_id) AS distinct_orders
      FROM FACT_SALES f
      JOIN DIM_DATE d ON f.date_key = d.date_key
     GROUP BY d.year_month
)
SELECT COALESCE(s.year_month, f.year_month) AS year_month,
       NVL(s.row_count, 0) AS stg_row_count,
       NVL(f.row_count, 0) AS fact_row_count,
       NVL(s.total_sales, 0) AS stg_total_sales,
       NVL(f.total_sales, 0) AS fact_total_sales,
       NVL(f.total_sales, 0) - NVL(s.total_sales, 0) AS diff_amount
  FROM stg_mon s
  FULL OUTER JOIN fact_mon f ON s.year_month = f.year_month
 ORDER BY COALESCE(s.year_month, f.year_month);
