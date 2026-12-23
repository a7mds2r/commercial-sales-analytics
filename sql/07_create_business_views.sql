-- =============================================================================
-- 07_create_business_views.sql
-- Purpose : the reusable analytical layer. Every KPI in the notebooks, the dashboard,
--           the Power BI exports and the findings report is read from one of these
--           views — no figure is ever hardcoded downstream.
--
-- KPI RULES APPLIED IN EVERY VIEW
--   profit_margin        = SUM(profit) / SUM(sales)   (aggregate ratio, never an average
--                          of row-level ratios)
--   avg_order_value      = SUM(sales) / COUNT(DISTINCT order_id)
--   avg_discount         = SUM(sales * discount) / SUM(sales)  (sales-weighted; a simple
--                          line average is exposed only where explicitly named)
--   growth               = NULL when the previous period is 0 or missing, never 0% and
--                          never infinite
--   grain                = stated in every view name and comment (line vs order)
-- =============================================================================

-- ---------------------------------------------------------------------------
-- Base view used by the dashboard for filtering. Line grain, fully denormalised.
-- ---------------------------------------------------------------------------
CREATE OR REPLACE VIEW analytics.vw_dashboard_fact AS
SELECT
    f.order_line_id, f.order_id, f.order_date_key, f.ship_date_key,
    f.sales, f.quantity, f.discount, f.profit, f.ship_days,
    f.discount_band, f.is_discounted, f.line_profit_margin, f.is_loss_line,
    c.customer_id, c.customer_name, c.segment,
    p.product_id, p.product_name, p.category, p.sub_category,
    g.region, g.state, g.city, g.postal_code,
    f.ship_mode,
    d.year, d.quarter, d.month, d.month_name, d.year_month, d.year_quarter
FROM analytics.fact_sales f
JOIN analytics.dim_customer  c ON c.customer_id = f.customer_id
JOIN analytics.dim_product   p ON p.product_id  = f.product_id
JOIN analytics.dim_geography g ON g.geo_key     = f.geo_key
JOIN analytics.dim_date      d ON d.date_key    = f.order_date_key;

-- ---------------------------------------------------------------------------
-- Executive KPIs. One row, whole dataset. Same definitions as the dashboard cards.
-- ---------------------------------------------------------------------------
CREATE OR REPLACE VIEW analytics.vw_kpi_overview AS
SELECT
    SUM(sales)                                              AS total_sales,
    SUM(profit)                                             AS total_profit,
    SUM(profit) / SUM(sales)                                AS profit_margin,
    COUNT(DISTINCT order_id)                                AS total_orders,
    COUNT(DISTINCT customer_id)                             AS total_customers,
    SUM(quantity)                                           AS total_quantity,
    COUNT(*)                                                AS total_order_lines,
    SUM(sales) / COUNT(DISTINCT order_id)                   AS avg_order_value,
    SUM(profit) / COUNT(DISTINCT order_id)                  AS avg_profit_per_order,
    SUM(profit) / COUNT(DISTINCT customer_id)               AS avg_profit_per_customer,
    SUM(sales)  / COUNT(DISTINCT customer_id)               AS avg_sales_per_customer,
    SUM(sales * discount) / SUM(sales)                      AS avg_discount_weighted,
    AVG(discount)                                           AS avg_discount_line,
    COUNT(*) FILTER (WHERE is_discounted) * 1.0 / COUNT(*)  AS share_discounted_lines,
    SUM(sales) FILTER (WHERE is_loss_line) / SUM(sales)     AS negative_profit_sales_share,
    COUNT(*) FILTER (WHERE is_loss_line) * 1.0 / COUNT(*)   AS share_loss_lines,
    MIN(order_date_key)                                     AS first_order_date,
    MAX(order_date_key)                                     AS last_order_date
FROM analytics.fact_sales;

