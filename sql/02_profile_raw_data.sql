-- =============================================================================
-- 02_profile_raw_data.sql
-- Purpose : profile the raw table BEFORE any cleaning decision is made.
-- Output  : staging.profile_columns  (DuckDB SUMMARIZE: per-column statistics)
--           staging.profile_summary  (named checks with a value, ready for the report)
-- Rule    : this file only observes. It never changes data.
-- =============================================================================

DROP TABLE IF EXISTS staging.profile_columns;
CREATE TABLE staging.profile_columns AS
SELECT * FROM (SUMMARIZE SELECT * FROM raw.raw_superstore);

DROP TABLE IF EXISTS staging.profile_summary;
CREATE TABLE staging.profile_summary AS
WITH r AS (SELECT * FROM raw.raw_superstore)
SELECT 'total_rows'                AS check_name, CAST(COUNT(*) AS VARCHAR) AS value FROM r
UNION ALL SELECT 'total_columns',
    CAST((SELECT COUNT(*) FROM duckdb_columns() WHERE table_name = 'raw_superstore') AS VARCHAR)
UNION ALL SELECT 'duplicate_full_rows',
    CAST(COUNT(*) - (SELECT COUNT(*) FROM (SELECT DISTINCT * FROM r)) AS VARCHAR) FROM r
