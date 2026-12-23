-- =============================================================================
-- 09_business_analysis.sql
-- Purpose : answer the five business question groups with named, citable result sets.
--           Each view is prefixed ans_q<n>_ so the findings report can point at the exact
--           object that produced a number. Nothing here is a chart; these are the
--           validated answers that charts and reports are allowed to use.
-- Grain   : stated per view.
-- =============================================================================

-- ============================ Q1 — TRUE PROFITABILITY ========================

-- Category x region. Line grain.
CREATE OR REPLACE VIEW analytics.ans_q1_category_region AS
SELECT
    p.category, g.region,
    SUM(f.sales)                            AS sales,
    SUM(f.profit)                           AS profit,
    SUM(f.profit) / NULLIF(SUM(f.sales), 0) AS profit_margin,
    COUNT(DISTINCT f.order_id)              AS orders
FROM analytics.fact_sales f
JOIN analytics.dim_product   p USING (product_id)
JOIN analytics.dim_geography g USING (geo_key)
GROUP BY p.category, g.region
ORDER BY p.category, profit DESC;

-- Revenue/profit quadrants at product level: are high-revenue products also high-profit?
CREATE OR REPLACE VIEW analytics.ans_q1_revenue_profit_quadrants AS
WITH bounds AS (
    SELECT median(sales) AS med_sales, median(profit_margin) AS med_margin
    FROM analytics.vw_product_performance
)
SELECT
    CASE WHEN p.sales >= b.med_sales AND p.profit_margin >= b.med_margin THEN 'high revenue / high margin'
         WHEN p.sales >= b.med_sales AND p.profit_margin <  b.med_margin THEN 'high revenue / low margin'
         WHEN p.sales <  b.med_sales AND p.profit_margin >= b.med_margin THEN 'low revenue / high margin'
         ELSE 'low revenue / low margin' END AS quadrant,
    COUNT(*)          AS products,
    SUM(p.sales)      AS sales,
    SUM(p.profit)     AS profit,
    SUM(p.profit) / NULLIF(SUM(p.sales), 0) AS profit_margin
FROM analytics.vw_product_performance p, bounds b
GROUP BY quadrant
ORDER BY sales DESC;

-- Products with the largest revenue whose margin sits in the bottom quarter.
CREATE OR REPLACE VIEW analytics.ans_q1_high_revenue_weak_margin AS
SELECT
    product_name, category, sub_category, sales, profit, profit_margin,
    sales_rank, profit_rank, rank_gap
FROM analytics.vw_high_sales_low_margin_products
ORDER BY sales DESC
LIMIT 20;

-- The 15 products that destroy the most profit.
CREATE OR REPLACE VIEW analytics.ans_q1_worst_products AS
SELECT product_name, category, sub_category, sales, profit, profit_margin, avg_discount_weighted
FROM analytics.vw_product_performance
ORDER BY profit ASC
LIMIT 15;

-- ============================ Q2 — DISCOUNT EFFECTIVENESS ===================

-- The full discount curve at the exact levels that exist in the data.
CREATE OR REPLACE VIEW analytics.ans_q2_discount_curve AS
SELECT
    discount,
    order_lines,
    order_lines * 1.0 / SUM(order_lines) OVER ()            AS share_of_lines,
    sales,
    sales / SUM(sales) OVER ()                              AS share_of_sales,
    profit,
    profit_margin,
    share_loss_lines,
    SUM(profit) OVER (ORDER BY discount)                    AS cumulative_profit,
    SUM(sales)  OVER (ORDER BY discount)                    AS cumulative_sales
FROM analytics.vw_profit_by_discount_level
ORDER BY discount;

-- First discount level, per category, where the aggregate margin turns negative.
-- "First" is descriptive: it is the lowest level whose aggregate profit is < 0.
CREATE OR REPLACE VIEW analytics.ans_q2_breakeven_by_category AS
WITH lvl AS (
    SELECT p.category, f.discount,
           COUNT(*)                                AS order_lines,
           SUM(f.sales)                            AS sales,
           SUM(f.profit)                           AS profit,
           SUM(f.profit) / NULLIF(SUM(f.sales), 0) AS profit_margin
    FROM analytics.fact_sales f
    JOIN analytics.dim_product p USING (product_id)
    GROUP BY p.category, f.discount
)
SELECT
    category,
    MIN(CASE WHEN profit < 0 THEN discount END)              AS first_negative_level,
    MIN(CASE WHEN profit < 0 AND order_lines >= 30 THEN discount END) AS first_negative_level_n30,
    SUM(order_lines) FILTER (WHERE profit < 0)               AS lines_at_negative_levels,
    SUM(order_lines)                                         AS lines_total
