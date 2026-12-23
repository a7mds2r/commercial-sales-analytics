-- =============================================================================
-- 04_transform_data.sql
-- Purpose : derive the analytical attributes used everywhere downstream.
-- Output  : analytics.discount_bands   (documented band definitions)
--           staging.enriched_sales     (view: order-line grain + derived columns)
--
-- DISCOUNT BANDS — why these boundaries
-- The dataset does not contain a continuous discount distribution: it contains 12
-- discrete levels (0, 0.10, 0.15, 0.20, 0.30, 0.32, 0.40, 0.45, 0.50, 0.60, 0.70, 0.80).
-- The bands below are cut on those observed values so that no boundary falls inside a
-- level that actually exists, and so that every band keeps a workable sample size.
-- They are descriptive groupings, not a proven business rule: 09_business_analysis.sql
-- also tests the exact levels, and the findings report says so.
-- =============================================================================

DROP TABLE IF EXISTS analytics.discount_bands;
CREATE TABLE analytics.discount_bands (
    band_key    VARCHAR,
    band_label  VARCHAR,
    lower_bound DECIMAL(6,4),
    upper_bound DECIMAL(6,4),
    is_lower_inclusive BOOLEAN,
    is_upper_inclusive BOOLEAN,
    rationale   VARCHAR
);

INSERT INTO analytics.discount_bands VALUES
 ('none',     'No discount (0%)',      0.00, 0.00, true,  true,  'Undiscounted lines: the reference group'),
 ('low',      'Low (0-10%)',           0.00, 0.10, false, true,  'Contains the 10% level only'),
 ('medium',   'Medium (11-20%)',       0.10, 0.20, false, true,  'Contains the 15% and 20% levels'),
 ('high',     'High (21-30%)',         0.20, 0.30, false, true,  'Contains the 30% level'),
 ('very_high','Very high (31-50%)',    0.30, 0.50, false, true,  'Contains the 32%, 40% and 45% levels'),
 ('extreme',  'Extreme (>50%)',        0.50, 1.00, false, true,  'Contains the 50%, 60%, 70% and 80% levels');

CREATE OR REPLACE VIEW staging.enriched_sales AS
SELECT
    s.*,
    -- derived profitability attributes (line grain)
    (s.discount > 0)                                         AS is_discounted,
    CASE WHEN s.sales <> 0 THEN s.profit / s.sales END        AS profit_margin,
    (s.profit < 0)                                           AS is_loss_line,
    (s.profit = 0)                                           AS is_zero_profit_line,
    CASE WHEN s.quantity <> 0 THEN s.sales / s.quantity END   AS avg_unit_price,
    -- discount band, aligned with analytics.discount_bands
    CASE
        WHEN s.discount = 0                 THEN 'none'
        WHEN s.discount <= 0.10             THEN 'low'
        WHEN s.discount <= 0.20             THEN 'medium'
        WHEN s.discount <= 0.30             THEN 'high'
        WHEN s.discount <= 0.50             THEN 'very_high'
        ELSE                                     'extreme'
    END                                                      AS band_key,
    -- shipping duration band (calendar days from order to ship)
    CASE
        WHEN s.ship_days <= 1 THEN '0-1 day'
        WHEN s.ship_days <= 3 THEN '2-3 days'
        WHEN s.ship_days <= 5 THEN '4-5 days'
        WHEN s.ship_days <= 7 THEN '6-7 days'
        ELSE                       '8+ days'
    END                                                      AS ship_days_band,
    -- calendar attributes (also available through dim_date; kept for convenience)
    EXTRACT(YEAR    FROM s.order_date)::INTEGER              AS order_year,
    EXTRACT(QUARTER FROM s.order_date)::INTEGER              AS order_quarter,
    EXTRACT(MONTH   FROM s.order_date)::INTEGER              AS order_month,
    strftime(s.order_date, '%Y-%m')                          AS year_month
FROM staging.clean_sales s
WHERE s.is_valid_row;   -- 0 rows excluded today; the filter makes the rule explicit
