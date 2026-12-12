-- 99_drop_all.sql
-- Purpose: Idempotent teardown of all presentation views, fact, dimension, staging, and audit tables.

BEGIN
    FOR v IN (
        SELECT view_name
          FROM user_views
         WHERE view_name IN (
             'VW_SALES_DETAIL',
             'VW_KPI_SUMMARY',
             'VW_MONTHLY_TREND',
             'VW_TOP_PRODUCTS',
             'VW_REGION_PERFORMANCE',
             'VW_CATEGORY_PERFORMANCE',
             'VW_CUSTOMER_SEGMENTS'
         )
    ) LOOP
        EXECUTE IMMEDIATE 'DROP VIEW ' || v.view_name;
    END LOOP;
END;
/

BEGIN
    FOR t IN (
        SELECT table_name
          FROM user_tables
         WHERE table_name IN (
             'FACT_SALES',
             'DIM_DATE',
             'DIM_PRODUCT',
             'DIM_CUSTOMER',
             'DIM_REGION',
             'STG_SALES_RAW',
             'DQ_REJECTS',
             'ETL_RUN_LOG',
             'RECON_RESULT'
         )
    ) LOOP
        EXECUTE IMMEDIATE 'DROP TABLE ' || t.table_name || ' CASCADE CONSTRAINTS PURGE';
    END LOOP;
END;
/