-- ---------------------------------------------------------------------------
-- Time series: year, quarter, month. Growth is NULL when the baseline is 0/missing.
-- ---------------------------------------------------------------------------
CREATE OR REPLACE VIEW analytics.vw_sales_by_year AS
WITH y AS (
    SELECT year,
           SUM(sales)  AS sales,
           SUM(profit) AS profit,
           COUNT(DISTINCT order_id) AS orders,
           COUNT(DISTINCT customer_id) AS customers
    FROM analytics.vw_dashboard_fact
    GROUP BY year
)
SELECT
    year, sales, profit,
    profit / NULLIF(sales, 0)                       AS profit_margin,
    orders, customers,
    sales  / NULLIF(orders, 0)                      AS avg_order_value,
    sales  / NULLIF(LAG(sales)  OVER (ORDER BY year), 0) - 1 AS sales_growth_yoy,
    profit / NULLIF(LAG(profit) OVER (ORDER BY year), 0) - 1 AS profit_growth_yoy
FROM y
ORDER BY year;

CREATE OR REPLACE VIEW analytics.vw_sales_by_quarter AS
WITH q AS (
    SELECT year, quarter,
           SUM(sales)  AS sales,
           SUM(profit) AS profit,
           COUNT(DISTINCT order_id) AS orders
    FROM analytics.vw_dashboard_fact
    GROUP BY year, quarter
)
SELECT
    year, quarter,
    year * 100 + quarter                            AS year_quarter,
    sales, profit,
    profit / NULLIF(sales, 0)                       AS profit_margin,
    orders,
    sales / NULLIF(LAG(sales) OVER (ORDER BY year, quarter), 0) - 1 AS sales_growth_qoq
FROM q
ORDER BY year, quarter;

CREATE OR REPLACE VIEW analytics.vw_sales_by_month AS
WITH m AS (
    SELECT year, month, year_month,
           MIN(order_date_key) AS month_start,
           SUM(sales)  AS sales,
           SUM(profit) AS profit,
           COUNT(DISTINCT order_id) AS orders,
           COUNT(DISTINCT customer_id) AS customers
    FROM analytics.vw_dashboard_fact
    GROUP BY year, month, year_month
),
last_month AS (
    SELECT strftime(MAX(order_date_key), '%Y-%m') AS ym, MAX(order_date_key) AS last_date
    FROM analytics.fact_sales
)
SELECT
    m.year, m.month, m.year_month, m.month_start,
    m.sales, m.profit,
    m.profit / NULLIF(m.sales, 0)                    AS profit_margin,
    m.orders, m.customers,
    m.sales  / NULLIF(LAG(m.sales)  OVER (ORDER BY m.year, m.month), 0) - 1 AS sales_growth_mom,
    m.profit / NULLIF(LAG(m.profit) OVER (ORDER BY m.year, m.month), 0) - 1 AS profit_growth_mom,
    m.sales  / NULLIF(LAG(m.sales, 12)  OVER (ORDER BY m.year, m.month), 0) - 1 AS sales_growth_yoy,
    (m.year_month = (SELECT ym FROM last_month))     AS is_last_month,
    (m.year_month = (SELECT ym FROM last_month)
        AND (SELECT last_date FROM last_month) < (date_trunc('month', m.month_start) + INTERVAL 1 MONTH - INTERVAL 1 DAY)::DATE) AS is_incomplete_month
FROM m
ORDER BY m.year, m.month;

-- Seasonality on the calendar month (all years pooled, plus the per-year detail).
CREATE OR REPLACE VIEW analytics.vw_seasonality_month AS
WITH pooled AS (
    SELECT month,
           ANY_VALUE(month_name) AS month_name,
           SUM(sales)  AS sales_all_years,
           SUM(profit) AS profit_all_years,
           COUNT(DISTINCT order_id) AS orders_all_years,
           COUNT(DISTINCT year)     AS years_covered
    FROM analytics.vw_dashboard_fact
    GROUP BY month
),
per_year AS (
    SELECT month, year, SUM(sales) AS sales, SUM(profit) AS profit
    FROM analytics.vw_dashboard_fact
    GROUP BY month, year
)
SELECT
    p.month, p.month_name, p.years_covered,
    p.sales_all_years, p.profit_all_years,
    p.profit_all_years / NULLIF(p.sales_all_years, 0) AS profit_margin_all_years,
    p.orders_all_years,
    p.sales_all_years / p.years_covered                AS avg_sales_per_year,
    p.profit_all_years / p.years_covered               AS avg_profit_per_year,
    (SELECT AVG(sales)  FROM per_year y WHERE y.month = p.month) AS avg_monthly_sales,
    (SELECT STDDEV_SAMP(sales) FROM per_year y WHERE y.month = p.month) AS sd_monthly_sales,
    (SELECT MIN(sales) FROM per_year y WHERE y.month = p.month) AS min_monthly_sales,
    (SELECT MAX(sales) FROM per_year y WHERE y.month = p.month) AS max_monthly_sales
