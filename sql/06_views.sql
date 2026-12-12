-- 06_views.sql
-- Purpose: Presentation views (VW_*) consumed by Power BI and reconciliation,
--          aligned 1:1 with docs/kpi_definitions.md.

-- 1. Order-line detail view joining FACT_SALES with all dimensions
CREATE OR REPLACE VIEW VW_SALES_DETAIL AS
SELECT f.sales_key,
       f.order_id,
       f.order_line_no,
       d.date_key,
       d.full_date,
       d.year,
       d.quarter,
       d.month_no,
       d.month_name,
       d.year_month,
       d.week_of_year,
       d.day_of_week,
       d.is_weekend,
       p.product_key,
       p.product_id,
       p.product_name,
       p.category,
       p.sub_category,
       c.customer_key,
       c.customer_id,
       c.customer_name,
       c.segment,
       r.region_key,
       r.region,
       r.country,
       r.state,
       r.city,
       r.postal_code,
       f.quantity,
       f.unit_price,
       f.discount,
       f.sales_amount,
       f.profit,
       f.is_return_flag,
       f.source_row_id,
       f.load_batch_id
  FROM FACT_SALES f
  JOIN DIM_DATE d     ON f.date_key = d.date_key
  JOIN DIM_PRODUCT p  ON f.product_key = p.product_key
  JOIN DIM_CUSTOMER c ON f.customer_key = c.customer_key
  JOIN DIM_REGION r   ON f.region_key = r.region_key;

-- 2. Overall executive KPI summary aligned with docs/kpi_definitions.md
CREATE OR REPLACE VIEW VW_KPI_SUMMARY AS
SELECT COUNT(*) AS total_lines,
       ROUND(SUM(f.sales_amount), 2) AS total_sales,
       COUNT(DISTINCT f.order_id) AS total_orders,
       SUM(f.quantity) AS units_sold,
       ROUND(SUM(f.sales_amount) / NULLIF(COUNT(DISTINCT f.order_id), 0), 2) AS avg_order_value,
       COUNT(DISTINCT CASE WHEN c.customer_id <> 'UNKNOWN' THEN f.customer_key END) AS unique_customers,
       SUM(CASE WHEN f.is_return_flag = 1 THEN 1 ELSE 0 END) AS return_lines,
       ROUND(
           SUM(CASE WHEN f.is_return_flag = 1 THEN 1 ELSE 0 END) / NULLIF(COUNT(*), 0) * 100,
           4
       ) AS return_rate_pct,
       ROUND(
           SUM(CASE WHEN f.is_return_flag = 1 THEN f.sales_amount ELSE 0 END),
           2
       ) AS return_sales_amount,
       ROUND(SUM(f.profit), 2) AS total_profit,
       ROUND(SUM(f.profit) / NULLIF(SUM(f.sales_amount), 0) * 100, 4) AS profit_margin_pct,
       MIN(d.full_date) AS min_order_date,
       MAX(d.full_date) AS max_order_date
  FROM FACT_SALES f
  JOIN DIM_DATE d     ON f.date_key = d.date_key
  JOIN DIM_CUSTOMER c ON f.customer_key = c.customer_key;

