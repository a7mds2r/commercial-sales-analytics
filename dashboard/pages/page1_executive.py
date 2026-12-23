"""Page 1 — Executive overview: the six headline KPIs, trends, category and region."""
from __future__ import annotations

import streamlit as st

from components import charts
from components.kpi import kpi_row, section
from utils.db import Filters, query
from utils.format import integer, money, pct

KPIS = """
SELECT SUM(sales)                          AS total_sales,
       SUM(profit)                         AS total_profit,
       SUM(profit) / NULLIF(SUM(sales), 0) AS profit_margin,
       COUNT(DISTINCT order_id)            AS total_orders,
       COUNT(DISTINCT customer_id)         AS total_customers,
       SUM(sales) / COUNT(DISTINCT order_id) AS avg_order_value
FROM {{base}}
"""

MONTHLY = """
SELECT year_month, SUM(sales) AS sales, SUM(profit) AS profit
FROM {{base}} GROUP BY year_month ORDER BY year_month
"""

BY_CATEGORY = """
SELECT category, SUM(sales) AS sales, SUM(profit) AS profit,
       SUM(profit) / NULLIF(SUM(sales), 0) AS profit_margin,
       COUNT(DISTINCT order_id) AS orders
FROM {{base}} GROUP BY category ORDER BY profit DESC
"""

BY_REGION = """
SELECT region, SUM(sales) AS sales, SUM(profit) AS profit,
       SUM(profit) / NULLIF(SUM(sales), 0) AS profit_margin,
       COUNT(DISTINCT order_id) AS orders
FROM {{base}} GROUP BY region ORDER BY profit DESC
"""


def render(f: Filters) -> None:
    st.title("Executive Overview")
    st.caption("نظرة عامة: المؤشرات الرئيسية والاتجاهات داخل الفلاتر الحالية")
    k = query(KPIS, f)
    if k.empty or not k.iloc[0]["total_orders"]:
        charts.empty_state()
        return
    row = k.iloc[0]

    kpi_row([
        ("إجمالي المبيعات", money(row["total_sales"]), "SUM(sales) على السطور المفلترة"),
        ("إجمالي الربح", money(row["total_profit"]), "SUM(profit) على السطور المفلترة"),
        ("هامش الربح", pct(row["profit_margin"]), "SUM(profit) / SUM(sales)"),
        ("عدد الأوردرات", integer(row["total_orders"]), "COUNT(DISTINCT order_id)"),
        ("عدد العملاء", integer(row["total_customers"]), "COUNT(DISTINCT customer_id)"),
        ("متوسط قيمة الأوردر", money(row["avg_order_value"]), "SUM(sales) / عدد الأوردرات"),
    ])

    st.markdown("")
    section("الاتجاه الشهري", "المبيعات والربح شهرياً داخل الفلاتر الحالية")
    monthly = query(MONTHLY, f)
    st.plotly_chart(
        charts.dual_line(monthly, "year_month", "sales", "profit",
                         "المبيعات والربح شهرياً", "المبيعات ($)", "الربح ($)",
                         names={"sales": "المبيعات", "profit": "الربح"}),
        width="stretch",
    )

    left, right = st.columns(2)
    cat = query(BY_CATEGORY, f)
    reg = query(BY_REGION, f)
    with left:
        st.plotly_chart(charts.bar(cat, "category", "profit", "الربح حسب الفئة", "الربح",
                                   color_by_sign=True, money_y=True), width="stretch")
    with right:
        st.plotly_chart(charts.bar(reg, "region", "profit", "الربح حسب المنطقة", "الربح",
                                   color_by_sign=True, money_y=True), width="stretch")

    st.markdown("#### جدول الفئات والمناطق")
    c1, c2 = st.columns(2)
    with c1:
        st.dataframe(
            cat.assign(profit_margin=lambda d: (d["profit_margin"] * 100).round(2),
                       sales=lambda d: d["sales"].round(0), profit=lambda d: d["profit"].round(0))
               .rename(columns={"category": "الفئة", "sales": "المبيعات", "profit": "الربح",
                                "profit_margin": "الهامش بالمئة", "orders": "الأوردرات"}),
            hide_index=True, width="stretch",
        )
    with c2:
        st.dataframe(
            reg.assign(profit_margin=lambda d: (d["profit_margin"] * 100).round(2),
                       sales=lambda d: d["sales"].round(0), profit=lambda d: d["profit"].round(0))
               .rename(columns={"region": "المنطقة", "sales": "المبيعات", "profit": "الربح",
                                "profit_margin": "الهامش بالمئة", "orders": "الأوردرات"}),
            hide_index=True, width="stretch",
        )
    st.caption("المصدر: `analytics.vw_dashboard_fact` مفلتراً بنفس فلاتر الصفحة.")
