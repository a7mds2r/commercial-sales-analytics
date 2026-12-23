-- =============================================================================
-- 05_create_dimensions.sql
-- Purpose : build the conformed dimensions of the star schema.
-- Grain   : one row per natural key of each dimension.
-- Each block states why the dimension earns its place; a dimension that carries no
-- analysis value would only make the model look sophisticated.
-- =============================================================================

-- dim_date: one row per calendar day in the covered range. Needed for month, quarter,
-- year, weekday and seasonality work, and to guarantee complete periods (days with no
-- orders still exist, which is what makes "incomplete period" checks honest).
DROP TABLE IF EXISTS analytics.dim_date;
CREATE TABLE analytics.dim_date AS
WITH bounds AS (
    SELECT MIN(order_date) AS d0, MAX(order_date) AS d1 FROM staging.enriched_sales
),
days AS (
    SELECT UNNEST(generate_series(d0, d1, INTERVAL 1 DAY))::DATE AS date_key FROM bounds
)
SELECT
    date_key,
    EXTRACT(YEAR    FROM date_key)::INTEGER          AS year,
    EXTRACT(QUARTER FROM date_key)::INTEGER          AS quarter,
    EXTRACT(MONTH   FROM date_key)::INTEGER          AS month,
    strftime(date_key, '%B')                         AS month_name,
    strftime(date_key, '%b')                         AS month_short,
    strftime(date_key, '%Y-%m')                      AS year_month,
    (EXTRACT(YEAR FROM date_key)::INTEGER * 100
        + EXTRACT(QUARTER FROM date_key)::INTEGER)   AS year_quarter,
    EXTRACT(DAY     FROM date_key)::INTEGER          AS day_of_month,
    EXTRACT(ISODOW  FROM date_key)::INTEGER          AS iso_day_of_week,
    strftime(date_key, '%A')                         AS day_name,
    (EXTRACT(ISODOW FROM date_key) IN (6, 7))        AS is_weekend,
    EXTRACT(WEEK    FROM date_key)::INTEGER          AS iso_week,
    (EXTRACT(MONTH FROM date_key) IN (12, 1, 2))     AS is_winter,
    (EXTRACT(MONTH FROM date_key) IN (3, 4, 5))      AS is_spring,
    (EXTRACT(MONTH FROM date_key) IN (6, 7, 8))      AS is_summer,
    (EXTRACT(MONTH FROM date_key) IN (9, 10, 11))    AS is_autumn
FROM days;

-- dim_customer: attributes only (identity, segment, activity window). Lifetime money
-- metrics deliberately do NOT live here: they belong to vw_customer_profitability, so
-- the dimension stays a dimension and never carries filter-dependent aggregates.
DROP TABLE IF EXISTS analytics.dim_customer;
CREATE TABLE analytics.dim_customer AS
SELECT
    customer_id,
    ANY_VALUE(customer_name) AS customer_name,
    ANY_VALUE(segment)       AS segment,
    MIN(order_date)          AS first_order_date,
    MAX(order_date)          AS last_order_date,
    COUNT(DISTINCT order_id) AS lifetime_orders
FROM staging.enriched_sales
GROUP BY customer_id;

-- dim_product: one row per product id (name uniqueness is checked in 08).
DROP TABLE IF EXISTS analytics.dim_product;
CREATE TABLE analytics.dim_product AS
SELECT
    product_id,
    ANY_VALUE(product_name) AS product_name,
    ANY_VALUE(category)     AS category,
    ANY_VALUE(sub_category) AS sub_category
FROM staging.enriched_sales
GROUP BY product_id;

-- dim_geography: city / state / postal code / region. Keyed by a readable composite
-- because the source has no geography id and one city name can appear in several states.
DROP TABLE IF EXISTS analytics.dim_geography;
CREATE TABLE analytics.dim_geography AS
WITH g AS (
    SELECT DISTINCT
        country, region, state, city, postal_code,
        city || '|' || state || '|' || postal_code AS geo_key
    FROM staging.enriched_sales
)
SELECT
    geo_key,
    row_number() OVER (ORDER BY region, state, city, postal_code) AS geo_id,
    country, region, state, city, postal_code
FROM g;

-- dim_shipping: four ship modes with a presentation-only service rank.
-- No shipping cost exists in the dataset, so this dimension carries no cost attribute.
DROP TABLE IF EXISTS analytics.dim_shipping;
CREATE TABLE analytics.dim_shipping AS
SELECT
    ship_mode,
    CASE ship_mode
        WHEN 'Same Day'       THEN 1
        WHEN 'First Class'    THEN 2
        WHEN 'Second Class'   THEN 3
        WHEN 'Standard Class' THEN 4
    END                        AS service_rank,
    COUNT(*)                   AS line_count,
    ROUND(AVG(ship_days), 2)   AS avg_ship_days,
    MIN(ship_days)             AS min_ship_days,
    MAX(ship_days)             AS max_ship_days
FROM staging.enriched_sales
GROUP BY ship_mode;
