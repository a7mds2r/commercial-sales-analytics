-- =============================================================================
-- 06_create_fact_tables.sql
-- Purpose : build analytics.fact_sales, the single fact table of the model.
-- Grain   : one row per order line (one product inside one order) = one source Row ID.
--           9,994 lines / 5,009 orders. Order-level figures are NEVER stored here; they
--           are derived in vw_order_summary so the two grains can never be confused.
-- Measures: sales, quantity, discount, profit, ship_days (a degenerate additive measure).
-- =============================================================================

DROP TABLE IF EXISTS analytics.fact_sales;

CREATE TABLE analytics.fact_sales AS
SELECT
    s.row_id                    AS order_line_id,
    s.order_id                  AS order_id,
    s.order_date                AS order_date_key,
    s.ship_date                 AS ship_date_key,
    s.customer_id               AS customer_id,
    s.product_id                AS product_id,
    s.city || '|' || s.state || '|' || s.postal_code AS geo_key,
    s.ship_mode                 AS ship_mode,
    s.quantity                  AS quantity,
    s.sales                     AS sales,
    s.discount                  AS discount,
    s.profit                    AS profit,
    s.ship_days                 AS ship_days,
    s.is_discounted             AS is_discounted,
    s.band_key                  AS discount_band,
    s.profit_margin             AS line_profit_margin,
    s.is_loss_line              AS is_loss_line
FROM staging.enriched_sales s;

-- Referential integrity is asserted in 08_validation_queries.sql, not assumed.
