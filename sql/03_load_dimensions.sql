-- 03_load_dimensions.sql
-- Purpose: Idempotently populate DIM_DATE (from min to max sales date), DIM_PRODUCT,
--          DIM_CUSTOMER, and DIM_REGION from STG_SALES_RAW using MERGE.

-- 1. Generate continuous calendar rows in DIM_DATE from MIN(order_date) to MAX(order_date)
MERGE INTO DIM_DATE tgt
USING (
    WITH bounds AS (
        SELECT MIN(TRUNC(order_date)) AS min_dt,
               MAX(TRUNC(order_date)) AS max_dt
          FROM STG_SALES_RAW
    ),
    calendar AS (
        SELECT bounds.min_dt + LEVEL - 1 AS full_date
          FROM bounds
         WHERE bounds.min_dt IS NOT NULL
           AND bounds.max_dt IS NOT NULL
        CONNECT BY LEVEL <= (bounds.max_dt - bounds.min_dt) + 1
    )
    SELECT TO_NUMBER(TO_CHAR(full_date, 'YYYYMMDD')) AS date_key,
           full_date,
           TO_NUMBER(TO_CHAR(full_date, 'YYYY')) AS year,
           TO_NUMBER(TO_CHAR(full_date, 'Q')) AS quarter,
           TO_NUMBER(TO_CHAR(full_date, 'MM')) AS month_no,
           TRIM(TO_CHAR(full_date, 'Month', 'NLS_DATE_LANGUAGE=ENGLISH')) AS month_name,
           TO_CHAR(full_date, 'YYYY-MM') AS year_month,
           TO_NUMBER(TO_CHAR(full_date, 'IW')) AS week_of_year,
           TRIM(TO_CHAR(full_date, 'Day', 'NLS_DATE_LANGUAGE=ENGLISH')) AS day_of_week,
           CASE
               WHEN TO_CHAR(full_date, 'DY', 'NLS_DATE_LANGUAGE=ENGLISH') IN ('SAT', 'SUN') THEN 1
               ELSE 0
           END AS is_weekend
      FROM calendar
) src
ON (tgt.date_key = src.date_key)
WHEN NOT MATCHED THEN
    INSERT (
        date_key, full_date, year, quarter, month_no,
        month_name, year_month, week_of_year, day_of_week, is_weekend
    )
    VALUES (
        src.date_key, src.full_date, src.year, src.quarter, src.month_no,
        src.month_name, src.year_month, src.week_of_year, src.day_of_week, src.is_weekend
    );

-- 2. Merge distinct products (one row per product_id; prefer non-placeholder product_name)
MERGE INTO DIM_PRODUCT tgt
USING (
    SELECT product_id, product_name, category, sub_category
      FROM (
          SELECT product_id,
                 product_name,
                 category,
                 sub_category,
                 ROW_NUMBER() OVER (
                     PARTITION BY product_id
                     ORDER BY CASE WHEN product_name = 'Unknown Product' THEN 1 ELSE 0 END,
                              order_date DESC,
                              source_row_id DESC
                 ) AS rn
            FROM STG_SALES_RAW
      )
     WHERE rn = 1
) src
ON (tgt.product_id = src.product_id)
WHEN MATCHED THEN
    UPDATE SET tgt.product_name = src.product_name,
               tgt.category     = src.category,
               tgt.sub_category = src.sub_category
WHEN NOT MATCHED THEN
    INSERT (product_id, product_name, category, sub_category)
    VALUES (src.product_id, src.product_name, src.category, src.sub_category);

-- 3. Merge distinct customers (one row per customer_id)
MERGE INTO DIM_CUSTOMER tgt
USING (
    SELECT customer_id, customer_name, segment
      FROM (
          SELECT customer_id,
                 customer_name,
                 segment,
                 ROW_NUMBER() OVER (
                     PARTITION BY customer_id
                     ORDER BY CASE WHEN customer_name IS NOT NULL THEN 0 ELSE 1 END,
                              order_date DESC,
                              source_row_id DESC
                 ) AS rn
            FROM STG_SALES_RAW
      )
     WHERE rn = 1
) src
ON (tgt.customer_id = src.customer_id)
WHEN MATCHED THEN
    UPDATE SET tgt.customer_name = src.customer_name,
               tgt.segment       = src.segment
WHEN NOT MATCHED THEN
    INSERT (customer_id, customer_name, segment)
    VALUES (src.customer_id, src.customer_name, src.segment);

-- 4. Merge distinct regions (DECODE handles NULL state/city/postal_code equality safely)
MERGE INTO DIM_REGION tgt
USING (
    SELECT DISTINCT
           region,
           country,
           state,
           city,
           postal_code
      FROM STG_SALES_RAW
) src
ON (
    tgt.region = src.region
    AND tgt.country = src.country
    AND DECODE(tgt.state, src.state, 1, 0) = 1
    AND DECODE(tgt.city, src.city, 1, 0) = 1
    AND DECODE(tgt.postal_code, src.postal_code, 1, 0) = 1
)
WHEN NOT MATCHED THEN
    INSERT (region, country, state, city, postal_code)
    VALUES (src.region, src.country, src.state, src.city, src.postal_code);
