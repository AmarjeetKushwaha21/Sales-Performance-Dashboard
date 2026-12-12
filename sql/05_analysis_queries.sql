-- 05_analysis_queries.sql
-- Purpose: Analytical SQL queries against the Oracle star schema (SALES_DW)
--          demonstrating joins, GROUP BY/HAVING/ROLLUP, Top-10 rankings,
--          windowed monthly trends, regional ranking, customer cohorts/quartiles,
--          and contribution percentages.

-- =============================================================================
-- 1. JOINS: Star-schema full join + LEFT JOIN anti-check for orphan foreign keys
-- =============================================================================

-- 1a. Sample order-line detail joined across FACT_SALES and all 4 dimensions
SELECT f.order_id,
       f.order_line_no,
       d.full_date,
       d.year_month,
       p.product_id,
       p.product_name,
       p.category,
       c.customer_id,
       c.segment,
       r.region,
       r.country,
       f.quantity,
       f.unit_price,
       f.discount,
       f.sales_amount,
       f.is_return_flag
  FROM FACT_SALES f
  JOIN DIM_DATE d     ON f.date_key = d.date_key
  JOIN DIM_PRODUCT p  ON f.product_key = p.product_key
  JOIN DIM_CUSTOMER c ON f.customer_key = c.customer_key
  JOIN DIM_REGION r   ON f.region_key = r.region_key
 ORDER BY d.full_date DESC, f.order_id DESC, f.order_line_no ASC
 FETCH FIRST 25 ROWS ONLY;

-- 1b. LEFT JOIN anti-check for orphan foreign keys (expected: 0 rows)
SELECT COUNT(*) AS orphan_fk_rows
  FROM FACT_SALES f
  LEFT JOIN DIM_DATE d     ON f.date_key = d.date_key
  LEFT JOIN DIM_PRODUCT p  ON f.product_key = p.product_key
  LEFT JOIN DIM_CUSTOMER c ON f.customer_key = c.customer_key
  LEFT JOIN DIM_REGION r   ON f.region_key = r.region_key
 WHERE d.date_key IS NULL
    OR p.product_key IS NULL
    OR c.customer_key IS NULL
    OR r.region_key IS NULL;

-- =============================================================================
-- 2. GROUP BY / HAVING / ROLLUP
-- =============================================================================

-- 2a. Hierarchical sales by year and year_month with ROLLUP
SELECT d.year,
       d.year_month,
       COUNT(*) AS line_count,
       COUNT(DISTINCT f.order_id) AS total_orders,
       SUM(f.quantity) AS units_sold,
       ROUND(SUM(f.sales_amount), 2) AS total_sales
  FROM FACT_SALES f
  JOIN DIM_DATE d ON f.date_key = d.date_key
 GROUP BY ROLLUP(d.year, d.year_month)
HAVING SUM(f.sales_amount) <> 0
 ORDER BY d.year NULLS LAST, d.year_month NULLS LAST;

-- 2b. Hierarchical sales by region and country with ROLLUP
SELECT r.region,
       r.country,
       COUNT(DISTINCT f.order_id) AS total_orders,
       SUM(f.quantity) AS units_sold,
       ROUND(SUM(f.sales_amount), 2) AS total_sales
  FROM FACT_SALES f
  JOIN DIM_REGION r ON f.region_key = r.region_key
 GROUP BY ROLLUP(r.region, r.country)
HAVING COUNT(*) > 0
 ORDER BY r.region NULLS LAST, total_sales DESC;

-- 2c. Hierarchical sales by category and sub_category with ROLLUP
SELECT p.category,
       p.sub_category,
       COUNT(DISTINCT f.order_id) AS total_orders,
       SUM(f.quantity) AS units_sold,
       ROUND(SUM(f.sales_amount), 2) AS total_sales
  FROM FACT_SALES f
  JOIN DIM_PRODUCT p ON f.product_key = p.product_key
 GROUP BY ROLLUP(p.category, p.sub_category)
HAVING COUNT(*) > 0
 ORDER BY p.category NULLS LAST, p.sub_category NULLS LAST;

