"""Export the validated analytical layer for downstream tools.

Outputs
-------
data/processed/*.parquet        fast local copies of the clean tables (DuckDB reads them too)
data/exports/powerbi/*.csv      star-schema CSV files for Power BI Desktop
data/exports/powerbi/kpi_reference.csv
                                KPI values computed in SQL, for checking the DAX measures
                                against the same numbers the web dashboard shows

Also performs an independent pandas cross-check of the headline totals against SQL and
fails loudly if they disagree. That check is what lets the project claim the SQL and
Python layers agree instead of assuming it.

Usage:
    python scripts/export_data.py
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

import duckdb
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from config import (  # noqa: E402
    DATA_PROCESSED, EXPECTED_PROFIT, EXPECTED_SALES, POWERBI_EXPORTS, PROJECT_ROOT, db_path, ensure_dirs,
)

PARQUET_TABLES = {
    "clean_sales": "staging.clean_sales",
    "fact_sales": "analytics.fact_sales",
    "dim_customer": "analytics.dim_customer",
    "dim_product": "analytics.dim_product",
    "dim_geography": "analytics.dim_geography",
    "dim_date": "analytics.dim_date",
    "dim_shipping": "analytics.dim_shipping",
    "order_summary": "analytics.vw_order_summary",
}

POWERBI_EXPORTS_MAP = {
    "fact_sales": "analytics.fact_sales",
    "dim_customer": "analytics.dim_customer",
    "dim_product": "analytics.dim_product",
    "dim_geography": "analytics.dim_geography",
    "dim_date": "analytics.dim_date",
    "dim_shipping": "analytics.dim_shipping",
    "dim_discount_band": "analytics.discount_bands",
    "kpi_reference": "analytics.vw_kpi_overview",
}


def main() -> int:
    ensure_dirs()
    os.chdir(PROJECT_ROOT)
    con = duckdb.connect(str(db_path()), read_only=True)

    print("Parquet ->", DATA_PROCESSED)
    for name, source in PARQUET_TABLES.items():
        target = DATA_PROCESSED / f"{name}.parquet"
        con.execute(f"COPY (SELECT * FROM {source}) TO '{target.as_posix()}' (FORMAT PARQUET, COMPRESSION ZSTD)")
        rows = con.execute(f"SELECT COUNT(*) FROM {source}").fetchone()[0]
        print(f"  {name:<16} {rows:>7,} rows  {target.stat().st_size/1024:>8.1f} KB")

    print("Power BI CSV ->", POWERBI_EXPORTS)
    for name, source in POWERBI_EXPORTS_MAP.items():
        target = POWERBI_EXPORTS / f"{name}.csv"
        df = con.execute(f"SELECT * FROM {source}").df()
        df.to_csv(target, index=False, encoding="utf-8-sig")
        print(f"  {name:<20} {len(df):>7,} rows  {target.stat().st_size/1024:>8.1f} KB")

    # ---- independent cross-check: SQL vs pandas on the exported CSV -----------------
    fact = pd.read_csv(POWERBI_EXPORTS / "fact_sales.csv")
    sql_sales = float(con.execute("SELECT SUM(sales) FROM analytics.fact_sales").fetchone()[0])
    sql_profit = float(con.execute("SELECT SUM(profit) FROM analytics.fact_sales").fetchone()[0])
    py_sales = float(fact["sales"].sum())
    py_profit = float(fact["profit"].sum())
    con.close()

    print("\nCross-check (SQL vs pandas on the exported CSV)")
    print(f"  sales  SQL={sql_sales:,.4f}  pandas={py_sales:,.4f}  diff={abs(sql_sales-py_sales):.6f}")
    print(f"  profit SQL={sql_profit:,.4f}  pandas={py_profit:,.4f}  diff={abs(sql_profit-py_profit):.6f}")

    ok = True
    for label, got, expected in (
        ("total sales", round(py_sales, 2), EXPECTED_SALES),
        ("total profit", round(py_profit, 2), EXPECTED_PROFIT),
    ):
        if abs(got - expected) > 0.01:
            print(f"  MISMATCH {label}: {got} != {expected}", file=sys.stderr)
            ok = False
    if abs(py_sales - sql_sales) > 0.01 or abs(py_profit - sql_profit) > 0.01:
        print("  MISMATCH between SQL and pandas aggregates", file=sys.stderr)
        ok = False
    print("  RESULT:", "all totals agree" if ok else "DISCREPANCY FOUND")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
