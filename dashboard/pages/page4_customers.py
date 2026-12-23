"""Page 4 — Customer analytics: segments, concentration, loss-making customers."""
from __future__ import annotations

import numpy as np
import streamlit as st

from components import charts
from components.kpi import kpi_row
from utils.db import Filters, query
from utils.format import money, pct

SEGMENTS = """
SELECT segment,
       COUNT(DISTINCT customer_id)         AS customers,
       COUNT(DISTINCT order_id)            AS orders,
       SUM(sales)                          AS sales,
       SUM(profit)                         AS profit,
       SUM(profit) / NULLIF(SUM(sales), 0) AS profit_margin,
       SUM(sales) / COUNT(DISTINCT customer_id)  AS sales_per_customer,
       SUM(profit) / COUNT(DISTINCT customer_id) AS profit_per_customer
FROM {{base}}
GROUP BY segment
ORDER BY profit DESC
"""

CUSTOMERS = """
SELECT customer_id, customer_name, segment,
       SUM(sales)  AS sales,
       SUM(profit) AS profit,
       COUNT(DISTINCT order_id) AS orders,
       SUM(profit) / NULLIF(SUM(sales), 0) AS profit_margin
FROM {{base}}
GROUP BY customer_id, customer_name, segment
ORDER BY profit DESC
"""


def render(f: Filters) -> None:
    st.title("Customer Analytics")
    st.caption("العملاء: الشرائح وتركيز الربح والعملاء الخاسرون")
    seg = query(SEGMENTS, f)
    cust = query(CUSTOMERS, f)
    if seg.empty or cust.empty:
        charts.empty_state()
        return

    total_profit = cust["profit"].sum()
    loss = cust[cust["profit"] < 0]
    ordered = cust.sort_values("profit", ascending=False).reset_index(drop=True)
    ordered["cum_share"] = ordered["profit"].cumsum() / total_profit
    n80 = int((ordered["cum_share"] < 0.80).sum() + 1)

    kpi_row([
        ("العملاء", f"{len(cust):,}", "COUNT(DISTINCT customer_id)"),
        ("عملاء يمثلون 80% من الربح", f"{n80:,} ({n80/len(cust):.1%})",
         "عدد العملاء المطلوب للوصول إلى 80% من الربح التراكمي"),
        ("عملاء خاسرون", f"{len(loss):,} ({len(loss)/len(cust):.1%})", "عملاء ربحهم الإجمالي أقل من صفر"),
        ("خسارة هؤلاء العملاء", money(loss["profit"].sum()), "SUM(profit) للعملاء الخاسرين"),
    ])

    st.markdown("")
    left, right = st.columns(2)
    with left:
        st.plotly_chart(charts.bar(seg, "segment", "profit", "الربح حسب شريحة العميل", "الربح", money_y=True),
                        width="stretch")
    with right:
        st.plotly_chart(charts.bar(seg, "segment", "profit_margin", "الهامش حسب شريحة العميل", "الهامش", pct_y=True),
                        width="stretch")

    st.markdown("#### تركيز الربح (منحنى باريتو)")
    curve = ordered.assign(share_customers=(np.arange(len(ordered)) + 1) / len(ordered) * 100,
                           cum_profit_pct=ordered["cum_share"] * 100)
    st.plotly_chart(
        charts.line(curve, "share_customers", ["cum_profit_pct"],
                    f"{n80:,} عميل ({n80/len(cust):.1%}) يصنعون 80% من الربح",
                    "الربح التراكمي بالمئة"),
        width="stretch",
    )
    st.caption("المنحنى يتجاوز 100% في وسطه لأن ربح بعض العملاء سالب ويُخصم من الإجمالي، وينتهي عند 100%.")

    left, right = st.columns(2)
    with left:
        st.markdown("#### توزيع ربح العميل")
        hist = cust.loc[cust["profit"].between(-3000, 5000), ["profit"]]
        st.plotly_chart(
            charts.histogram(hist, "profit", "توزيع ربح العميل (بين -3000 و5000 دولار)",
                             nbins=40, x_title="ربح العميل", y_title="عدد العملاء"),
            width="stretch")
    with right:
        st.markdown("#### أعلى 10 عملاء ربحاً")
        st.dataframe(
            cust.nlargest(10, "profit")[["customer_name", "segment", "sales", "profit", "profit_margin"]]
                .assign(sales=lambda d: d["sales"].round(0), profit=lambda d: d["profit"].round(0),
                        profit_margin=lambda d: (d["profit_margin"] * 100).round(1))
                .rename(columns={"customer_name": "العميل", "segment": "الشريحة", "sales": "المبيعات",
                                 "profit": "الربح", "profit_margin": "الهامش بالمئة"}),
            hide_index=True, width="stretch", height=330,
        )

    st.markdown("#### أكبر 15 عميلاً في الخسارة")
    st.dataframe(
        loss.nsmallest(15, "profit")[["customer_name", "segment", "orders", "sales", "profit", "profit_margin"]]
            .assign(sales=lambda d: d["sales"].round(0), profit=lambda d: d["profit"].round(0),
                    profit_margin=lambda d: (d["profit_margin"] * 100).round(1))
            .rename(columns={"customer_name": "العميل", "segment": "الشريحة", "orders": "أوردرات",
                             "sales": "المبيعات", "profit": "الربح", "profit_margin": "الهامش بالمئة"}),
        hide_index=True, width="stretch", height=380,
    )
    st.caption("المصدر: `analytics.vw_dashboard_fact` مجمّعاً على مستوى العميل داخل الفلاتر.")
