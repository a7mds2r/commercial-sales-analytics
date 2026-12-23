-- =============================================================================
-- 08_validation_queries.sql
-- Purpose : assert that the warehouse is what it claims to be, and record the result.
-- Output  : analytics.validation_results
--           (check_id, category, check_name, expected, actual, status, note)
-- Status  : 'passed' | 'warning' | 'failed'  — computed here, never asserted by hand.
-- Every row in this table was produced by an executed query; the report
-- (reports/data_validation_report.md) reproduces it verbatim.
-- =============================================================================

DROP TABLE IF EXISTS analytics.validation_results;

CREATE TABLE analytics.validation_results AS
WITH src AS (
    SELECT
        (SELECT COUNT(*) FROM raw.raw_superstore)        AS raw_rows,
        (SELECT COUNT(*) FROM staging.clean_sales)       AS clean_rows,
        (SELECT COUNT(*) FROM analytics.fact_sales)      AS fact_rows,
        (SELECT COUNT(DISTINCT order_line_id) FROM analytics.fact_sales) AS fact_distinct_lines,
        (SELECT COUNT(DISTINCT order_id)      FROM analytics.fact_sales) AS fact_orders,
        (SELECT COUNT(DISTINCT customer_id)   FROM analytics.fact_sales) AS fact_customers,
        (SELECT COUNT(DISTINCT product_id)    FROM analytics.fact_sales) AS fact_products,
        (SELECT SUM(sales)   FROM analytics.fact_sales)  AS fact_sales,
        (SELECT SUM(profit)  FROM analytics.fact_sales)  AS fact_profit,
        (SELECT SUM(quantity) FROM analytics.fact_sales) AS fact_quantity,
        (SELECT COUNT(*) FROM staging.clean_sales WHERE NOT is_valid_row) AS invalid_rows
)
SELECT * FROM (
    -- ---------------------------------------------------------------- structural
    SELECT 'S01' AS check_id, 'structural' AS category,
           'Raw row count matches the documented dataset (9,994 order lines)' AS check_name,
           '9994' AS expected, CAST(raw_rows AS VARCHAR) AS actual,
           CASE WHEN raw_rows = 9994 THEN 'passed' ELSE 'failed' END AS status,
           'Source: Tableau Sample - Superstore' AS note FROM src
    UNION ALL SELECT 'S02','structural','Clean table row count equals raw row count',
           CAST(raw_rows AS VARCHAR), CAST(clean_rows AS VARCHAR),
           CASE WHEN clean_rows = raw_rows THEN 'passed' ELSE 'failed' END,
           'No row is dropped during cleaning' FROM src
    UNION ALL SELECT 'S03','structural','Fact table row count equals clean table row count',
           CAST(clean_rows AS VARCHAR), CAST(fact_rows AS VARCHAR),
           CASE WHEN fact_rows = clean_rows THEN 'passed' ELSE 'failed' END,
           'fact_sales grain = order line' FROM src
    UNION ALL SELECT 'S04','structural','Order-line identifier is unique in the fact table',
           CAST(fact_rows AS VARCHAR), CAST(fact_distinct_lines AS VARCHAR),
           CASE WHEN fact_distinct_lines = fact_rows THEN 'passed' ELSE 'failed' END,
           'order_line_id = source Row ID' FROM src
    UNION ALL SELECT 'S05','structural','Distinct orders equals the documented 5,009',
           '5009', CAST(fact_orders AS VARCHAR),
           CASE WHEN fact_orders = 5009 THEN 'passed' ELSE 'failed' END,
           'One order can contain several lines' FROM src
    UNION ALL SELECT 'S06','structural','Distinct customers equals the documented 793',
           '793', CAST(fact_customers AS VARCHAR),
           CASE WHEN fact_customers = 793 THEN 'passed' ELSE 'failed' END, '' FROM src
    UNION ALL SELECT 'S07','structural','Distinct products equals the documented 1,862',
           '1862', CAST(fact_products AS VARCHAR),
           CASE WHEN fact_products = 1862 THEN 'passed' ELSE 'failed' END, '' FROM src
    UNION ALL SELECT 'S08','structural','No row failed the critical parsing / range checks',
           '0', CAST(invalid_rows AS VARCHAR),
           CASE WHEN invalid_rows = 0 THEN 'passed' ELSE 'failed' END,
           'Flagged rows would be kept but excluded from analytics' FROM src
    -- ---------------------------------------------------------------- completeness
    UNION ALL SELECT 'C01','completeness','No missing values in fact measures',
           '0', CAST((SELECT COUNT(*) FROM analytics.fact_sales
                       WHERE sales IS NULL OR profit IS NULL OR quantity IS NULL
                          OR discount IS NULL OR order_date_key IS NULL
                          OR customer_id IS NULL OR product_id IS NULL) AS VARCHAR),
           CASE WHEN (SELECT COUNT(*) FROM analytics.fact_sales
                       WHERE sales IS NULL OR profit IS NULL OR quantity IS NULL
                          OR discount IS NULL OR order_date_key IS NULL
                          OR customer_id IS NULL OR product_id IS NULL) = 0
                THEN 'passed' ELSE 'failed' END, ''
    UNION ALL SELECT 'C02','completeness','Every fact row is assigned a discount band',
           '0', CAST((SELECT COUNT(*) FROM analytics.fact_sales WHERE discount_band IS NULL) AS VARCHAR),
           CASE WHEN (SELECT COUNT(*) FROM analytics.fact_sales WHERE discount_band IS NULL) = 0
                THEN 'passed' ELSE 'failed' END, 'Band rules cover 0-100%' 
    UNION ALL SELECT 'C03','completeness','dim_date covers every day between first and last order',
           '1', CAST((SELECT COUNT(*) FROM analytics.dim_date) - (SELECT date_diff('day', MIN(date_key), MAX(date_key)) + 1 FROM analytics.dim_date) + 1 AS VARCHAR),
           CASE WHEN (SELECT COUNT(*) FROM analytics.dim_date)
                     = (SELECT date_diff('day', MIN(date_key), MAX(date_key)) + 1 FROM analytics.dim_date)
                THEN 'passed' ELSE 'failed' END, 'No gap in the calendar'
    -- ---------------------------------------------------------------- domain rules
    UNION ALL SELECT 'D01','domain','Order dates fall inside 2014-01-01 .. 2017-12-31',
           '0', CAST((SELECT COUNT(*) FROM analytics.fact_sales
                       WHERE order_date_key < DATE '2014-01-01' OR order_date_key > DATE '2017-12-31') AS VARCHAR),
           CASE WHEN (SELECT COUNT(*) FROM analytics.fact_sales
                       WHERE order_date_key < DATE '2014-01-01' OR order_date_key > DATE '2017-12-31') = 0
                THEN 'passed' ELSE 'failed' END, ''
    UNION ALL SELECT 'D02','domain','Ship date is never before order date',
           '0', CAST((SELECT COUNT(*) FROM analytics.fact_sales WHERE ship_date_key < order_date_key) AS VARCHAR),
           CASE WHEN (SELECT COUNT(*) FROM analytics.fact_sales WHERE ship_date_key < order_date_key) = 0
                THEN 'passed' ELSE 'failed' END, ''
    UNION ALL SELECT 'D03','domain','Ship duration is between 0 and 30 days',
           '0', CAST((SELECT COUNT(*) FROM analytics.fact_sales WHERE ship_days < 0 OR ship_days > 30) AS VARCHAR),
           CASE WHEN (SELECT COUNT(*) FROM analytics.fact_sales WHERE ship_days < 0 OR ship_days > 30) = 0
                THEN 'passed' ELSE 'failed' END, 'No negative or absurd transit times'
    UNION ALL SELECT 'D04','domain','Quantity is a positive integer',
           '0', CAST((SELECT COUNT(*) FROM analytics.fact_sales WHERE quantity <= 0 OR quantity IS NULL) AS VARCHAR),
           CASE WHEN (SELECT COUNT(*) FROM analytics.fact_sales WHERE quantity <= 0 OR quantity IS NULL) = 0
                THEN 'passed' ELSE 'failed' END, ''
    UNION ALL SELECT 'D05','domain','Discount is inside the 0 .. 1 range',
           '0', CAST((SELECT COUNT(*) FROM analytics.fact_sales WHERE discount < 0 OR discount > 1) AS VARCHAR),
           CASE WHEN (SELECT COUNT(*) FROM analytics.fact_sales WHERE discount < 0 OR discount > 1) = 0
                THEN 'passed' ELSE 'failed' END, ''
    UNION ALL SELECT 'D06','domain','Sales are strictly positive',
           '0', CAST((SELECT COUNT(*) FROM analytics.fact_sales WHERE sales <= 0) AS VARCHAR),
           CASE WHEN (SELECT COUNT(*) FROM analytics.fact_sales WHERE sales <= 0) = 0
                THEN 'passed' ELSE 'failed' END, 'No returns or credit lines exist in this dataset'
    UNION ALL SELECT 'D07','domain','Profit may be negative (valid business case, not an error)',
           'info', CAST((SELECT COUNT(*) FROM analytics.fact_sales WHERE profit < 0) AS VARCHAR),
           'warning', 'Negative-profit lines are kept; they are the subject of the analysis'
    -- ---------------------------------------------------------------- money totals
    UNION ALL SELECT 'M01','financial','Total sales equals 2,297,200.86',
           '2297200.86', CAST(ROUND(fact_sales, 2) AS VARCHAR),
           CASE WHEN ROUND(fact_sales, 2) = 2297200.86 THEN 'passed' ELSE 'failed' END,
           'Independent of the dashboard' FROM src
    UNION ALL SELECT 'M02','financial','Total profit equals 286,397.02',
           '286397.02', CAST(ROUND(fact_profit, 2) AS VARCHAR),
           CASE WHEN ROUND(fact_profit, 2) = 286397.02 THEN 'passed' ELSE 'failed' END, '' FROM src
    UNION ALL SELECT 'M03','financial','Total quantity equals 37,873',
           '37873', CAST(fact_quantity AS VARCHAR),
           CASE WHEN fact_quantity = 37873 THEN 'passed' ELSE 'failed' END, '' FROM src
    UNION ALL SELECT 'M04','financial','Sum of category sales equals total sales',
           CAST(ROUND((SELECT SUM(sales) FROM analytics.fact_sales), 2) AS VARCHAR),
           CAST(ROUND((SELECT SUM(sales) FROM analytics.vw_profit_by_category), 2) AS VARCHAR),
           CASE WHEN ROUND((SELECT SUM(sales) FROM analytics.vw_profit_by_category), 2)
                   = ROUND((SELECT SUM(sales) FROM analytics.fact_sales), 2)
                THEN 'passed' ELSE 'failed' END, 'Aggregation consistency'
    UNION ALL SELECT 'M05','financial','Sum of monthly sales equals total sales',
           CAST(ROUND((SELECT SUM(sales) FROM analytics.fact_sales), 2) AS VARCHAR),
           CAST(ROUND((SELECT SUM(sales) FROM analytics.vw_sales_by_month), 2) AS VARCHAR),
           CASE WHEN ROUND((SELECT SUM(sales) FROM analytics.vw_sales_by_month), 2)
                   = ROUND((SELECT SUM(sales) FROM analytics.fact_sales), 2)
                THEN 'passed' ELSE 'failed' END, 'Aggregation consistency'
    UNION ALL SELECT 'M06','financial','Order-level profit equals line-level profit',
           CAST(ROUND((SELECT SUM(profit) FROM analytics.fact_sales), 2) AS VARCHAR),
           CAST(ROUND((SELECT SUM(profit) FROM analytics.vw_order_summary), 2) AS VARCHAR),
           CASE WHEN ROUND((SELECT SUM(profit) FROM analytics.vw_order_summary), 2)
                   = ROUND((SELECT SUM(profit) FROM analytics.fact_sales), 2)
                THEN 'passed' ELSE 'failed' END, 'The two grains reconcile'
    UNION ALL SELECT 'M07','financial','Profit margin in vw_kpi_overview equals profit / sales',
           CAST(ROUND((SELECT SUM(profit)/SUM(sales) FROM analytics.fact_sales), 10) AS VARCHAR),
           CAST(ROUND((SELECT profit_margin FROM analytics.vw_kpi_overview), 10) AS VARCHAR),
           CASE WHEN ROUND((SELECT profit_margin FROM analytics.vw_kpi_overview), 10)
                   = ROUND((SELECT SUM(profit)/SUM(sales) FROM analytics.fact_sales), 10)
                THEN 'passed' ELSE 'failed' END, 'Aggregate ratio, not an average of ratios'
    -- ---------------------------------------------------------------- referential integrity
    UNION ALL SELECT 'R01','referential','Every fact customer exists in dim_customer',
           '0', CAST((SELECT COUNT(*) FROM analytics.fact_sales f
                       LEFT JOIN analytics.dim_customer c USING (customer_id) WHERE c.customer_id IS NULL) AS VARCHAR),
           CASE WHEN (SELECT COUNT(*) FROM analytics.fact_sales f
                       LEFT JOIN analytics.dim_customer c USING (customer_id) WHERE c.customer_id IS NULL) = 0
                THEN 'passed' ELSE 'failed' END, ''
    UNION ALL SELECT 'R02','referential','Every fact product exists in dim_product',
           '0', CAST((SELECT COUNT(*) FROM analytics.fact_sales f
                       LEFT JOIN analytics.dim_product p USING (product_id) WHERE p.product_id IS NULL) AS VARCHAR),
           CASE WHEN (SELECT COUNT(*) FROM analytics.fact_sales f
                       LEFT JOIN analytics.dim_product p USING (product_id) WHERE p.product_id IS NULL) = 0
                THEN 'passed' ELSE 'failed' END, ''
    UNION ALL SELECT 'R03','referential','Every fact geography exists in dim_geography',
           '0', CAST((SELECT COUNT(*) FROM analytics.fact_sales f
                       LEFT JOIN analytics.dim_geography g USING (geo_key) WHERE g.geo_key IS NULL) AS VARCHAR),
           CASE WHEN (SELECT COUNT(*) FROM analytics.fact_sales f
                       LEFT JOIN analytics.dim_geography g USING (geo_key) WHERE g.geo_key IS NULL) = 0
                THEN 'passed' ELSE 'failed' END, ''
    UNION ALL SELECT 'R04','referential','Every fact order date exists in dim_date',
           '0', CAST((SELECT COUNT(*) FROM analytics.fact_sales f
                       LEFT JOIN analytics.dim_date d ON d.date_key = f.order_date_key WHERE d.date_key IS NULL) AS VARCHAR),
           CASE WHEN (SELECT COUNT(*) FROM analytics.fact_sales f
                       LEFT JOIN analytics.dim_date d ON d.date_key = f.order_date_key WHERE d.date_key IS NULL) = 0
                THEN 'passed' ELSE 'failed' END, ''
    UNION ALL SELECT 'R05','referential','Every fact ship mode exists in dim_shipping',
           '0', CAST((SELECT COUNT(*) FROM analytics.fact_sales f
                       LEFT JOIN analytics.dim_shipping s USING (ship_mode) WHERE s.ship_mode IS NULL) AS VARCHAR),
           CASE WHEN (SELECT COUNT(*) FROM analytics.fact_sales f
                       LEFT JOIN analytics.dim_shipping s USING (ship_mode) WHERE s.ship_mode IS NULL) = 0
                THEN 'passed' ELSE 'failed' END, ''
    -- ---------------------------------------------------------------- data-quality warnings
    UNION ALL SELECT 'Q01','data_quality','Product name is unique per product id',
           '0', CAST((SELECT COUNT(*) FROM (SELECT product_id FROM analytics.dim_product
                                             GROUP BY product_id HAVING COUNT(DISTINCT product_name) > 1)) AS VARCHAR),
           CASE WHEN (SELECT COUNT(*) FROM (SELECT product_id FROM analytics.dim_product
                                             GROUP BY product_id HAVING COUNT(DISTINCT product_name) > 1)) = 0
                THEN 'passed' ELSE 'warning' END, 'A name change would show up here'
    UNION ALL SELECT 'Q02','data_quality','Order lines sharing order id + product id (possible duplicates)',
           'info', CAST((SELECT COUNT(*) FROM (SELECT order_id, product_id FROM analytics.fact_sales
                                                GROUP BY 1,2 HAVING COUNT(*) > 1)) AS VARCHAR),
           'warning', 'Investigated in the findings report: legitimate repeated lines, not deleted'
    UNION ALL SELECT 'Q03','data_quality','Postal codes normalised by left-padding',
           'info', CAST((SELECT COUNT(*) FROM staging.clean_sales WHERE postal_code <> postal_code_source) AS VARCHAR),
           'warning', 'Source lost leading zeros; geography keys only, money unaffected'
    UNION ALL SELECT 'Q04','data_quality','Rows with zero profit',
           'info', CAST((SELECT COUNT(*) FROM analytics.fact_sales WHERE profit = 0) AS VARCHAR),
           'warning', 'Valid business case (break-even lines), kept'
    UNION ALL SELECT 'Q05','data_quality','Missing shipping cost and unit cost in the source',
           'unavailable', 'unavailable', 'warning',
           'Not measurable from this dataset; no value was invented to fill the gap'
) t;

-- Convenience view for the report and the dashboard's validation banner.
CREATE OR REPLACE VIEW analytics.vw_validation_summary AS
SELECT status, COUNT(*) AS checks
FROM analytics.validation_results
GROUP BY status
ORDER BY status;
