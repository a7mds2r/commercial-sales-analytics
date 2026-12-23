"""Page 6 — Shipping: modes, delivery lag, and what cannot be measured."""
from __future__ import annotations

import streamlit as st

from components import charts
from components.kpi import kpi_row
from utils.db import Filters, query
from utils.format import money, number, pct

MODES = """
SELECT ship_mode,
       COUNT(DISTINCT order_id)            AS orders,
       SUM(sales)                          AS sales,
       SUM(profit)                         AS profit,
       SUM(profit) / NULLIF(SUM(sales), 0) AS profit_margin,
       AVG(ship_days)                      AS avg_ship_days,
       COUNT(*) FILTER (WHERE is_loss_line) * 1.0 / COUNT(*) AS share_loss_lines
FROM {{base}}
GROUP BY ship_mode
ORDER BY profit DESC
"""

LAG = """
SELECT ship_days,
       COUNT(*)                            AS order_lines,
       SUM(sales)                          AS sales,
       SUM(profit)                         AS profit,
       SUM(profit) / NULLIF(SUM(sales), 0) AS profit_margin
FROM {{base}}
GROUP BY ship_days
ORDER BY ship_days
"""

REGION_MODE = """
SELECT region, ship_mode,
       SUM(profit) / NULLIF(SUM(sales), 0) * 100 AS margin_pct,
       CASE ship_mode WHEN 'Same Day' THEN 1 WHEN 'First Class' THEN 2
                      WHEN 'Second Class' THEN 3 ELSE 4 END AS band_order
FROM {{base}}
GROUP BY region, ship_mode
ORDER BY region, band_order
"""


def render(f: Filters) -> None:
    st.title("Shipping Analysis")
    st.caption("الشحن: الأوضاع ومدة التوصيل وما لا يمكن قياسه")
    st.warning(
        "**حدود البيانات:** الملف لا يحتوي عمود تكلفة شحن ولا تكلفة وحدة. كل ما في هذه الصفحة يقيس "
        "العلاقة بين وضع الشحن/مدة التوصيل والربح المعطى من المصدر — وليس أثر تكلفة الشحن على الربح. "
        "لم يتم اختلاق أي رقم لسد هذه الفجوة."
    )

    modes = query(MODES, f)
    if modes.empty:
        charts.empty_state()
        return
    lag = query(LAG, f)

    best = modes.loc[modes["profit_margin"].idxmax()]
    worst = modes.loc[modes["profit_margin"].idxmin()]
    kpi_row([
        ("أعلى وضع ربحية", f"{best['ship_mode']} ({pct(best['profit_margin'])})", "أعلى هامش بين أوضاع الشحن"),
        ("أدنى وضع ربحية", f"{worst['ship_mode']} ({pct(worst['profit_margin'])})", "أدنى هامش"),
        ("متوسط مدة الشحن", f"{number(modes['avg_ship_days'].mean(), 1)} يوم",
         "AVG(ship_days) لكل الأوضاع"),
        ("أطول مدة مسجلة", f"{int(lag['ship_days'].max())} يوم", "MAX(ship_days) داخل الفلاتر"),
    ])

    st.markdown("")
    left, right = st.columns(2)
    with left:
        st.plotly_chart(charts.bar(modes, "ship_mode", "profit_margin", "الهامش حسب وضع الشحن",
                                   "الهامش", pct_y=True), width="stretch")
    with right:
        st.plotly_chart(charts.bar(modes, "ship_mode", "profit", "الربح حسب وضع الشحن",
                                   "الربح", money_y=True), width="stretch")

    st.markdown("#### مدة الشحن: التوزيع والهامش")
    st.plotly_chart(charts.dual_line(lag, "ship_days", "order_lines", "profit_margin",
                                     "عدد السطور والهامش لكل مدة شحن", "عدد السطور", "الهامش",
                                     money=False, pct_second=True,
                                     names={"order_lines": "عدد السطور",
                                            "profit_margin": "الهامش"}),
                    width="stretch")

    st.markdown("#### المنطقة ووضع الشحن")
    st.plotly_chart(charts.heatmap(query(REGION_MODE, f), "region", "ship_mode", "margin_pct",
                                   "الهامش % حسب المنطقة ووضع الشحن", "الهامش بالمئة"),
                    width="stretch")

    st.dataframe(
        modes.assign(sales=lambda d: d["sales"].round(0), profit=lambda d: d["profit"].round(0),
                     profit_margin=lambda d: (d["profit_margin"] * 100).round(1),
                     avg_ship_days=lambda d: d["avg_ship_days"].round(1),
                     share_loss_lines=lambda d: (d["share_loss_lines"] * 100).round(1))
             .rename(columns={"ship_mode": "وضع الشحن", "orders": "أوردرات", "sales": "المبيعات",
                              "profit": "الربح", "profit_margin": "الهامش بالمئة",
                              "avg_ship_days": "متوسط المدة", "share_loss_lines": "نسبة السطور الخاسرة"}),
        hide_index=True, width="stretch",
    )
    st.caption("المصدر: `analytics.vw_dashboard_fact` مجمّعاً حسب وضع الشحن ومدة الشحن.")
