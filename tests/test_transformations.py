"""Transformation rules and referential integrity."""
from __future__ import annotations


def test_postal_code_left_padding_rule(con):
    padded = con.execute(
        "SELECT COUNT(*) FROM staging.clean_sales WHERE postal_code <> postal_code_source"
    ).fetchone()[0]
    assert padded == 449
    too_short = con.execute(
        "SELECT COUNT(*) FROM staging.clean_sales WHERE length(postal_code) <> 5"
    ).fetchone()[0]
    assert too_short == 0


def test_ship_days_matches_date_difference(con):
    mismatched = con.execute(
        "SELECT COUNT(*) FROM analytics.fact_sales WHERE ship_days <> date_diff('day', order_date_key, ship_date_key)"
    ).fetchone()[0]
    assert mismatched == 0


def test_discount_band_boundaries(con):
    rows = con.execute(
        """
        SELECT discount_band AS band_key, MIN(discount) AS lo, MAX(discount) AS hi
        FROM analytics.fact_sales GROUP BY band_key ORDER BY lo
        """
    ).fetchall()
    bounds = {key: (float(lo), float(hi)) for key, lo, hi in rows}
    assert bounds["none"] == (0.0, 0.0)
    assert bounds["low"][1] == 0.10
    assert bounds["medium"][1] == 0.20
    assert bounds["high"][1] == 0.30
    assert bounds["very_high"][1] == 0.50
    assert bounds["extreme"][0] > 0.50


def test_referential_integrity(con):
    checks = {
        "customer": "SELECT COUNT(*) FROM analytics.fact_sales f LEFT JOIN analytics.dim_customer d USING (customer_id) WHERE d.customer_id IS NULL",
        "product": "SELECT COUNT(*) FROM analytics.fact_sales f LEFT JOIN analytics.dim_product d USING (product_id) WHERE d.product_id IS NULL",
        "geography": "SELECT COUNT(*) FROM analytics.fact_sales f LEFT JOIN analytics.dim_geography d USING (geo_key) WHERE d.geo_key IS NULL",
        "date": "SELECT COUNT(*) FROM analytics.fact_sales f LEFT JOIN analytics.dim_date d ON d.date_key = f.order_date_key WHERE d.date_key IS NULL",
        "shipping": "SELECT COUNT(*) FROM analytics.fact_sales f LEFT JOIN analytics.dim_shipping d USING (ship_mode) WHERE d.ship_mode IS NULL",
    }
    for name, sql in checks.items():
        assert con.execute(sql).fetchone()[0] == 0, f"{name} dimension has orphan rows"


def test_dim_date_has_no_gaps(con):
    total, span = con.execute(
        "SELECT COUNT(*), date_diff('day', MIN(date_key), MAX(date_key)) + 1 FROM analytics.dim_date"
    ).fetchone()
    assert int(total) == int(span)


def test_dimension_grain_is_unique(con):
    assert con.execute("SELECT COUNT(*) - COUNT(DISTINCT customer_id) FROM analytics.dim_customer").fetchone()[0] == 0
    assert con.execute("SELECT COUNT(*) - COUNT(DISTINCT product_id) FROM analytics.dim_product").fetchone()[0] == 0
    assert con.execute("SELECT COUNT(*) - COUNT(DISTINCT geo_key) FROM analytics.dim_geography").fetchone()[0] == 0
    assert con.execute("SELECT COUNT(*) - COUNT(DISTINCT ship_mode) FROM analytics.dim_shipping").fetchone()[0] == 0


def test_growth_is_null_instead_of_infinite(con):
    """A zero or missing baseline must produce NULL, not a fake percentage."""
    bad = con.execute(
        "SELECT COUNT(*) FROM analytics.vw_sales_by_month WHERE isfinite(sales_growth_mom) = false"
    ).fetchone()[0]
    assert bad == 0
    first_year_growth = con.execute(
        "SELECT sales_growth_yoy FROM analytics.vw_sales_by_year ORDER BY year LIMIT 1"
    ).fetchone()[0]
    assert first_year_growth is None


def test_incomplete_month_is_flagged(con):
    flagged = con.execute(
        "SELECT year_month FROM analytics.vw_sales_by_month WHERE is_incomplete_month"
    ).fetchall()
    assert len(flagged) == 1
    assert flagged[0][0] == "2017-12"
