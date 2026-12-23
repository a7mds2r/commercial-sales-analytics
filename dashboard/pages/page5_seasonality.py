"""Page 5 — Seasonality: months, quarters, year over year, seasonal index."""
from __future__ import annotations

import streamlit as st

from components import charts
from components.kpi import kpi_row
from utils.db import Filters, query
from utils.format import money, pct

MONTHLY = """
SELECT year_month, year, month,
       SUM(sales)  AS sales,
       SUM(profit) AS profit,
       SUM(profit) / NULLIF(SUM(sales), 0) AS profit_margin,
       COUNT(DISTINCT order_id) AS orders
FROM {{base}}
GROUP BY year_month, year, month
ORDER BY year_month
"""

BY_MONTH = """
SELECT month, month_name,
       SUM(sales)  AS sales,
       SUM(profit) AS profit,
       SUM(profit) / NULLIF(SUM(sales), 0) AS profit_margin
FROM {{base}}
GROUP BY month, month_name
ORDER BY month
"""

BY_QUARTER = """
SELECT year, quarter, year_quarter,
       SUM(sales)  AS sales,
       SUM(profit) AS profit,
       SUM(profit) / NULLIF(SUM(sales), 0) AS profit_margin
FROM {{base}}
GROUP BY year, quarter, year_quarter
ORDER BY year, quarter
"""


def render(f: Filters) -> None:
    st.title("Seasonality")
    st.caption("الموسمية: الشهور والأرباع والمؤشر الموسمي")

    monthly = query(MONTHLY, f)
    if monthly.empty:
        charts.empty_state()
        return
    by_month = query(BY_MONTH, f)
    by_quarter = query(BY_QUARTER, f)

    peak = monthly.loc[monthly["sales"].idxmax()]
    weakest = monthly.loc[monthly["sales"].idxmin()]
    best_margin = monthly.loc[monthly["profit_margin"].idxmax()]
    kpi_row([
        ("أعلى شهر مبيعاً", f"{peak['year_month']} ({money(peak['sales'])})", "أعلى SUM(sales) شهري"),
        ("أقل شهر مبيعاً", f"{weakest['year_month']} ({money(weakest['sales'])})", "أقل SUM(sales) شهري"),
        ("أعلى شهر هامشاً", f"{best_margin['year_month']} ({pct(best_margin['profit_margin'])})",
         "أعلى هامش شهري داخل الفلاتر"),
        ("أشهر البيانات", f"{len(monthly):,}", "عدد الأشهر داخل الفلاتر"),
    ])

    st.markdown("")
    st.plotly_chart(
        charts.dual_line(monthly, "year_month", "sales", "profit",
                         "المبيعات والربح شهرياً", "المبيعات ($)", "الربح ($)",
                         names={"sales": "المبيعات", "profit": "الربح"}),
        width="stretch",
    )

    left, right = st.columns(2)
    with left:
        st.plotly_chart(charts.bar(by_month, "month_name", "sales", "إجمالي المبيعات حسب الشهر",
                                   "المبيعات", money_y=True), width="stretch")
    with right:
        st.plotly_chart(charts.bar(by_month, "month_name", "profit_margin", "الهامش حسب الشهر",
                                   "الهامش", color_by_sign=True, pct_y=True), width="stretch")

    st.markdown("#### الأرباع والسنة على سنة")
    pivot = by_quarter.pivot(index="year", columns="quarter", values="sales")
    fig_df = pivot.reset_index().rename(columns={1: "Q1", 2: "Q2", 3: "Q3", 4: "Q4"})
    st.plotly_chart(
        charts.grouped_bar(fig_df, "year", [c for c in ["Q1", "Q2", "Q3", "Q4"] if c in fig_df.columns],
                           "المبيعات حسب الربع وكل سنة", "المبيعات"),
        width="stretch",
    )

    st.markdown("#### الهوامش حسب السنة والشهر")
    heat = query(
        "SELECT year, month, SUM(profit)/NULLIF(SUM(sales),0)*100 AS margin_pct "
        "FROM {{base}} GROUP BY year, month ORDER BY year, month", f)
    st.plotly_chart(charts.heatmap(heat, "year", "month", "margin_pct",
                                   "هامش الربح % لكل سنة وشهر", "الهامش بالمئة"),
                    width="stretch")
    st.caption("المصدر: `analytics.vw_dashboard_fact` مجمّعاً شهرياً وربعياً داخل الفلاتر.")
