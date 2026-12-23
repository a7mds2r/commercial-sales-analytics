"""Launch the dashboard and capture one screenshot per page.

Usage:
    python scripts/capture_screenshots.py

Writes PNG files to assets/dashboard_screenshots/. Requires playwright:
    pip install playwright && python -m playwright install chromium

The dashboard reads the DuckDB warehouse, so run scripts/run_pipeline.py first.
"""
from __future__ import annotations

import subprocess
import sys
import time
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from config import PROJECT_ROOT, SCREENSHOT_DIR  # noqa: E402

PORT = 8501
PAGES = [
    (0, "00_home"),
    (1, "01_executive_overview"),
    (2, "02_product_profitability"),
    (3, "03_discount_analysis"),
    (4, "04_customer_analytics"),
    (5, "05_seasonality"),
    (6, "06_shipping"),
]


def wait_for_server(timeout: int = 90) -> None:
    started = time.time()
    while time.time() - started < timeout:
        try:
            with urllib.request.urlopen(f"http://localhost:{PORT}/_stcore/health", timeout=2) as r:
                if r.status == 200:
                    return
        except Exception:  # noqa: BLE001 - server not up yet
            time.sleep(1)
    raise RuntimeError("Streamlit did not start in time")


def main() -> int:
    from playwright.sync_api import sync_playwright

    SCREENSHOT_DIR.mkdir(parents=True, exist_ok=True)
    proc = subprocess.Popen(
        [sys.executable, "-m", "streamlit", "run", "dashboard/app.py",
         "--server.headless", "true", "--server.port", str(PORT),
         "--browser.gatherUsageStats", "false"],
        cwd=PROJECT_ROOT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
    )
    try:
        wait_for_server()
        with sync_playwright() as p:
            browser = p.chromium.launch()
            page = browser.new_page(viewport={"width": 1500, "height": 2600}, device_scale_factor=1)
            for index, name in PAGES:
                page.goto(f"http://localhost:{PORT}/?page={index}", wait_until="networkidle")
                page.wait_for_selector(".block-container", timeout=30000)
                page.wait_for_timeout(3500)  # let Plotly finish drawing
                target = SCREENSHOT_DIR / f"{name}.png"
                page.screenshot(path=str(target), full_page=True)
                print(f"captured {target.name}  {target.stat().st_size/1024:.0f} KB")
            browser.close()
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=10)
        except subprocess.TimeoutExpired:
            proc.kill()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
