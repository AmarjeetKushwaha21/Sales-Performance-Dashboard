-- 00_user_and_grants.sql
-- Purpose: Create SALES_DW schema user with tablespace quota and grants.
-- Execute as SYSTEM against the target PDB (e.g., localhost:1521/FREEPDB1 or XEPDB1).
-- When executed via `python -m src.oracle_loader --init-user`, {{ORACLE_PASSWORD}}
-- is replaced dynamically from .env (never commit real passwords).

DECLARE
    v_user_exists NUMBER := 0;
BEGIN
    SELECT COUNT(*)
      INTO v_user_exists
      FROM dba_users
     WHERE username = 'SALES_DW';

    IF v_user_exists = 0 THEN
        EXECUTE IMMEDIATE 'CREATE USER SALES_DW IDENTIFIED BY "{{ORACLE_PASSWORD}}" DEFAULT TABLESPACE USERS TEMPORARY TABLESPACE TEMP QUOTA UNLIMITED ON USERS';
    ELSE
        EXECUTE IMMEDIATE 'ALTER USER SALES_DW IDENTIFIED BY "{{ORACLE_PASSWORD}}" QUOTA UNLIMITED ON USERS';
    END IF;
END;
/

GRANT CREATE SESSION TO SALES_DW;
GRANT CREATE TABLE TO SALES_DW;
GRANT CREATE VIEW TO SALES_DW;
GRANT CREATE SEQUENCE TO SALES_DW;
GRANT CREATE PROCEDURE TO SALES_DW;
