// ============================================================================
// Power Query (M) Scripts — Live Oracle SALES_DW Import (Path A)
// Server: localhost:1521/FREEPDB1 | Schema: SALES_DW | Mode: Import
// Requires: 64-bit Oracle ODAC / ODP.NET installed on Windows.
// Usage: In Power BI Desktop -> Home -> Transform data -> New Source -> Blank Query
//        -> Advanced Editor -> paste the needed query block below.
// Never store Oracle passwords inside M scripts; authenticate via Power BI prompt.
// ============================================================================

// --- 1. VW_SALES_DETAIL (534,129 rows) ---
let
    Source = Oracle.Database("localhost:1521/FREEPDB1", [HierarchicalNavigation = true]),
    SALES_DW = Source{[Schema = "SALES_DW"]}[Data],
    VW_SALES_DETAIL = SALES_DW{[Name = "VW_SALES_DETAIL"]}[Data],
    Typed = Table.TransformColumnTypes(
        VW_SALES_DETAIL,
        {
            {"sales_key", Int64.Type},
            {"order_line_no", Int64.Type},
            {"date_key", Int64.Type},
            {"full_date", type date},
            {"year", Int64.Type},
            {"quarter", Int64.Type},
            {"month_no", Int64.Type},
            {"week_of_year", Int64.Type},
            {"is_weekend", Int64.Type},
            {"product_key", Int64.Type},
            {"customer_key", Int64.Type},
            {"region_key", Int64.Type},
            {"quantity", type number},
            {"unit_price", type number},
            {"discount", type number},
            {"sales_amount", Currency.Type},
            {"is_return_flag", Int64.Type},
            {"source_row_id", Int64.Type}
        }
    )
in
    Typed

// --- 2. DIM_DATE (374 calendar days — Mark as Date Table on full_date) ---
let
    Source = Oracle.Database("localhost:1521/FREEPDB1", [HierarchicalNavigation = true]),
    SALES_DW = Source{[Schema = "SALES_DW"]}[Data],
    DIM_DATE = SALES_DW{[Name = "DIM_DATE"]}[Data],
    Typed = Table.TransformColumnTypes(
        DIM_DATE,
        {
            {"date_key", Int64.Type},
            {"full_date", type date},
            {"year", Int64.Type},
            {"quarter", Int64.Type},
            {"month_no", Int64.Type},
            {"week_of_year", Int64.Type},
            {"is_weekend", Int64.Type}
        }
    )
in
    Typed

// --- 3. VW_CUSTOMER_SEGMENTS (4,372 customer profiles) ---
let
    Source = Oracle.Database("localhost:1521/FREEPDB1", [HierarchicalNavigation = true]),
    SALES_DW = Source{[Schema = "SALES_DW"]}[Data],
    VW_CUSTOMER_SEGMENTS = SALES_DW{[Name = "VW_CUSTOMER_SEGMENTS"]}[Data],
    Typed = Table.TransformColumnTypes(
        VW_CUSTOMER_SEGMENTS,
        {
            {"customer_key", Int64.Type},
            {"line_count", Int64.Type},
            {"total_orders", Int64.Type},
            {"units_sold", type number},
            {"total_sales", Currency.Type},
            {"avg_order_value", Currency.Type},
            {"first_order_date", type date},
            {"last_order_date", type date},
            {"spend_quartile", Int64.Type}
        }
    )
in
    Typed

// --- 4. Disconnected Summary Views & Page 4 Audit Tables ---
// Load via Home -> Get Data -> Oracle database -> localhost:1521/FREEPDB1 -> SALES_DW:
//   - VW_KPI_SUMMARY
//   - VW_MONTHLY_TREND
//   - VW_TOP_PRODUCTS
//   - VW_REGION_PERFORMANCE
//   - VW_CATEGORY_PERFORMANCE
//   - DQ_REJECTS
//   - RECON_RESULT