-- =============================================================================
-- 3. TOP 10 PRODUCTS: RANK(), DENSE_RANK(), and FETCH FIRST 10 ROWS ONLY
-- =============================================================================

-- 3a. Top 10 products by net sales amount
SELECT p.product_id,
       p.product_name,
       p.category,
       COUNT(DISTINCT f.order_id) AS total_orders,
       SUM(f.quantity) AS units_sold,
       ROUND(SUM(f.sales_amount), 2) AS total_sales,
       RANK() OVER (ORDER BY SUM(f.sales_amount) DESC) AS sales_rank,
       DENSE_RANK() OVER (ORDER BY SUM(f.sales_amount) DESC) AS sales_dense_rank
  FROM FACT_SALES f
  JOIN DIM_PRODUCT p ON f.product_key = p.product_key
 GROUP BY p.product_id, p.product_name, p.category
 ORDER BY total_sales DESC, p.product_id ASC
 FETCH FIRST 10 ROWS ONLY;

-- 3b. Top 10 products by units sold
SELECT p.product_id,
       p.product_name,
       p.category,
       SUM(f.quantity) AS units_sold,
       ROUND(SUM(f.sales_amount), 2) AS total_sales,
       RANK() OVER (ORDER BY SUM(f.quantity) DESC) AS units_rank,
       DENSE_RANK() OVER (ORDER BY SUM(f.quantity) DESC) AS units_dense_rank
  FROM FACT_SALES f
  JOIN DIM_PRODUCT p ON f.product_key = p.product_key
 GROUP BY p.product_id, p.product_name, p.category
 ORDER BY units_sold DESC, p.product_id ASC
 FETCH FIRST 10 ROWS ONLY;

-- =============================================================================
-- 4. MONTHLY TREND: LAG() MoM growth %, running total, 3-month moving average
-- =============================================================================

WITH monthly_agg AS (
    SELECT d.year,
           d.month_no,
           d.year_month,
           COUNT(DISTINCT f.order_id) AS total_orders,
           SUM(f.quantity) AS units_sold,
           ROUND(SUM(f.sales_amount), 2) AS total_sales
      FROM FACT_SALES f
      JOIN DIM_DATE d ON f.date_key = d.date_key
     GROUP BY d.year, d.month_no, d.year_month
)
SELECT year,
       month_no,
       year_month,
       total_orders,
       units_sold,
       total_sales,
       LAG(total_sales) OVER (ORDER BY year, month_no) AS prev_month_sales,
       ROUND(
           (total_sales - LAG(total_sales) OVER (ORDER BY year, month_no))
           / NULLIF(ABS(LAG(total_sales) OVER (ORDER BY year, month_no)), 0) * 100,
           2
       ) AS mom_growth_pct,
       ROUND(
           SUM(total_sales) OVER (
               ORDER BY year, month_no
               ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
           ),
           2
       ) AS running_total_sales,
       ROUND(
           AVG(total_sales) OVER (
               ORDER BY year, month_no
               ROWS BETWEEN 2 PRECEDING AND CURRENT ROW
           ),
           2
       ) AS moving_avg_3m_sales
  FROM monthly_agg
 ORDER BY year, month_no;

-- =============================================================================
-- 5. REGIONAL RANKING: RANK() OVER (PARTITION BY year ORDER BY sales DESC)
-- =============================================================================

SELECT d.year,
       r.region,
       COUNT(DISTINCT f.order_id) AS total_orders,
       SUM(f.quantity) AS units_sold,
       ROUND(SUM(f.sales_amount), 2) AS total_sales,
       RANK() OVER (PARTITION BY d.year ORDER BY SUM(f.sales_amount) DESC) AS regional_year_rank,
       ROUND(
           RATIO_TO_REPORT(SUM(f.sales_amount)) OVER (PARTITION BY d.year) * 100,
           2
       ) AS year_region_share_pct
  FROM FACT_SALES f
  JOIN DIM_DATE d   ON f.date_key = d.date_key
  JOIN DIM_REGION r ON f.region_key = r.region_key
 GROUP BY d.year, r.region
 ORDER BY d.year, regional_year_rank;

-- =============================================================================
-- 6. CUSTOMER ANALYSIS: NTILE(4), ROW_NUMBER() latest order, first-order cohort
-- =============================================================================