FROM pooled p
ORDER BY p.month;

-- ---------------------------------------------------------------------------
-- Profitability by dimension
-- ---------------------------------------------------------------------------
CREATE OR REPLACE VIEW analytics.vw_profit_by_category AS
SELECT
    p.category,
    SUM(f.sales)                             AS sales,
    SUM(f.profit)                            AS profit,
    SUM(f.profit) / NULLIF(SUM(f.sales), 0)  AS profit_margin,
    COUNT(*)                                 AS order_lines,
    COUNT(DISTINCT f.order_id)               AS orders,
    SUM(f.quantity)                          AS quantity,
    SUM(f.sales * f.discount) / SUM(f.sales) AS avg_discount_weighted,
    COUNT(*) FILTER (WHERE f.is_loss_line) * 1.0 / COUNT(*) AS share_loss_lines,
    SUM(f.sales) / SUM(SUM(f.sales)) OVER ()  AS sales_share,
    SUM(f.profit) / SUM(SUM(f.profit)) OVER () AS profit_share
FROM analytics.fact_sales f
JOIN analytics.dim_product p USING (product_id)
GROUP BY p.category
ORDER BY profit DESC;

CREATE OR REPLACE VIEW analytics.vw_profit_by_subcategory AS
SELECT
    p.category, p.sub_category,
    SUM(f.sales)                             AS sales,
    SUM(f.profit)                            AS profit,
    SUM(f.profit) / NULLIF(SUM(f.sales), 0)  AS profit_margin,
    COUNT(DISTINCT f.order_id)               AS orders,
    SUM(f.sales * f.discount) / SUM(f.sales) AS avg_discount_weighted,
    COUNT(*) FILTER (WHERE f.is_loss_line) * 1.0 / COUNT(*) AS share_loss_lines
FROM analytics.fact_sales f
JOIN analytics.dim_product p USING (product_id)
GROUP BY p.category, p.sub_category
ORDER BY profit DESC;

CREATE OR REPLACE VIEW analytics.vw_profit_by_region AS
SELECT
    g.region,
    SUM(f.sales)                             AS sales,
    SUM(f.profit)                            AS profit,
    SUM(f.profit) / NULLIF(SUM(f.sales), 0)  AS profit_margin,
    COUNT(DISTINCT f.order_id)               AS orders,
    COUNT(DISTINCT f.customer_id)            AS customers,
    SUM(f.sales * f.discount) / SUM(f.sales) AS avg_discount_weighted,
    COUNT(*) FILTER (WHERE f.is_loss_line) * 1.0 / COUNT(*) AS share_loss_lines,
    SUM(f.sales) / SUM(SUM(f.sales)) OVER () AS sales_share
FROM analytics.fact_sales f
JOIN analytics.dim_geography g USING (geo_key)
GROUP BY g.region
ORDER BY profit DESC;

CREATE OR REPLACE VIEW analytics.vw_profit_by_state AS
SELECT
    g.region, g.state,
    SUM(f.sales)                             AS sales,
    SUM(f.profit)                            AS profit,
    SUM(f.profit) / NULLIF(SUM(f.sales), 0)  AS profit_margin,
    COUNT(DISTINCT f.order_id)               AS orders,
    COUNT(*) FILTER (WHERE f.is_loss_line) * 1.0 / COUNT(*) AS share_loss_lines
FROM analytics.fact_sales f
JOIN analytics.dim_geography g USING (geo_key)
GROUP BY g.region, g.state
ORDER BY profit DESC;