-- 3. Monthly sales trend with LAG MoM growth %, running total, and 3-month moving average
CREATE OR REPLACE VIEW VW_MONTHLY_TREND AS
WITH monthly_agg AS (
    SELECT d.year,
           d.month_no,
           d.year_month,
           COUNT(*) AS line_count,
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
       line_count,
       total_orders,
       units_sold,
       total_sales,
       ROUND(total_sales / NULLIF(total_orders, 0), 2) AS avg_order_value,
       LAG(total_sales) OVER (ORDER BY year, month_no) AS prev_month_sales,
       ROUND(
           (total_sales - LAG(total_sales) OVER (ORDER BY year, month_no))
           / NULLIF(ABS(LAG(total_sales) OVER (ORDER BY year, month_no)), 0) * 100,
           4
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
  FROM monthly_agg;

-- 4. Product performance view with RANK() / DENSE_RANK() for Top-N reporting
CREATE OR REPLACE VIEW VW_TOP_PRODUCTS AS
SELECT p.product_key,
       p.product_id,
       p.product_name,
       p.category,
       p.sub_category,
       COUNT(*) AS line_count,
       COUNT(DISTINCT f.order_id) AS total_orders,
       SUM(f.quantity) AS units_sold,
       ROUND(SUM(f.sales_amount), 2) AS total_sales,
       SUM(CASE WHEN f.is_return_flag = 1 THEN 1 ELSE 0 END) AS return_lines,
       RANK() OVER (ORDER BY SUM(f.sales_amount) DESC) AS sales_rank,
       DENSE_RANK() OVER (ORDER BY SUM(f.sales_amount) DESC) AS sales_dense_rank,
       RANK() OVER (ORDER BY SUM(f.quantity) DESC) AS units_rank,
       ROUND(RATIO_TO_REPORT(SUM(f.sales_amount)) OVER () * 100, 4) AS sales_share_pct
  FROM FACT_SALES f
  JOIN DIM_PRODUCT p ON f.product_key = p.product_key
 GROUP BY p.product_key, p.product_id, p.product_name, p.category, p.sub_category;

-- 5. Regional performance view with Region Share %
CREATE OR REPLACE VIEW VW_REGION_PERFORMANCE AS
SELECT r.region,
       COUNT(*) AS line_count,
       COUNT(DISTINCT f.order_id) AS total_orders,
       SUM(f.quantity) AS units_sold,
       ROUND(SUM(f.sales_amount), 2) AS total_sales,
       ROUND(SUM(f.sales_amount) / NULLIF(COUNT(DISTINCT f.order_id), 0), 2) AS avg_order_value,
       ROUND(SUM(f.profit), 2) AS total_profit,
       ROUND(SUM(f.profit) / NULLIF(SUM(f.sales_amount), 0) * 100, 4) AS profit_margin_pct,
       ROUND(RATIO_TO_REPORT(SUM(f.sales_amount)) OVER () * 100, 4) AS region_share_pct,
       RANK() OVER (ORDER BY SUM(f.sales_amount) DESC) AS region_rank
  FROM FACT_SALES f
  JOIN DIM_REGION r ON f.region_key = r.region_key
 GROUP BY r.region;

-- 6. Category & sub-category performance view
CREATE OR REPLACE VIEW VW_CATEGORY_PERFORMANCE AS
SELECT p.category,
       p.sub_category,
       COUNT(*) AS line_count,
       COUNT(DISTINCT f.order_id) AS total_orders,
       SUM(f.quantity) AS units_sold,
       ROUND(SUM(f.sales_amount), 2) AS total_sales,
       ROUND(SUM(f.profit), 2) AS total_profit,
       ROUND(SUM(f.profit) / NULLIF(SUM(f.sales_amount), 0) * 100, 4) AS profit_margin_pct,
       ROUND(RATIO_TO_REPORT(SUM(f.sales_amount)) OVER () * 100, 4) AS category_share_pct
  FROM FACT_SALES f
  JOIN DIM_PRODUCT p ON f.product_key = p.product_key
 GROUP BY p.category, p.sub_category;

-- 7. Customer & segment analytics view (includes NTILE(4) quartile for identified customers)
CREATE OR REPLACE VIEW VW_CUSTOMER_SEGMENTS AS
WITH cust_agg AS (
    SELECT c.customer_key,
           c.customer_id,
           c.customer_name,
           c.segment,
           COUNT(*) AS line_count,
           COUNT(DISTINCT f.order_id) AS total_orders,
           SUM(f.quantity) AS units_sold,
           ROUND(SUM(f.sales_amount), 2) AS total_sales,
           ROUND(SUM(f.sales_amount) / NULLIF(COUNT(DISTINCT f.order_id), 0), 2) AS avg_order_value,
           MIN(d.full_date) AS first_order_date,
           MAX(d.full_date) AS last_order_date
      FROM FACT_SALES f
      JOIN DIM_CUSTOMER c ON f.customer_key = c.customer_key
      JOIN DIM_DATE d     ON f.date_key = d.date_key
     GROUP BY c.customer_key, c.customer_id, c.customer_name, c.segment
)
SELECT customer_key,
       customer_id,
       customer_name,
       segment,
       CASE WHEN customer_id = 'UNKNOWN' THEN 'Anonymous' ELSE 'Identified' END AS customer_type,
       line_count,
       total_orders,
       units_sold,
       total_sales,
       avg_order_value,
       first_order_date,
       last_order_date,
       TO_CHAR(first_order_date, 'YYYY-MM') AS cohort_month,
       CASE
           WHEN customer_id = 'UNKNOWN' THEN NULL
           ELSE NTILE(4) OVER (
               PARTITION BY CASE WHEN customer_id = 'UNKNOWN' THEN 0 ELSE 1 END
               ORDER BY total_sales DESC
           )
       END AS spend_quartile
  FROM cust_agg;