FROM lvl
GROUP BY category
ORDER BY category;

-- Discounted vs undiscounted, at line grain and at order grain (both grains reported
-- explicitly so the two are never conflated).
CREATE OR REPLACE VIEW analytics.ans_q2_discounted_vs_undiscounted AS
SELECT 'order line' AS grain,
       is_discounted,
       COUNT(*)                                AS units,
       SUM(sales)                              AS sales,
       SUM(profit)                             AS profit,
       SUM(profit) / NULLIF(SUM(sales), 0)     AS profit_margin,
       AVG(sales)                              AS avg_line_sales
FROM analytics.fact_sales
GROUP BY is_discounted
UNION ALL
SELECT 'order' AS grain,
       (avg_discount_weighted > 0) AS is_discounted,
       COUNT(*)                                AS units,
       SUM(sales)                              AS sales,
       SUM(profit)                             AS profit,
       SUM(profit) / NULLIF(SUM(sales), 0)     AS profit_margin,
       AVG(sales)                              AS avg_line_sales
FROM analytics.vw_order_summary
GROUP BY (avg_discount_weighted > 0)
ORDER BY grain, is_discounted;

-- Discount sensitivity per category: margin at each band, plus the drop from the
-- undiscounted reference group (percentage points).
CREATE OR REPLACE VIEW analytics.ans_q2_band_by_category AS
WITH base AS (
    SELECT category,
           discount_band,
           order_lines,
           sales,
           profit,
           profit_margin
    FROM analytics.vw_discount_by_category
),
ref AS (
    SELECT category, profit_margin AS margin_no_discount
    FROM base WHERE discount_band = 'none'
)
SELECT
    b.category, b.discount_band, b.order_lines, b.sales, b.profit, b.profit_margin,
    r.margin_no_discount,
    (b.profit_margin - r.margin_no_discount) * 100 AS margin_change_pp
FROM base b
LEFT JOIN ref r USING (category)
ORDER BY b.category, b.discount_band;

-- ============================ Q3 — SEASONALITY ==============================

-- Calendar month profile with ranks, to see whether sales and profit peak together.
CREATE OR REPLACE VIEW analytics.ans_q3_calendar_month AS
SELECT
    month, month_name, years_covered,
    sales_all_years, profit_all_years, profit_margin_all_years,
    avg_monthly_sales, sd_monthly_sales, min_monthly_sales, max_monthly_sales,
    rank() OVER (ORDER BY sales_all_years  DESC) AS sales_rank,
    rank() OVER (ORDER BY profit_all_years DESC) AS profit_rank,
    rank() OVER (ORDER BY profit_margin_all_years DESC) AS margin_rank,
    sd_monthly_sales / NULLIF(avg_monthly_sales, 0) AS coefficient_of_variation
FROM analytics.vw_seasonality_month
ORDER BY month;

-- Quarter pattern across years.
CREATE OR REPLACE VIEW analytics.ans_q3_quarter_pattern AS
SELECT
    quarter,
    COUNT(DISTINCT year)                    AS years,
    SUM(sales)                              AS sales,
    SUM(profit)                             AS profit,
    SUM(profit) / NULLIF(SUM(sales), 0)     AS profit_margin,
    SUM(sales) / COUNT(DISTINCT year)       AS avg_quarter_sales_per_year
FROM analytics.vw_dashboard_fact
GROUP BY quarter
ORDER BY quarter;

-- Months with strong sales but weak margin: sales rank in the top third while the
-- margin sits in the bottom third of that month's own history.
CREATE OR REPLACE VIEW analytics.ans_q3_high_sales_weak_margin_months AS
WITH m AS (
    SELECT year_month, sales, profit, profit_margin,
           rank() OVER (ORDER BY sales DESC) AS sales_rank,
           rank() OVER (ORDER BY profit_margin ASC) AS margin_rank,
           COUNT(*) OVER () AS n_months
    FROM analytics.vw_sales_by_month
)
SELECT year_month, sales, profit, profit_margin, sales_rank, margin_rank
FROM m
WHERE sales_rank <= n_months / 3.0
  AND margin_rank <= n_months / 3.0
