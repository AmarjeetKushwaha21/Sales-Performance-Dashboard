// ============================================================================
// Power Query (M) Scripts — Local Verified CSV Import (Path B Fallback)
// Use when 64-bit Oracle ODAC is not yet installed on Windows.
// Preserves exact column names & types expected by powerbi/measures.dax.
// Replace pProjectRoot value with your local folder path (e.g., C:\Users\amarj\Desktop\hcl_project).
// ============================================================================

// --- Optional Parameter: pProjectRoot (Text parameter) ---
// Create Manage Parameters -> New Parameter -> Name: pProjectRoot -> Type: Text
// Current Value: C:\Users\amarj\Desktop\hcl_project

// --- 1. VW_SALES_DETAIL (from data/processed/sales_clean.csv) ---
let
    Source = Csv.Document(
        File.Contents(pProjectRoot & "\data\processed\sales_clean.csv"),
        [Delimiter = ",", Encoding = 65001, QuoteStyle = QuoteStyle.Csv]
    ),
    Promoted = Table.PromoteHeaders(Source, [PromoteAllScalars = true]),
    Renamed = Table.RenameColumns(Promoted, {{"order_date", "order_datetime_raw"}, {"month", "month_no"}}),
    ParsedDate = Table.AddColumn(
        Renamed,
        "full_date",
        each Date.From(DateTime.FromText([order_datetime_raw], "en-US")),
        type date
    ),
    AddedDateKey = Table.AddColumn(
        ParsedDate,
        "date_key",
        each Date.Year([full_date]) * 10000 + Date.Month([full_date]) * 100 + Date.Day([full_date]),
        Int64.Type
    ),
    AddedQuarter = Table.AddColumn(AddedDateKey, "quarter", each Date.QuarterOfYear([full_date]), Int64.Type),
    AddedMonthName = Table.AddColumn(AddedQuarter, "month_name", each Date.MonthName([full_date], "en-US"), type text),
    Typed = Table.TransformColumnTypes(
        AddedMonthName,
        {
            {"source_row_id", Int64.Type},
            {"order_id", type text},
            {"order_line_no", Int64.Type},
            {"year", Int64.Type},
            {"month_no", Int64.Type},
            {"year_month", type text},
            {"product_id", type text},
            {"product_name", type text},
            {"category", type text},
            {"sub_category", type text},
            {"customer_id", type text},
            {"segment", type text},
            {"region", type text},
            {"country", type text},
            {"quantity", type number},
            {"unit_price", type number},
            {"discount", type number},
            {"sales_amount", Currency.Type},
            {"is_return_flag", Int64.Type}
        }
    ),
    RemovedRaw = Table.RemoveColumns(Typed, {"order_datetime_raw"})
in
    RemovedRaw

// --- 2. DIM_DATE (374 contiguous calendar days matching Oracle DIM_DATE) ---
let
    StartDate = #date(2010, 12, 1),
    EndDate = #date(2011, 12, 9),
    DayCount = Duration.Days(EndDate - StartDate) + 1,
    DateList = List.Dates(StartDate, DayCount, #duration(1, 0, 0, 0)),
    ToTable = Table.FromList(DateList, Splitter.SplitByNothing(), {"full_date"}),
    TypedDate = Table.TransformColumnTypes(ToTable, {{"full_date", type date}}),
    AddKey = Table.AddColumn(TypedDate, "date_key", each Date.Year([full_date]) * 10000 + Date.Month([full_date]) * 100 + Date.Day([full_date]), Int64.Type),
    AddYear = Table.AddColumn(AddKey, "year", each Date.Year([full_date]), Int64.Type),
    AddQuarter = Table.AddColumn(AddYear, "quarter", each Date.QuarterOfYear([full_date]), Int64.Type),
    AddMonthNo = Table.AddColumn(AddQuarter, "month_no", each Date.Month([full_date]), Int64.Type),
    AddMonthName = Table.AddColumn(AddMonthNo, "month_name", each Date.MonthName([full_date], "en-US"), type text),
    AddYearMonth = Table.AddColumn(AddMonthName, "year_month", each Date.ToText([full_date], "yyyy-MM"), type text),
    AddWeek = Table.AddColumn(AddYearMonth, "week_of_year", each Date.WeekOfYear([full_date]), Int64.Type),
    AddDow = Table.AddColumn(AddWeek, "day_of_week", each Date.DayOfWeekName([full_date], "en-US"), type text),
    AddWeekend = Table.AddColumn(AddDow, "is_weekend", each if Date.DayOfWeek([full_date], Day.Monday) >= 5 then 1 else 0, Int64.Type)
in
    AddWeekend

// --- 3. DQ_REJECTS (from data/quarantine/rejects.csv) ---
let
    Source = Csv.Document(
        File.Contents(pProjectRoot & "\data\quarantine\rejects.csv"),
        [Delimiter = ",", Encoding = 65001, QuoteStyle = QuoteStyle.Csv]
    ),
    Promoted = Table.PromoteHeaders(Source, [PromoteAllScalars = true]),
    Typed = Table.TransformColumnTypes(
        Promoted,
        {
            {"source_row_id", Int64.Type},
            {"reject_reason", type text},
            {"order_id", type text},
            {"sales_amount", Currency.Type}
        }
    )
in
    Typed

// --- 4. Disconnected SQL Output Snapshots (reports/sql_outputs/*.csv) ---
// Import via Get Data -> Text/CSV for optional Page 3/4 cross-checking:
//   - VW_KPI_SUMMARY          <- reports\sql_outputs\kpi_summary.csv
//   - VW_MONTHLY_TREND        <- reports\sql_outputs\monthly_trend.csv
//   - VW_TOP_PRODUCTS         <- reports\sql_outputs\top_10_products_by_sales.csv
//   - VW_REGION_PERFORMANCE   <- reports\sql_outputs\region_performance.csv
//   - VW_CATEGORY_PERFORMANCE <- reports\sql_outputs\category_performance.csv
//   - VW_CUSTOMER_SEGMENTS    <- compute dynamically or load customer_quartiles_summary.csv
