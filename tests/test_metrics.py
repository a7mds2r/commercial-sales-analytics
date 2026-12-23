"""KPI definitions: SQL against pandas, and every ratio re-derived independently."""
from __future__ import annotations

import pandas as pd


def test_totals_match_published_superstore_totals(con, expected):
    sales, profit = con.execute("SELECT SUM(sales), SUM(profit) FROM analytics.fact_sales").fetchone()
    assert round(float(sales), 2) == expected["sales"]
    assert round(float(profit), 2) == expected["profit"]


def test_sql_and_pandas_agree_on_totals(con):
    df = con.execute("SELECT sales, profit FROM analytics.fact_sales").df()
    sales, profit = con.execute("SELECT SUM(sales), SUM(profit) FROM analytics.fact_sales").fetchone()
    assert abs(float(df["sales"].sum()) - float(sales)) < 0.01
    assert abs(float(df["profit"].sum()) - float(profit)) < 0.01


def test_profit_margin_is_an_aggregate_ratio(con):
    margin = con.execute("SELECT profit_margin FROM analytics.vw_kpi_overview").fetchone()[0]
    sales, profit = con.execute("SELECT SUM(sales), SUM(profit) FROM analytics.fact_sales").fetchone()
    assert abs(float(margin) - float(profit) / float(sales)) < 1e-9


def test_average_order_value_uses_distinct_orders(con):
    aov = con.execute("SELECT avg_order_value FROM analytics.vw_kpi_overview").fetchone()[0]
    sales, orders = con.execute(
        "SELECT SUM(sales), COUNT(DISTINCT order_id) FROM analytics.fact_sales"
    ).fetchone()
    assert abs(float(aov) - float(sales) / int(orders)) < 0.01


def test_category_and_region_sums_reconcile(con):
    total = float(con.execute("SELECT SUM(sales) FROM analytics.fact_sales").fetchone()[0])
    for view in ("analytics.vw_profit_by_category", "analytics.vw_profit_by_region",
                 "analytics.vw_sales_by_month", "analytics.vw_order_summary"):
        part = float(con.execute(f"SELECT SUM(sales) FROM {view}").fetchone()[0])
        assert abs(part - total) < 0.01, view


def test_order_grain_and_line_grain_profit_reconcile(con):
    line = float(con.execute("SELECT SUM(profit) FROM analytics.fact_sales").fetchone()[0])
    order = float(con.execute("SELECT SUM(profit) FROM analytics.vw_order_summary").fetchone()[0])
    assert abs(line - order) < 0.01


def test_distinct_counts_match_source(con, expected):
    orders, customers, products = con.execute(
        "SELECT COUNT(DISTINCT order_id), COUNT(DISTINCT customer_id), COUNT(DISTINCT product_id) "
        "FROM analytics.fact_sales"
    ).fetchone()
    assert (orders, customers, products) == (expected["orders"], expected["customers"], expected["products"])


def test_discount_bands_cover_every_line_exactly_once(con):
    uncovered = con.execute(
        "SELECT COUNT(*) FROM analytics.fact_sales WHERE discount_band IS NULL"
    ).fetchone()[0]
    assert uncovered == 0
    total_banded = con.execute(
        "SELECT SUM(order_lines) FROM analytics.vw_discount_band_summary"
    ).fetchone()[0]
    total_lines = con.execute("SELECT COUNT(*) FROM analytics.fact_sales").fetchone()[0]
    assert int(total_banded) == int(total_lines)


def test_dashboard_page_aggregation_matches_kpi_view(con):
    """The dashboard's own SQL shape, run here, must reproduce the KPI view."""
    kpi = con.execute(
        "SELECT SUM(sales), SUM(profit), COUNT(DISTINCT order_id) FROM analytics.vw_dashboard_fact"
    ).fetchone()
    ref = con.execute(
        "SELECT total_sales, total_profit, total_orders FROM analytics.vw_kpi_overview"
    ).fetchone()
    assert abs(float(kpi[0]) - float(ref[0])) < 0.01
    assert abs(float(kpi[1]) - float(ref[1])) < 0.01
    assert int(kpi[2]) == int(ref[2])