ORDER BY sales DESC;

-- ============================ Q4 — CUSTOMER PROFITABILITY ===================

-- How few customers produce 80% of profit, and what the tail costs.
CREATE OR REPLACE VIEW analytics.ans_q4_pareto AS
WITH c AS (
    SELECT customer_id, customer_name, segment, sales, profit,
           profit_rank,
           row_number() OVER (ORDER BY profit DESC) AS rn,
           COUNT(*) OVER () AS n_customers,
           SUM(profit) OVER () AS total_profit
    FROM analytics.vw_customer_profitability
)
SELECT
    MIN(CASE WHEN cumulative_share >= 0.80 THEN rn END)  AS customers_for_80pct_profit,
    MAX(n_customers)                                     AS total_customers,
    MIN(CASE WHEN cumulative_share >= 0.80 THEN rn END) * 1.0 / MAX(n_customers) AS share_of_customers_for_80pct_profit
FROM (
    SELECT rn, n_customers,
           SUM(profit) OVER (ORDER BY profit DESC ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW)
             / NULLIF(SUM(profit) OVER (), 0) AS cumulative_share
    FROM c
) x;

-- Loss-making customers.
CREATE OR REPLACE VIEW analytics.ans_q4_loss_customers AS
SELECT
    COUNT(*) FILTER (WHERE is_loss_customer)                          AS loss_customers,
    COUNT(*)                                                          AS customers,
    COUNT(*) FILTER (WHERE is_loss_customer) * 1.0 / COUNT(*)          AS share_loss_customers,
    SUM(profit) FILTER (WHERE is_loss_customer)                       AS loss_customers_profit,
    SUM(sales)  FILTER (WHERE is_loss_customer)                       AS loss_customers_sales,
    MIN(profit)                                                       AS worst_customer_profit
FROM analytics.vw_customer_profitability;

-- Customers that lose money, with their size, so a recommendation can be specific.
CREATE OR REPLACE VIEW analytics.ans_q4_worst_customers AS
SELECT customer_id, customer_name, segment, orders, sales, profit, profit_margin,
       avg_discount_weighted
FROM analytics.vw_customer_profitability
WHERE is_loss_customer
ORDER BY profit ASC
LIMIT 20;

-- ============================ Q5 — SHIPPING IMPACT ==========================

-- Ship mode summary (no shipping cost exists in the data; see the view comment in 07).
CREATE OR REPLACE VIEW analytics.ans_q5_ship_mode AS
SELECT * FROM analytics.vw_shipping_performance;

-- Margin by delivery lag band, with the line count so small buckets are visible.
CREATE OR REPLACE VIEW analytics.ans_q5_lag_band AS
SELECT
    ship_days_band,
    COUNT(*)                                 AS order_lines,
    SUM(sales)                               AS sales,
    SUM(profit)                              AS profit,
    SUM(profit) / NULLIF(SUM(sales), 0)      AS profit_margin,
    AVG(ship_days)                           AS avg_ship_days,
    COUNT(*) FILTER (WHERE is_loss_line) * 1.0 / COUNT(*) AS share_loss_lines
FROM staging.enriched_sales
GROUP BY ship_days_band
ORDER BY avg_ship_days;

-- Correlation between delivery lag and line margin (Pearson, line grain).
-- Reported with its sample size; the report states that correlation is not causation.
CREATE OR REPLACE VIEW analytics.ans_q5_lag_margin_correlation AS
SELECT
    COUNT(*)                                     AS order_lines,
    corr(ship_days, line_profit_margin)          AS pearson_r_lag_margin,
    corr(discount,  line_profit_margin)          AS pearson_r_discount_margin,
    corr(discount,  ship_days)                   AS pearson_r_discount_lag
FROM analytics.fact_sales;

-- Where shipping mode and losses overlap most (region x mode).
CREATE OR REPLACE VIEW analytics.ans_q5_region_mode AS
SELECT
    region, ship_mode, orders, sales, profit, profit_margin, avg_ship_days,
    profit_margin - AVG(profit_margin) OVER (PARTITION BY region) AS margin_vs_region_avg
FROM analytics.vw_shipping_by_region
ORDER BY region, profit_margin;