UNION ALL SELECT 'distinct_order_lines',       CAST(COUNT(DISTINCT "Row ID") AS VARCHAR) FROM r
UNION ALL SELECT 'distinct_orders',            CAST(COUNT(DISTINCT "Order ID") AS VARCHAR) FROM r
UNION ALL SELECT 'distinct_customers',         CAST(COUNT(DISTINCT "Customer ID") AS VARCHAR) FROM r
UNION ALL SELECT 'distinct_customer_names',    CAST(COUNT(DISTINCT "Customer Name") AS VARCHAR) FROM r
UNION ALL SELECT 'distinct_products',          CAST(COUNT(DISTINCT "Product ID") AS VARCHAR) FROM r
UNION ALL SELECT 'distinct_product_names',     CAST(COUNT(DISTINCT "Product Name") AS VARCHAR) FROM r
UNION ALL SELECT 'distinct_categories',        CAST(COUNT(DISTINCT "Category") AS VARCHAR) FROM r
UNION ALL SELECT 'distinct_sub_categories',    CAST(COUNT(DISTINCT "Sub-Category") AS VARCHAR) FROM r
UNION ALL SELECT 'distinct_ship_modes',        CAST(COUNT(DISTINCT "Ship Mode") AS VARCHAR) FROM r
UNION ALL SELECT 'distinct_segments',          CAST(COUNT(DISTINCT "Segment") AS VARCHAR) FROM r
UNION ALL SELECT 'distinct_regions',           CAST(COUNT(DISTINCT "Region") AS VARCHAR) FROM r
UNION ALL SELECT 'distinct_states',            CAST(COUNT(DISTINCT "State") AS VARCHAR) FROM r
UNION ALL SELECT 'distinct_cities',            CAST(COUNT(DISTINCT "City") AS VARCHAR) FROM r
UNION ALL SELECT 'distinct_countries',         CAST(COUNT(DISTINCT "Country") AS VARCHAR) FROM r
UNION ALL SELECT 'distinct_postal_codes',      CAST(COUNT(DISTINCT "Postal Code") AS VARCHAR) FROM r
UNION ALL SELECT 'order_date_min',             CAST(MIN(try_strptime(trim("Order Date"), '%m/%d/%Y')::DATE) AS VARCHAR) FROM r
UNION ALL SELECT 'order_date_max',             CAST(MAX(try_strptime(trim("Order Date"), '%m/%d/%Y')::DATE) AS VARCHAR) FROM r
UNION ALL SELECT 'ship_date_min',              CAST(MIN(try_strptime(trim("Ship Date"),  '%m/%d/%Y')::DATE) AS VARCHAR) FROM r
UNION ALL SELECT 'ship_date_max',              CAST(MAX(try_strptime(trim("Ship Date"),  '%m/%d/%Y')::DATE) AS VARCHAR) FROM r
UNION ALL SELECT 'unparseable_order_dates',    CAST(COUNT(*) FILTER (WHERE try_strptime(trim("Order Date"), '%m/%d/%Y') IS NULL) AS VARCHAR) FROM r
UNION ALL SELECT 'unparseable_ship_dates',     CAST(COUNT(*) FILTER (WHERE try_strptime(trim("Ship Date"),  '%m/%d/%Y') IS NULL) AS VARCHAR) FROM r
UNION ALL SELECT 'ship_before_order_rows',     CAST(COUNT(*) FILTER (WHERE try_strptime(trim("Ship Date"),'%m/%d/%Y')::DATE < try_strptime(trim("Order Date"),'%m/%d/%Y')::DATE) AS VARCHAR) FROM r
UNION ALL SELECT 'unparseable_sales',          CAST(COUNT(*) FILTER (WHERE try_cast(trim("Sales") AS DECIMAL(18,4)) IS NULL) AS VARCHAR) FROM r
UNION ALL SELECT 'unparseable_quantity',       CAST(COUNT(*) FILTER (WHERE try_cast(trim("Quantity") AS INTEGER) IS NULL) AS VARCHAR) FROM r
UNION ALL SELECT 'unparseable_discount',       CAST(COUNT(*) FILTER (WHERE try_cast(trim("Discount") AS DECIMAL(6,4)) IS NULL) AS VARCHAR) FROM r
UNION ALL SELECT 'unparseable_profit',         CAST(COUNT(*) FILTER (WHERE try_cast(trim("Profit") AS DECIMAL(18,4)) IS NULL) AS VARCHAR) FROM r
UNION ALL SELECT 'quantity_zero_or_negative',  CAST(COUNT(*) FILTER (WHERE try_cast(trim("Quantity") AS INTEGER) <= 0) AS VARCHAR) FROM r
UNION ALL SELECT 'sales_zero_or_negative',     CAST(COUNT(*) FILTER (WHERE try_cast(trim("Sales") AS DECIMAL(18,4)) <= 0) AS VARCHAR) FROM r
UNION ALL SELECT 'discount_out_of_range',      CAST(COUNT(*) FILTER (WHERE try_cast(trim("Discount") AS DECIMAL(6,4)) < 0 OR try_cast(trim("Discount") AS DECIMAL(6,4)) > 1) AS VARCHAR) FROM r
UNION ALL SELECT 'discount_above_50_pct',      CAST(COUNT(*) FILTER (WHERE try_cast(trim("Discount") AS DECIMAL(6,4)) > 0.5) AS VARCHAR) FROM r
UNION ALL SELECT 'negative_profit_rows',       CAST(COUNT(*) FILTER (WHERE try_cast(trim("Profit") AS DECIMAL(18,4)) < 0) AS VARCHAR) FROM r
UNION ALL SELECT 'zero_profit_rows',           CAST(COUNT(*) FILTER (WHERE try_cast(trim("Profit") AS DECIMAL(18,4)) = 0) AS VARCHAR) FROM r
UNION ALL SELECT 'null_cells_total',           CAST(
      COUNT(*) FILTER (WHERE "Row ID" IS NULL) + COUNT(*) FILTER (WHERE "Order ID" IS NULL)
    + COUNT(*) FILTER (WHERE "Order Date" IS NULL) + COUNT(*) FILTER (WHERE "Ship Date" IS NULL)
    + COUNT(*) FILTER (WHERE "Ship Mode" IS NULL) + COUNT(*) FILTER (WHERE "Customer ID" IS NULL)
    + COUNT(*) FILTER (WHERE "Customer Name" IS NULL) + COUNT(*) FILTER (WHERE "Segment" IS NULL)
    + COUNT(*) FILTER (WHERE "Country" IS NULL) + COUNT(*) FILTER (WHERE "City" IS NULL)
    + COUNT(*) FILTER (WHERE "State" IS NULL) + COUNT(*) FILTER (WHERE "Postal Code" IS NULL)
    + COUNT(*) FILTER (WHERE "Region" IS NULL) + COUNT(*) FILTER (WHERE "Product ID" IS NULL)
    + COUNT(*) FILTER (WHERE "Category" IS NULL) + COUNT(*) FILTER (WHERE "Sub-Category" IS NULL)
    + COUNT(*) FILTER (WHERE "Product Name" IS NULL) + COUNT(*) FILTER (WHERE "Sales" IS NULL)
    + COUNT(*) FILTER (WHERE "Quantity" IS NULL) + COUNT(*) FILTER (WHERE "Discount" IS NULL)
    + COUNT(*) FILTER (WHERE "Profit" IS NULL) AS VARCHAR) FROM r
