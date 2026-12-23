"""Page 2 — Product and category profitability."""
from __future__ import annotations

import streamlit as st

from components import charts
from components.kpi import kpi_row
from utils.db import Filters, query
from utils.format import money

SUB_CATEGORY = """
SELECT category, sub_category,
       SUM(sales)  AS sales,
       SUM(profit) AS profit,
       SUM(profit) / NULLIF(SUM(sales), 0) AS profit_margin,
       COUNT(DISTINCT order_id) AS orders
FROM {{base}}
GROUP BY category, sub_category
ORDER BY profit ASC
"""

PRODUCTS = """
SELECT product_id, product_name, category, sub_category,
       SUM(sales)  AS sales,
       SUM(profit) AS profit,
       SUM(profit) / NULLIF(SUM(sales), 0) AS profit_margin,
       SUM(quantity) AS quantity
FROM {{base}}
GROUP BY product_id, product_name, category, sub_category
ORDER BY profit DESC
"""


def render(f: Filters) -> None:
    st.title("Product & Category Profitability")
    st.caption("المنتجات والفئات: الربح والإيراد والمنتجات الخاسرة")

    sub = query(SUB_CATEGORY, f)
    if sub.empty:
        charts.empty_state()
        return
    products = query(PRODUCTS, f)
    loss_products = products[products["profit"] < 0]

    kpi_row([
        ("الفئات الفرعية", f"{len(sub):,}", "عدد الفئات الفرعية داخل الفلاتر"),
        ("منتجات خاسرة", f"{len(loss_products):,}", "منتجات ربحها الإجمالي أقل من صفر"),
        ("خسارة هذه المنتجات", money(loss_products["profit"].sum()), "SUM(profit) للمنتجات الخاسرة"),
        ("أسوأ فئة فرعية", str(sub.iloc[0]["sub_category"]), "أقل فئة فرعية في الربح"),
    ])

    st.markdown("")
    st.plotly_chart(
        charts.bar(sub, "sub_category", "profit", "الربح حسب الفئة الفرعية (الأحمر = خسارة)",
                   "الربح", color_by_sign=True, money_y=True),
        width="stretch",
    )

    left, right = st.columns(2)
    with left:
        st.plotly_chart(charts.bar(sub.nlargest(10, "profit"), "sub_category", "profit",
                                   "أعلى 10 فئات فرعية ربحاً", "الربح"), width="stretch")
    with right:
        st.plotly_chart(charts.bar(sub.head(10), "sub_category", "profit",
                                   "أدنى 10 فئات فرعية", "الربح", color_by_sign=True, money_y=True),
                        width="stretch")

    st.markdown("#### الإيراد مقابل الربح على مستوى المنتج")
    st.caption("كل نقطة منتج. النقاط بمبيعات عالية وربح قريب من الصفر أو سالب هي التي تبيع كثيراً وتربح قليلاً.")
    st.plotly_chart(
        charts.scatter(products, "sales", "profit", "المبيعات (لوغاريتمي) مقابل الربح",
                       color="category", log_x=True, hover=["product_name", "sub_category"],
                       labels={"sales": "المبيعات (لوغاريتمي)", "profit": "الربح",
                               "category": "الفئة"}),
        width="stretch",
    )

    cols = ["product_name", "sub_category", "sales", "profit", "profit_margin"]
    rename = {"product_name": "المنتج", "sub_category": "الفئة الفرعية",
              "sales": "المبيعات", "profit": "الربح", "profit_margin": "الهامش بالمئة"}

    def tidy(df):
        return (df[cols]
                .assign(sales=lambda d: d["sales"].round(0),
                        profit=lambda d: d["profit"].round(0),
                        profit_margin=lambda d: (d["profit_margin"] * 100).round(1))
                .rename(columns=rename))

    left, right = st.columns(2)
    with left:
        st.markdown("#### مبيعات عالية وهامش ضعيف")
        weak = products[(products["sales"] >= products["sales"].quantile(0.75)) &
                        (products["profit_margin"] <= products["profit_margin"].quantile(0.25))]
        st.dataframe(tidy(weak.nlargest(15, "sales")), hide_index=True,
                     width="stretch", height=380)
    with right:
        st.markdown("#### أكبر 15 منتجاً في الخسارة")
        st.dataframe(tidy(loss_products.nsmallest(15, "profit")), hide_index=True,
                     width="stretch", height=380)
    st.caption("المصدر: `analytics.vw_dashboard_fact` مجمّعاً على مستوى المنتج داخل الفلاتر.")
