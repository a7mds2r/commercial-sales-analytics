"""Create the DuckDB database and load the raw CSV (step 01), then report what was loaded.

Usage:
    python scripts/setup_database.py
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

import duckdb

sys.path.insert(0, str(Path(__file__).resolve().parent))
from config import PROJECT_ROOT, RAW_CSV, db_path, ensure_dirs  # noqa: E402
from run_pipeline import run_sql_file  # noqa: E402


def main() -> int:
    ensure_dirs()
    os.chdir(PROJECT_ROOT)
    if not RAW_CSV.exists():
        print(f"ERROR: {RAW_CSV} is missing. See data/raw/SOURCE.md", file=sys.stderr)
        return 2
    target = db_path()
    if target.exists():
        print(f"Database already exists: {target}")
        print("Run 'python scripts/run_pipeline.py' for a full rebuild.")
        return 0
    con = duckdb.connect(str(target))
    run_sql_file(con, Path(__file__).resolve().parents[1] / "sql" / "01_create_database.sql")
    rows = con.execute("SELECT COUNT(*) FROM raw.raw_superstore").fetchone()[0]
    print(f"Loaded {rows:,} raw rows into raw.raw_superstore at {target}")
    con.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
