-- 04_load_fact.sql
-- Purpose: Idempotently populate FACT_SALES from STG_SALES_RAW joined with dimension surrogate keys.
--          Natural key (order_id, order_line_no) prevents duplicate fact rows on re-runs.

MERGE INTO FACT_SALES tgt
USING (
    SELECT s.order_id,
           s.order_line_no,
           d.date_key,
           p.product_key,
           c.customer_key,
           r.region_key,
           s.quantity,
           s.unit_price,
           s.discount,
           s.sales_amount,
           s.profit,
           s.is_return_flag,
           s.source_row_id,
           s.load_batch_id
      FROM STG_SALES_RAW s
      JOIN DIM_DATE d
        ON d.date_key = TO_NUMBER(TO_CHAR(TRUNC(s.order_date), 'YYYYMMDD'))
      JOIN DIM_PRODUCT p
        ON p.product_id = s.product_id
      JOIN DIM_CUSTOMER c
        ON c.customer_id = s.customer_id
      JOIN DIM_REGION r
        ON r.region = s.region
       AND r.country = s.country
       AND DECODE(r.state, s.state, 1, 0) = 1
       AND DECODE(r.city, s.city, 1, 0) = 1
       AND DECODE(r.postal_code, s.postal_code, 1, 0) = 1
) src
ON (
    tgt.order_id = src.order_id
    AND tgt.order_line_no = src.order_line_no
)
WHEN MATCHED THEN
    UPDATE SET tgt.date_key       = src.date_key,
               tgt.product_key    = src.product_key,
               tgt.customer_key   = src.customer_key,
               tgt.region_key     = src.region_key,
               tgt.quantity       = src.quantity,
               tgt.unit_price     = src.unit_price,
               tgt.discount       = src.discount,
               tgt.sales_amount   = src.sales_amount,
               tgt.profit         = src.profit,
               tgt.is_return_flag = src.is_return_flag,
               tgt.source_row_id  = src.source_row_id,
               tgt.load_batch_id  = src.load_batch_id
WHEN NOT MATCHED THEN
    INSERT (
        order_id,
        order_line_no,
        date_key,
        product_key,
        customer_key,
        region_key,
        quantity,
        unit_price,
        discount,
        sales_amount,
        profit,
        is_return_flag,
        source_row_id,
        load_batch_id
    )
    VALUES (
        src.order_id,
        src.order_line_no,
        src.date_key,
        src.product_key,
        src.customer_key,
        src.region_key,
        src.quantity,
        src.unit_price,
        src.discount,
        src.sales_amount,
        src.profit,
        src.is_return_flag,
        src.source_row_id,
        src.load_batch_id
    );
