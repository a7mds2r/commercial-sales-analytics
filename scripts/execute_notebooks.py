"""Execute every notebook in place, so the committed .ipynb files carry real outputs.

Usage:
    python scripts/execute_notebooks.py                 # all notebooks
    python scripts/execute_notebooks.py 04 05           # only those whose name starts with 04/05
"""
from __future__ import annotations

import sys
import time
from pathlib import Path

import nbformat
from nbconvert.preprocessors import ExecutePreprocessor

sys.path.insert(0, str(Path(__file__).resolve().parent))
from config import NOTEBOOK_DIR  # noqa: E402


def main() -> int:
    prefixes = sys.argv[1:]
    paths = sorted(NOTEBOOK_DIR.glob("*.ipynb"))
    if prefixes:
        paths = [p for p in paths if any(p.name.startswith(x) for x in prefixes)]
    if not paths:
        print("No notebooks matched", file=sys.stderr)
        return 2

    failures = 0
    for path in paths:
        nb = nbformat.read(path, as_version=4)
        ep = ExecutePreprocessor(timeout=600, kernel_name="python3")
        started = time.perf_counter()
        try:
            nb, _ = ep.preprocess(nb, {"metadata": {"path": str(NOTEBOOK_DIR)}})
        except Exception as exc:  # noqa: BLE001
            failures += 1
            print(f"FAILED {path.name}: {type(exc).__name__}: {str(exc)[:400]}")
            continue
        nbformat.write(nb, path)
        errors = sum(
            1 for cell in nb.cells for out in cell.get("outputs", []) if out.get("output_type") == "error"
        )
        print(f"OK     {path.name:<42} {len(nb.cells):>2} cells  {time.perf_counter()-started:5.1f}s  errors={errors}")
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