-- Product performance, with revenue rank vs profit rank so "high revenue, low profit"
-- products are visible instead of inferred.
CREATE OR REPLACE VIEW analytics.vw_product_performance AS
WITH prod AS (
    SELECT
        p.product_id, p.product_name, p.category, p.sub_category,
        SUM(f.sales)                             AS sales,
        SUM(f.profit)                            AS profit,
        SUM(f.profit) / NULLIF(SUM(f.sales), 0)  AS profit_margin,
        SUM(f.quantity)                          AS quantity,
        COUNT(DISTINCT f.order_id)               AS orders,
        SUM(f.sales * f.discount) / SUM(f.sales) AS avg_discount_weighted
    FROM analytics.fact_sales f
    JOIN analytics.dim_product p USING (product_id)
    GROUP BY p.product_id, p.product_name, p.category, p.sub_category
)
SELECT
    *,
    rank() OVER (ORDER BY sales DESC)   AS sales_rank,
    rank() OVER (ORDER BY profit DESC)  AS profit_rank,
    (rank() OVER (ORDER BY sales DESC) - rank() OVER (ORDER BY profit DESC)) AS rank_gap,
    (profit < 0)                        AS is_loss_product
FROM prod;

CREATE OR REPLACE VIEW analytics.vw_high_sales_low_margin_products AS
WITH thresholds AS (
    SELECT quantile_cont(sales, 0.75) AS p75_sales,
           quantile_cont(profit_margin, 0.25) AS p25_margin
    FROM analytics.vw_product_performance
)
SELECT p.*
FROM analytics.vw_product_performance p, thresholds t
WHERE p.sales >= t.p75_sales
  AND p.profit_margin <= t.p25_margin
ORDER BY p.sales DESC;

-- ---------------------------------------------------------------------------
-- Discount analysis
-- ---------------------------------------------------------------------------
CREATE OR REPLACE VIEW analytics.vw_discount_distribution AS
SELECT
    discount,
    COUNT(*)                                        AS order_lines,
    COUNT(*) * 1.0 / SUM(COUNT(*)) OVER ()          AS share_of_lines,
    SUM(sales)                                      AS sales,
    SUM(profit)                                     AS profit,
    SUM(profit) / NULLIF(SUM(sales), 0)             AS profit_margin,
    COUNT(*) FILTER (WHERE is_loss_line)            AS loss_lines,
    COUNT(*) FILTER (WHERE is_loss_line) * 1.0 / COUNT(*) AS share_loss_lines
FROM analytics.fact_sales
GROUP BY discount
ORDER BY discount;

CREATE OR REPLACE VIEW analytics.vw_profit_by_discount_level AS
SELECT
    f.discount,
    SUM(f.sales)                                     AS sales,
    SUM(f.profit)                                    AS profit,
    SUM(f.profit) / NULLIF(SUM(f.sales), 0)          AS profit_margin,
    COUNT(*)                                         AS order_lines,
    AVG(f.line_profit_margin)                        AS avg_line_margin,
    COUNT(*) FILTER (WHERE f.is_loss_line) * 1.0 / COUNT(*) AS share_loss_lines
FROM analytics.fact_sales f
GROUP BY f.discount
ORDER BY f.discount;

CREATE OR REPLACE VIEW analytics.vw_discount_band_summary AS
SELECT
    b.band_key, b.band_label, b.lower_bound, b.upper_bound,
    COUNT(f.order_line_id)                                AS order_lines,
    COUNT(DISTINCT f.order_id)                            AS orders,
    SUM(f.sales)                                          AS sales,
    SUM(f.profit)                                         AS profit,
    SUM(f.profit) / NULLIF(SUM(f.sales), 0)               AS profit_margin,
    COUNT(*) FILTER (WHERE f.is_loss_line)                AS loss_lines,
    COUNT(*) FILTER (WHERE f.is_loss_line) * 1.0 / NULLIF(COUNT(*), 0) AS share_loss_lines,
    SUM(f.sales) * 1.0 / SUM(SUM(f.sales)) OVER ()        AS sales_share,
    AVG(f.sales)                                          AS avg_line_sales
