"""Shared pytest fixtures.

The tests read the built warehouse. Run `python scripts/run_pipeline.py` first; the tests
skip with a clear message if the database is missing rather than failing mysteriously.
"""
from __future__ import annotations

import sys
from pathlib import Path

import duckdb
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from config import (  # noqa: E402
    DATABASE_PATH,
    EXPECTED_CUSTOMERS,
    EXPECTED_ORDERS,
    EXPECTED_PROFIT,
    EXPECTED_PRODUCTS,
    EXPECTED_ROWS,
    EXPECTED_SALES,
)


@pytest.fixture(scope="session")
def con():
    if not DATABASE_PATH.exists():
        pytest.skip(f"Database not built at {DATABASE_PATH}; run scripts/run_pipeline.py")
    connection = duckdb.connect(str(DATABASE_PATH), read_only=True)
    yield connection
    connection.close()


@pytest.fixture(scope="session")
def expected():
    return {
        "rows": EXPECTED_ROWS,
        "orders": EXPECTED_ORDERS,
        "customers": EXPECTED_CUSTOMERS,
        "products": EXPECTED_PRODUCTS,
        "sales": EXPECTED_SALES,
        "profit": EXPECTED_PROFIT,
    }
