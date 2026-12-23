"""Shared paths and constants for the pipeline scripts.

Everything is relative to the project root, so the project runs on any machine
(Windows 11 included) without editing paths.
"""
from __future__ import annotations

import os
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DATA_RAW = PROJECT_ROOT / "data" / "raw"
DATA_PROCESSED = PROJECT_ROOT / "data" / "processed"
DATA_EXPORTS = PROJECT_ROOT / "data" / "exports"
POWERBI_EXPORTS = DATA_EXPORTS / "powerbi"
DATABASE_DIR = PROJECT_ROOT / "database"
DATABASE_PATH = DATABASE_DIR / "sales_analytics.duckdb"
SQL_DIR = PROJECT_ROOT / "sql"
NOTEBOOK_DIR = PROJECT_ROOT / "notebooks"
REPORTS_DIR = PROJECT_ROOT / "reports"
SCREENSHOT_DIR = PROJECT_ROOT / "assets" / "dashboard_screenshots"

RAW_CSV = DATA_RAW / "sample_superstore.csv"

# Expected facts about the source, asserted by the pipeline and the tests.
EXPECTED_ROWS = 9_994
EXPECTED_ORDERS = 5_009
EXPECTED_CUSTOMERS = 793
EXPECTED_PRODUCTS = 1_862
EXPECTED_SALES = 2_297_200.86
EXPECTED_PROFIT = 286_397.02


def ensure_dirs() -> None:
    """Create the directories the pipeline writes to."""
    for d in (DATA_RAW, DATA_PROCESSED, DATA_EXPORTS, POWERBI_EXPORTS, DATABASE_DIR, SCREENSHOT_DIR):
        d.mkdir(parents=True, exist_ok=True)


def db_path() -> Path:
    """Path to the DuckDB file (override with SALES_DB_PATH when needed)."""
    override = os.environ.get("SALES_DB_PATH")
    return Path(override) if override else DATABASE_PATH