FROM analytics.discount_bands b
LEFT JOIN analytics.fact_sales f ON f.discount_band = b.band_key
GROUP BY b.band_key, b.band_label, b.lower_bound, b.upper_bound
ORDER BY b.lower_bound;

CREATE OR REPLACE VIEW analytics.vw_discount_by_category AS
SELECT
    p.category, f.discount_band,
    COUNT(*)                                AS order_lines,
    SUM(f.sales)                            AS sales,
    SUM(f.profit)                           AS profit,
    SUM(f.profit) / NULLIF(SUM(f.sales), 0) AS profit_margin,
    COUNT(*) FILTER (WHERE f.is_loss_line) * 1.0 / COUNT(*) AS share_loss_lines
FROM analytics.fact_sales f
JOIN analytics.dim_product p USING (product_id)
GROUP BY p.category, f.discount_band
ORDER BY p.category, f.discount_band;

CREATE OR REPLACE VIEW analytics.vw_discount_by_region AS
SELECT
    g.region, f.discount_band,
    COUNT(*)                                AS order_lines,
    SUM(f.sales)                            AS sales,
    SUM(f.profit)                           AS profit,
    SUM(f.profit) / NULLIF(SUM(f.sales), 0) AS profit_margin,
    COUNT(*) FILTER (WHERE f.is_loss_line) * 1.0 / COUNT(*) AS share_loss_lines
FROM analytics.fact_sales f
JOIN analytics.dim_geography g USING (geo_key)
GROUP BY g.region, f.discount_band
ORDER BY g.region, f.discount_band;

-- ---------------------------------------------------------------------------
-- Customer analysis (customer grain) and order grain
-- ---------------------------------------------------------------------------
CREATE OR REPLACE VIEW analytics.vw_customer_profitability AS
WITH cust AS (
    SELECT
        f.customer_id,
        ANY_VALUE(c.customer_name) AS customer_name,
        ANY_VALUE(c.segment)       AS segment,
        SUM(f.sales)               AS sales,
        SUM(f.profit)              AS profit,
        COUNT(DISTINCT f.order_id) AS orders,
        MIN(f.order_date_key)      AS first_order_date,
        MAX(f.order_date_key)      AS last_order_date,
        SUM(f.sales * f.discount) / SUM(f.sales) AS avg_discount_weighted
    FROM analytics.fact_sales f
    JOIN analytics.dim_customer c USING (customer_id)
    GROUP BY f.customer_id
)
SELECT
    *,
    profit / NULLIF(sales, 0)                        AS profit_margin,
    sales  / NULLIF(orders, 0)                       AS avg_order_value,
    (profit < 0)                                     AS is_loss_customer,
    profit / NULLIF(SUM(profit) OVER (), 0)          AS profit_contribution,
    SUM(profit) OVER (ORDER BY profit DESC ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW)
        / NULLIF(SUM(profit) OVER (), 0)             AS cumulative_profit_share,
    rank() OVER (ORDER BY profit DESC)               AS profit_rank,
    rank() OVER (ORDER BY sales DESC)                AS sales_rank
FROM cust;

CREATE OR REPLACE VIEW analytics.vw_segment_performance AS
SELECT
    c.segment,
    COUNT(DISTINCT f.customer_id)            AS customers,
    COUNT(DISTINCT f.order_id)               AS orders,
    SUM(f.sales)                             AS sales,
    SUM(f.profit)                            AS profit,
    SUM(f.profit) / NULLIF(SUM(f.sales), 0)  AS profit_margin,
    SUM(f.sales)  / COUNT(DISTINCT f.customer_id)  AS sales_per_customer,
    SUM(f.profit) / COUNT(DISTINCT f.customer_id)  AS profit_per_customer,
    SUM(f.sales * f.discount) / SUM(f.sales) AS avg_discount_weighted,
    COUNT(*) FILTER (WHERE f.is_loss_line) * 1.0 / COUNT(*) AS share_loss_lines
FROM analytics.fact_sales f
JOIN analytics.dim_customer c USING (customer_id)
GROUP BY c.segment
ORDER BY profit DESC;

