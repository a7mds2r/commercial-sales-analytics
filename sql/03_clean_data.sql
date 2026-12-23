-- =============================================================================
-- 03_clean_data.sql
-- Purpose : type, normalise and validate the raw table. No row is dropped.
-- Output  : staging.clean_sales  (order-line grain, 9,994 rows expected)
--           staging.transform_log (one row per documented rule, with affected rows)
--
-- CLEANING RULES (each one is also written to staging.transform_log)
-- R1  Column names normalised to snake_case; original names kept in data_dictionary.md.
-- R2  Dates parsed from the source format MM/DD/YYYY. Verified: 0 unparseable rows.
--     The source is month-first (it contains rows such as 6/14/2014), so %m/%d/%Y is
--     the only reading consistent with the whole file.
-- R3  Money and discount cast to DECIMAL (no float rounding at this stage).
-- R4  ship_days = ship_date - order_date, in days.
-- R5  Postal codes kept as VARCHAR. 449 codes are 4 characters long because the source
--     lost a leading zero (e.g. 6824 = 06824, Fairfield CT). Left-padded to 5 with '0'
--     only when the value is numeric and shorter than 5. This affects geography keys
--     only, never money. Original value preserved in postal_code_source.
-- R6  All text fields trimmed; categorical values are NOT re-cased or merged because
--     profiling shows they are already consistent (3 categories, 17 sub-categories,
--     4 regions, 3 segments, 4 ship modes, 1 country).
-- R7  No missing values exist in the source (0 null cells), so no imputation is needed
--     and none is performed. Missing-value rules would be recorded here if needed.
-- R8  Records are never deleted: negative-profit lines (1,871) and zero-profit lines (65)
--     are valid business cases, not data errors.
-- R9  Every row carries its source Row ID as row_id, so any figure can be traced back
--     to the raw file.
-- =============================================================================

DROP TABLE IF EXISTS staging.clean_sales;

CREATE TABLE staging.clean_sales AS
SELECT
    CAST(trim("Row ID")        AS INTEGER)       AS row_id,
    trim("Order ID")                             AS order_id,
    try_strptime(trim("Order Date"), '%m/%d/%Y')::DATE AS order_date,
    try_strptime(trim("Ship Date"),  '%m/%d/%Y')::DATE AS ship_date,
    trim("Ship Mode")                            AS ship_mode,
    trim("Customer ID")                          AS customer_id,
    trim("Customer Name")                        AS customer_name,
    trim("Segment")                              AS segment,
    trim("Country")                              AS country,
    trim("City")                                 AS city,
    trim("State")                                AS state,
    trim("Postal Code")                          AS postal_code_source,
    CASE
        WHEN length(trim("Postal Code")) < 5 AND try_cast(trim("Postal Code") AS BIGINT) IS NOT NULL
        THEN lpad(trim("Postal Code"), 5, '0')
        ELSE trim("Postal Code")
    END                                          AS postal_code,
    trim("Region")                               AS region,
    trim("Product ID")                           AS product_id,
    trim("Category")                             AS category,
    trim("Sub-Category")                         AS sub_category,
    trim("Product Name")                         AS product_name,
    try_cast(trim("Sales")    AS DECIMAL(18,4))  AS sales,
    try_cast(trim("Quantity") AS INTEGER)        AS quantity,
    try_cast(trim("Discount") AS DECIMAL(6,4))   AS discount,
    try_cast(trim("Profit")   AS DECIMAL(18,4))  AS profit,
    date_diff('day',
        try_strptime(trim("Order Date"), '%m/%d/%Y')::DATE,
        try_strptime(trim("Ship Date"),  '%m/%d/%Y')::DATE) AS ship_days,
    -- validity flag: every field the analysis depends on parsed and is in range
    (
        try_strptime(trim("Order Date"), '%m/%d/%Y') IS NOT NULL
        AND try_strptime(trim("Ship Date"),  '%m/%d/%Y') IS NOT NULL
        AND try_cast(trim("Sales")    AS DECIMAL(18,4)) IS NOT NULL
        AND try_cast(trim("Quantity") AS INTEGER)       IS NOT NULL
        AND try_cast(trim("Discount") AS DECIMAL(6,4))  IS NOT NULL
        AND try_cast(trim("Profit")   AS DECIMAL(18,4)) IS NOT NULL
        AND try_cast(trim("Quantity") AS INTEGER) > 0
        AND try_cast(trim("Discount") AS DECIMAL(6,4)) BETWEEN 0 AND 1
        AND trim("Order ID") <> ''
        AND trim("Customer ID") <> ''
        AND trim("Product ID") <> ''
    ) AS is_valid_row
FROM raw.raw_superstore;

-- Documented transformation log ------------------------------------------------
DROP TABLE IF EXISTS staging.transform_log;

CREATE TABLE staging.transform_log AS
SELECT 'R1' AS rule_id, 'Normalise column names to snake_case' AS rule_description,
       (SELECT COUNT(*) FROM staging.clean_sales) AS rows_affected,
       'Renaming only; values unchanged' AS note
UNION ALL SELECT 'R2', 'Parse Order Date and Ship Date from MM/DD/YYYY to DATE',
       (SELECT COUNT(*) FROM staging.clean_sales WHERE order_date IS NOT NULL AND ship_date IS NOT NULL),
       '0 parse failures'
UNION ALL SELECT 'R3', 'Cast Sales, Profit, Discount, Quantity to DECIMAL/INTEGER',
       (SELECT COUNT(*) FROM staging.clean_sales),
       'No rounding applied at this stage'
UNION ALL SELECT 'R4', 'Derive ship_days = ship_date - order_date',
       (SELECT COUNT(*) FROM staging.clean_sales WHERE ship_days IS NOT NULL),
       'Shipping duration in calendar days'
UNION ALL SELECT 'R5', 'Left-pad numeric postal codes shorter than 5 characters',
       (SELECT COUNT(*) FROM staging.clean_sales WHERE postal_code <> postal_code_source),
       'Source lost leading zeros; original value kept in postal_code_source'
UNION ALL SELECT 'R6', 'Trim text fields; do not merge categorical values',
       (SELECT COUNT(*) FROM staging.clean_sales),
       'Categorical values already consistent'
UNION ALL SELECT 'R7', 'No imputation: the source contains no missing values',
       0,
       'Nothing invented; nothing filled'
UNION ALL SELECT 'R8', 'Keep negative and zero profit lines',
       (SELECT COUNT(*) FROM staging.clean_sales WHERE profit <= 0),
       'Valid business cases, never deleted'
UNION ALL SELECT 'R9', 'Preserve source Row ID as row_id',
       (SELECT COUNT(*) FROM staging.clean_sales),
       'Enables line-level traceability back to the raw file'
UNION ALL SELECT 'R10', 'Flag rows that fail critical parsing or range checks',
       (SELECT COUNT(*) FROM staging.clean_sales WHERE NOT is_valid_row),
       'Flagged rows are kept and excluded only from analytics if the count were > 0';
