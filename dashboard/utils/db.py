"""Database access for the dashboard.

Every figure on every page is produced by a SQL query against the validated analytical
layer (`analytics.*`). Nothing is hardcoded in the dashboard, so a number on screen can
always be traced back to a named view.

The dashboard opens the DuckDB file read-only: it can never change the warehouse.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Any

import duckdb
import pandas as pd
import streamlit as st

ROOT = Path(__file__).resolve().parents[2]
DB_PATH = ROOT / "database" / "sales_analytics.duckdb"


@st.cache_resource(show_spinner=False)
def get_connection() -> duckdb.DuckDBPyConnection:
    if not DB_PATH.exists():
        raise FileNotFoundError(
            f"Database not found at {DB_PATH}. Run: python scripts/run_pipeline.py"
        )
    return duckdb.connect(str(DB_PATH), read_only=True)


@dataclass(frozen=True)
class Filters:
    """The dashboard's filter state. Frozen so it can be a cache key."""

    start: date
    end: date
    regions: tuple[str, ...] = ()
    categories: tuple[str, ...] = ()
    sub_categories: tuple[str, ...] = ()
    segments: tuple[str, ...] = ()
    ship_modes: tuple[str, ...] = ()


def where_clause(f: Filters) -> tuple[str, dict[str, Any]]:
    """Build the WHERE clause and its parameters for the filtered fact view."""
    parts = ["order_date_key BETWEEN $start AND $end"]
    params: dict[str, Any] = {"start": f.start, "end": f.end}
    for column, values in (
        ("region", f.regions),
        ("category", f.categories),
        ("sub_category", f.sub_categories),
        ("segment", f.segments),
        ("ship_mode", f.ship_modes),
    ):
        if values:
            parts.append(f"{column} = ANY(${column})")
            params[column] = list(values)
    return " AND ".join(parts), params


@st.cache_data(show_spinner=False)
def query(sql: str, f: Filters, base: str = "analytics.vw_dashboard_fact") -> pd.DataFrame:
    """Run a query against the filtered fact view.

    Write `FROM {{base}}` in the SQL: it is replaced by the filtered subquery, so every
    page automatically respects the same filters and the same definitions.
    """
    where, params = where_clause(f)
    full_sql = sql.replace("{{base}}", f"(SELECT * FROM {base} WHERE {where})")
    return get_connection().execute(full_sql, params).df()


@st.cache_data(show_spinner=False)
def filter_options() -> dict[str, Any]:
    con = get_connection()
    bounds = con.execute(
        "SELECT MIN(order_date_key), MAX(order_date_key) FROM analytics.fact_sales"
    ).fetchone()
    def values(sql: str) -> list[str]:
        return [r[0] for r in con.execute(sql).fetchall()]
    return {
        "min_date": bounds[0],
        "max_date": bounds[1],
        "regions": values("SELECT DISTINCT region FROM analytics.dim_geography ORDER BY 1"),
        "categories": values("SELECT DISTINCT category FROM analytics.dim_product ORDER BY 1"),
        "sub_categories": values("SELECT DISTINCT sub_category FROM analytics.dim_product ORDER BY 1"),
        "segments": values("SELECT DISTINCT segment FROM analytics.dim_customer ORDER BY 1"),
        "ship_modes": values("SELECT DISTINCT ship_mode FROM analytics.dim_shipping ORDER BY service_rank"),
    }


@st.cache_data(show_spinner=False)
def validation_summary() -> pd.DataFrame:
    return get_connection().execute(
        "SELECT status, checks FROM analytics.vw_validation_summary"
    ).df()


@st.cache_data(show_spinner=False)
def kpi_overview() -> pd.DataFrame:
    """Unfiltered headline KPIs (used on the landing page only)."""
    return get_connection().execute("SELECT * FROM analytics.vw_kpi_overview").df()