-- 6a. NTILE(4) spending quartiles across identified customers (excluding UNKNOWN)
WITH customer_spend AS (
    SELECT c.customer_id,
           COUNT(DISTINCT f.order_id) AS total_orders,
           SUM(f.quantity) AS units_sold,
           ROUND(SUM(f.sales_amount), 2) AS total_sales
      FROM FACT_SALES f
      JOIN DIM_CUSTOMER c ON f.customer_key = c.customer_key
     WHERE c.customer_id <> 'UNKNOWN'
     GROUP BY c.customer_id
),
quartiled AS (
    SELECT customer_id,
           total_orders,
           units_sold,
           total_sales,
           NTILE(4) OVER (ORDER BY total_sales DESC) AS spend_quartile
      FROM customer_spend
)
SELECT spend_quartile,
       COUNT(*) AS customer_count,
       SUM(total_orders) AS total_orders,
       SUM(units_sold) AS units_sold,
       ROUND(MIN(total_sales), 2) AS min_customer_sales,
       ROUND(MAX(total_sales), 2) AS max_customer_sales,
       ROUND(AVG(total_sales), 2) AS avg_customer_sales,
       ROUND(SUM(total_sales), 2) AS quartile_total_sales
  FROM quartiled
 GROUP BY spend_quartile
 ORDER BY spend_quartile;

-- 6b. ROW_NUMBER() latest order line per identified customer (top 25 most recent)
WITH ranked_orders AS (
    SELECT c.customer_id,
           f.order_id,
           f.order_line_no,
           d.full_date AS order_date,
           f.sales_amount,
           ROW_NUMBER() OVER (
               PARTITION BY c.customer_id
               ORDER BY d.full_date DESC, f.order_id DESC, f.order_line_no DESC
           ) AS rn
      FROM FACT_SALES f
      JOIN DIM_CUSTOMER c ON f.customer_key = c.customer_key
      JOIN DIM_DATE d     ON f.date_key = d.date_key
     WHERE c.customer_id <> 'UNKNOWN'
)
SELECT customer_id,
       order_id,
       order_line_no,
       order_date,
       sales_amount
  FROM ranked_orders
 WHERE rn = 1
 ORDER BY order_date DESC, customer_id ASC
 FETCH FIRST 25 ROWS ONLY;

-- 6c. First-order-date cohort analysis (month of customer's first transaction)
WITH first_order AS (
    SELECT c.customer_key,
           c.customer_id,
           MIN(d.full_date) AS first_order_date,
           TO_CHAR(MIN(d.full_date), 'YYYY-MM') AS cohort_month
      FROM FACT_SALES f
      JOIN DIM_CUSTOMER c ON f.customer_key = c.customer_key
      JOIN DIM_DATE d     ON f.date_key = d.date_key
     WHERE c.customer_id <> 'UNKNOWN'
     GROUP BY c.customer_key, c.customer_id
)
SELECT fo.cohort_month,
       COUNT(DISTINCT fo.customer_id) AS cohort_customers,
       COUNT(DISTINCT f.order_id) AS total_orders,
       SUM(f.quantity) AS units_sold,
       ROUND(SUM(f.sales_amount), 2) AS total_sales
  FROM first_order fo
  JOIN FACT_SALES f ON fo.customer_key = f.customer_key
 GROUP BY fo.cohort_month
 ORDER BY fo.cohort_month;

-- =============================================================================
-- 7. CONTRIBUTION %: RATIO_TO_REPORT() and SUM() OVER ()
-- =============================================================================

SELECT r.region,
       COUNT(DISTINCT f.order_id) AS total_orders,
       SUM(f.quantity) AS units_sold,
       ROUND(SUM(f.sales_amount), 2) AS total_sales,
       ROUND(SUM(SUM(f.sales_amount)) OVER (), 2) AS grand_total_sales,
       ROUND(RATIO_TO_REPORT(SUM(f.sales_amount)) OVER () * 100, 4) AS contribution_pct
  FROM FACT_SALES f
  JOIN DIM_REGION r ON f.region_key = r.region_key
 GROUP BY r.region
 ORDER BY total_sales DESC;
