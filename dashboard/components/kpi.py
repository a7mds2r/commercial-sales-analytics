"""KPI cards with one consistent look across pages."""
from __future__ import annotations

import streamlit as st

LRI, PDI = "\u2066", "\u2069"


def ltr(value: str) -> str:
    """Wrap a value in an explicit left-to-right isolate.

    KPI cards sit in a right-to-left page, so without the isolate a minus sign or a
    parenthesised percentage jumps to the wrong side.
    """
    return f"{LRI}{value}{PDI}"


def kpi_row(items: list[tuple[str, str, str | None]]) -> None:
    """Render a row of KPI cards.

    items: list of (label, value, help_text). Help text names the definition, so a
    manager can see what the number means without opening the SQL.
    """
    columns = st.columns(len(items))
    for column, (label, value, help_text) in zip(columns, items):
        with column:
            st.metric(label=label, value=ltr(value), help=help_text)


def section(title: str, subtitle: str | None = None) -> None:
    st.markdown(f"#### {title}")
    if subtitle:
        st.caption(subtitle)
