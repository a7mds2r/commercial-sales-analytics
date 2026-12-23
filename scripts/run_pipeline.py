"""Run the whole SQL pipeline from the raw CSV to the validated analytical layer.

Usage (from the project root):
    python scripts/run_pipeline.py            # full rebuild
    python scripts/run_pipeline.py --sql 07   # run one script only

The database is rebuilt from scratch on a full run, so the result is always a function
of data/raw/sample_superstore.csv and the SQL in sql/ — never of manual edits.
"""
from __future__ import annotations

import argparse
import os
import re
import sys
import time
from pathlib import Path

import duckdb

sys.path.insert(0, str(Path(__file__).resolve().parent))
from config import PROJECT_ROOT, RAW_CSV, SQL_DIR, db_path, ensure_dirs  # noqa: E402

STATEMENT_SPLIT = re.compile(r";\s*(?:\n|$)")


def split_statements(sql_text: str) -> list[str]:
    """Split a .sql file into executable statements, ignoring empty chunks."""
    parts = [p.strip() for p in STATEMENT_SPLIT.split(sql_text)]
    return [p for p in parts if p and not _is_only_comments(p)]


def _is_only_comments(chunk: str) -> bool:
    return all(not line.strip() or line.strip().startswith("--") for line in chunk.splitlines())


def run_sql_file(con: duckdb.DuckDBPyConnection, path: Path) -> int:
    statements = split_statements(path.read_text(encoding="utf-8"))
    started = time.perf_counter()
    for i, statement in enumerate(statements, start=1):
        try:
            con.execute(statement)
        except Exception as exc:  # noqa: BLE001 - we want the statement text in the error
            head = " ".join(statement.split())[:300]
            raise RuntimeError(f"{path.name} statement {i} failed: {head}\n{exc}") from exc
    elapsed = time.perf_counter() - started
    print(f"  {path.name:<32} {len(statements):>3} statements   {elapsed:6.2f}s")
    return len(statements)


def main() -> int:
    parser = argparse.ArgumentParser(description="Rebuild the sales analytics warehouse.")
    parser.add_argument("--sql", help="Run only the script whose name starts with this prefix")
    parser.add_argument("--keep-db", action="store_true", help="Do not delete the existing database file")
    args = parser.parse_args()

    ensure_dirs()
    os.chdir(PROJECT_ROOT)  # SQL files use paths relative to the project root
    if not RAW_CSV.exists():
        print(f"ERROR: raw data not found at {RAW_CSV}", file=sys.stderr)
        print("Download it as documented in data/raw/SOURCE.md", file=sys.stderr)
        return 2

    target = db_path()
    if not args.keep_db and target.exists():
        for suffix in ("", ".wal"):
            p = Path(str(target) + suffix)
            if p.exists():
                p.unlink()

    con = duckdb.connect(str(target))
    con.execute("PRAGMA threads=2")  # keep it light on an 8 GB machine

    files = sorted(SQL_DIR.glob("*.sql"))
    if args.sql:
        files = [f for f in files if f.name.startswith(args.sql)]
        if not files:
            print(f"No SQL file matches prefix {args.sql!r}", file=sys.stderr)
            return 2

    print(f"DuckDB {duckdb.__version__} -> {target}")
    total = 0
    for path in files:
        total += run_sql_file(con, path)
    print(f"  {total} statements executed")

    if not args.sql:
        checks = con.execute(
            "SELECT status, COUNT(*) FROM analytics.validation_results GROUP BY 1 ORDER BY 1"
        ).fetchall()
        print("Validation:", ", ".join(f"{s}={n}" for s, n in checks))
        kpi = con.execute(
            "SELECT total_sales, total_profit, profit_margin, total_orders, total_customers "
            "FROM analytics.vw_kpi_overview"
        ).fetchone()
        print(
            f"KPI check  : sales={kpi[0]:,.2f}  profit={kpi[1]:,.2f}  "
            f"margin={kpi[2]:.2%}  orders={kpi[3]:,}  customers={kpi[4]:,}"
        )
        failed = con.execute(
            "SELECT COUNT(*) FROM analytics.validation_results WHERE status = 'failed'"
        ).fetchone()[0]
        con.close()
        if failed:
            print(f"FAILED checks: {failed}", file=sys.stderr)
            return 1
        print("Pipeline finished: no failed validation checks.")
    else:
        con.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