-- Order grain. Deliberately separate from fact_sales: mixing grains is the most common
-- way order-level questions get wrong answers.
CREATE OR REPLACE VIEW analytics.vw_order_summary AS
SELECT
    f.order_id,
    MIN(f.order_date_key)                     AS order_date,
    ANY_VALUE(c.customer_id)                  AS customer_id,
    ANY_VALUE(c.customer_name)                AS customer_name,
    ANY_VALUE(c.segment)                      AS segment,
    ANY_VALUE(g.region)                       AS region,
    ANY_VALUE(g.state)                        AS state,
    ANY_VALUE(f.ship_mode)                    AS ship_mode,
    ANY_VALUE(f.ship_days)                    AS ship_days,
    COUNT(*)                                  AS order_lines,
    SUM(f.quantity)                           AS quantity,
    SUM(f.sales)                              AS sales,
    SUM(f.profit)                             AS profit,
    SUM(f.profit) / NULLIF(SUM(f.sales), 0)   AS profit_margin,
    SUM(f.sales * f.discount) / SUM(f.sales)  AS avg_discount_weighted,
    MAX(f.discount)                           AS max_discount,
    (SUM(f.profit) < 0)                       AS is_loss_order
FROM analytics.fact_sales f
JOIN analytics.dim_customer  c USING (customer_id)
JOIN analytics.dim_geography g USING (geo_key)
GROUP BY f.order_id;

CREATE OR REPLACE VIEW analytics.vw_loss_making_orders AS
SELECT * FROM analytics.vw_order_summary
WHERE is_loss_order
ORDER BY profit ASC;

-- ---------------------------------------------------------------------------
-- Shipping analysis. NOTE: the dataset has no shipping cost, only ship mode and the
-- order-to-ship lag. Nothing here claims to measure shipping cost or profit net of it.
-- ---------------------------------------------------------------------------
CREATE OR REPLACE VIEW analytics.vw_shipping_performance AS
SELECT
    f.ship_mode,
    s.service_rank,
    COUNT(DISTINCT f.order_id)                AS orders,
    COUNT(*)                                  AS order_lines,
    SUM(f.sales)                              AS sales,
    SUM(f.profit)                             AS profit,
    SUM(f.profit) / NULLIF(SUM(f.sales), 0)   AS profit_margin,
    AVG(f.ship_days)                          AS avg_ship_days,
    median(f.ship_days)                       AS median_ship_days,
    quantile_cont(f.ship_days, 0.9)           AS p90_ship_days,
    SUM(f.sales) / COUNT(DISTINCT f.order_id) AS avg_order_value,
    COUNT(*) FILTER (WHERE f.is_loss_line) * 1.0 / COUNT(*) AS share_loss_lines
FROM analytics.fact_sales f
JOIN analytics.dim_shipping s USING (ship_mode)
GROUP BY f.ship_mode, s.service_rank
ORDER BY s.service_rank;

CREATE OR REPLACE VIEW analytics.vw_shipping_lag_distribution AS
SELECT
    ship_days,
    COUNT(*)                                  AS order_lines,
    COUNT(DISTINCT order_id)                  AS orders,
    SUM(sales)                                AS sales,
    SUM(profit)                               AS profit,
    SUM(profit) / NULLIF(SUM(sales), 0)       AS profit_margin,
    COUNT(*) FILTER (WHERE is_loss_line) * 1.0 / COUNT(*) AS share_loss_lines
FROM analytics.fact_sales
GROUP BY ship_days
ORDER BY ship_days;

CREATE OR REPLACE VIEW analytics.vw_shipping_by_region AS
SELECT
    g.region, f.ship_mode,
    COUNT(DISTINCT f.order_id)                AS orders,
    SUM(f.sales)                              AS sales,
    SUM(f.profit)                             AS profit,
    SUM(f.profit) / NULLIF(SUM(f.sales), 0)   AS profit_margin,
    AVG(f.ship_days)                          AS avg_ship_days
FROM analytics.fact_sales f
JOIN analytics.dim_geography g USING (geo_key)
GROUP BY g.region, f.ship_mode
ORDER BY g.region, f.ship_mode;