UNION ALL SELECT 'empty_string_cells',         CAST(COUNT(*) FILTER (WHERE trim("Order ID") = '' OR trim("Customer ID") = '' OR trim("Product ID") = '') AS VARCHAR) FROM r
UNION ALL SELECT 'postal_codes_under_5_chars', CAST(COUNT(*) FILTER (WHERE length(trim("Postal Code")) < 5) AS VARCHAR) FROM r
UNION ALL SELECT 'duplicate_row_id',           CAST(COUNT(*) - COUNT(DISTINCT "Row ID") AS VARCHAR) FROM r
UNION ALL SELECT 'duplicate_order_product_lines',
    CAST((SELECT COUNT(*) FROM (SELECT "Order ID", "Product ID" FROM r GROUP BY 1,2 HAVING COUNT(*) > 1)) AS VARCHAR)
UNION ALL SELECT 'total_sales_raw',            CAST(SUM(try_cast(trim("Sales") AS DECIMAL(18,4))) AS VARCHAR) FROM r
UNION ALL SELECT 'total_profit_raw',           CAST(SUM(try_cast(trim("Profit") AS DECIMAL(18,4))) AS VARCHAR) FROM r
UNION ALL SELECT 'total_quantity_raw',         CAST(SUM(try_cast(trim("Quantity") AS INTEGER)) AS VARCHAR) FROM r
UNION ALL SELECT 'sales_min',                  CAST(MIN(try_cast(trim("Sales") AS DECIMAL(18,4))) AS VARCHAR) FROM r
UNION ALL SELECT 'sales_max',                  CAST(MAX(try_cast(trim("Sales") AS DECIMAL(18,4))) AS VARCHAR) FROM r
UNION ALL SELECT 'profit_min',                 CAST(MIN(try_cast(trim("Profit") AS DECIMAL(18,4))) AS VARCHAR) FROM r
UNION ALL SELECT 'profit_max',                 CAST(MAX(try_cast(trim("Profit") AS DECIMAL(18,4))) AS VARCHAR) FROM r
UNION ALL SELECT 'quantity_max',               CAST(MAX(try_cast(trim("Quantity") AS INTEGER)) AS VARCHAR) FROM r
UNION ALL SELECT 'distinct_discount_levels',   CAST(COUNT(DISTINCT try_cast(trim("Discount") AS DECIMAL(6,4))) AS VARCHAR) FROM r
UNION ALL SELECT 'categories_whitespace_padded',
    CAST(COUNT(*) FILTER (WHERE "Category" <> trim("Category") OR "Sub-Category" <> trim("Sub-Category")
                              OR "Region" <> trim("Region") OR "Ship Mode" <> trim("Ship Mode")) AS VARCHAR) FROM r
UNION ALL SELECT 'non_us_country_rows',        CAST(COUNT(*) FILTER (WHERE "Country" <> 'United States') AS VARCHAR) FROM r
;
