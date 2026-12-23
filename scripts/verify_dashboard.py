"""Exercise every dashboard page without changing the warehouse."""

from pathlib import Path
import sys

from streamlit.testing.v1 import AppTest


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8", errors="backslashreplace")
    root = Path(__file__).resolve().parents[1]
    app = AppTest.from_file(str(root / "dashboard" / "app.py"), default_timeout=60).run()
    if app.exception or app.error:
        raise RuntimeError("Dashboard failed on startup")
    pages = list(app.sidebar.radio[0].options)
    for page in pages:
        app.sidebar.radio[0].set_value(page).run()
        if app.exception or app.error:
            raise RuntimeError(f"Dashboard failed on {page}")
        print(f"PASS: {page}")
    print(f"{len(pages)} pages passed")


if __name__ == "__main__":
    main()
