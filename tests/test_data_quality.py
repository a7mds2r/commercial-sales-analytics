"""Data-quality assertions on the raw and cleaned layers."""
from __future__ import annotations


def test_raw_row_count_matches_documented_dataset(con, expected):
    assert con.execute("SELECT COUNT(*) FROM raw.raw_superstore").fetchone()[0] == expected["rows"]


def test_no_rows_lost_between_raw_and_fact(con, expected):
    raw = con.execute("SELECT COUNT(*) FROM raw.raw_superstore").fetchone()[0]
    clean = con.execute("SELECT COUNT(*) FROM staging.clean_sales").fetchone()[0]
    fact = con.execute("SELECT COUNT(*) FROM analytics.fact_sales").fetchone()[0]
    assert raw == clean == fact == expected["rows"]


def test_order_line_id_is_unique(con):
    total, distinct = con.execute(
        "SELECT COUNT(*), COUNT(DISTINCT order_line_id) FROM analytics.fact_sales"
    ).fetchone()
    assert total == distinct


def test_no_missing_critical_values(con):
    missing = con.execute(
        """
        SELECT COUNT(*) FROM analytics.fact_sales
        WHERE sales IS NULL OR profit IS NULL OR quantity IS NULL OR discount IS NULL
           OR order_date_key IS NULL OR customer_id IS NULL OR product_id IS NULL
        """
    ).fetchone()[0]
    assert missing == 0


def test_dates_inside_documented_window(con):
    out_of_range = con.execute(
        "SELECT COUNT(*) FROM analytics.fact_sales "
        "WHERE order_date_key < DATE '2014-01-01' OR order_date_key > DATE '2017-12-31'"
    ).fetchone()[0]
    assert out_of_range == 0


def test_ship_date_never_before_order_date(con):
    assert con.execute(
        "SELECT COUNT(*) FROM analytics.fact_sales WHERE ship_date_key < order_date_key"
    ).fetchone()[0] == 0


def test_quantity_positive_and_discount_in_range(con):
    bad = con.execute(
        "SELECT COUNT(*) FROM analytics.fact_sales WHERE quantity <= 0 OR discount < 0 OR discount > 1"
    ).fetchone()[0]
    assert bad == 0


def test_negative_profit_lines_are_kept_not_deleted(con):
    """Negative profit is a business case in this dataset, not an error to clean away."""
    loss_lines = con.execute("SELECT COUNT(*) FROM analytics.fact_sales WHERE profit < 0").fetchone()[0]
    assert loss_lines == 1871


def test_validation_results_have_no_failures(con):
    failed = con.execute(
        "SELECT check_id, check_name FROM analytics.validation_results WHERE status = 'failed'"
    ).fetchall()
    assert failed == [], f"failed checks: {failed}"


def test_expected_warning_checks_are_documented(con):
    """Warnings are intentional and must exist: hiding a known limitation is the failure."""
    warnings = con.execute(
        "SELECT COUNT(*) FROM analytics.validation_results WHERE status = 'warning'"
    ).fetchone()[0]
    assert warnings >= 4
