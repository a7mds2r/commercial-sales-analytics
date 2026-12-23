"""Page 3 — Discount analysis: where discounting turns into a loss."""
from __future__ import annotations

import streamlit as st

from components import charts
from components.kpi import kpi_row
from utils.db import Filters, query
from utils.format import money, pct

BANDS = """
SELECT discount_band,
       MIN(CASE WHEN discount_band = 'none' THEN 0
                WHEN discount_band = 'low' THEN 1
                WHEN discount_band = 'medium' THEN 2
                WHEN discount_band = 'high' THEN 3
                WHEN discount_band = 'very_high' THEN 4
                ELSE 5 END) AS band_order,
       COUNT(*)                                AS order_lines,
       SUM(sales)                              AS sales,
       SUM(profit)                             AS profit,
       SUM(profit) / NULLIF(SUM(sales), 0)     AS profit_margin,
       COUNT(*) FILTER (WHERE is_loss_line) * 1.0 / COUNT(*) AS share_loss_lines
FROM {{base}}
GROUP BY discount_band
ORDER BY band_order
"""

LEVELS = """
SELECT discount,
       COUNT(*)                            AS order_lines,
       SUM(sales)                          AS sales,
       SUM(profit)                         AS profit,
       SUM(profit) / NULLIF(SUM(sales), 0) AS profit_margin,
       COUNT(*) FILTER (WHERE is_loss_line) * 1.0 / COUNT(*) AS share_loss_lines
FROM {{base}}
GROUP BY discount
ORDER BY discount
"""

SCATTER = """
SELECT discount, line_profit_margin, sales, profit, category
FROM {{base}} USING SAMPLE 2000 ROWS
"""

CATEGORY_BAND = """
SELECT category, discount_band,
       SUM(profit) / NULLIF(SUM(sales), 0) * 100 AS margin_pct,
       CASE discount_band WHEN 'none' THEN 0 WHEN 'low' THEN 1 WHEN 'medium' THEN 2
            WHEN 'high' THEN 3 WHEN 'very_high' THEN 4 ELSE 5 END AS band_order
FROM {{base}}
GROUP BY category, discount_band
ORDER BY category, band_order
"""

REGION_BAND = """
SELECT region, discount_band,
       SUM(profit) / NULLIF(SUM(sales), 0) * 100 AS margin_pct,
       CASE discount_band WHEN 'none' THEN 0 WHEN 'low' THEN 1 WHEN 'medium' THEN 2
            WHEN 'high' THEN 3 WHEN 'very_high' THEN 4 ELSE 5 END AS band_order
FROM {{base}}
GROUP BY region, discount_band
ORDER BY region, band_order
"""


def render(f: Filters) -> None:
    st.title("Discount Analysis")
    st.caption("الخصومات: أين يتحول الخصم إلى خسارة")
    st.caption(
        "الخصومات مستويات منفصلة في البيانات (0 و10 و15 و20 و30 و32 و40 و45 و50 و60 و70 و80 بالمئة). "
        "الشرائح أدناه مقطوعة على هذه المستويات نفسها، وحدودها موثقة في `analytics.discount_bands`."
    )

    bands = query(BANDS, f)
    if bands.empty:
        charts.empty_state()
        return

    zero = bands[bands["discount_band"] == "none"]
    high = bands[bands["discount_band"].isin(["high", "very_high", "extreme"])]
    kpi_row([
        ("هامش بدون خصم", pct(zero["profit_margin"].iloc[0]) if not zero.empty else "—",
         "SUM(profit)/SUM(sales) للسطور بدون خصم"),
        ("هامش الشريحة المرتفعة", pct(high["profit_margin"].iloc[0]) if not high.empty else "—",
         "أول شريحة يتحول فيها الربح المجمّع إلى خسارة على مستوى البيانات كلها"),
        ("ربح الشرائح المرتفعة", money(high["profit"].sum()), "SUM(profit) للسطور بخصم 21% أو أكثر"),
        ("نسبة السطور الخاسرة", pct((bands["share_loss_lines"] * bands["order_lines"]).sum()
                                    / bands["order_lines"].sum()), "سطور ربحها أقل من صفر"),
    ])

    st.markdown("")
    left, right = st.columns(2)
    with left:
        st.plotly_chart(charts.bar(bands, "discount_band", "profit_margin",
                                   "هامش الربح حسب شريحة الخصم", "الهامش",
                                   color_by_sign=True, pct_y=True), width="stretch")
    with right:
        st.plotly_chart(charts.bar(bands, "discount_band", "profit",
                                   "الربح حسب شريحة الخصم", "الربح",
                                   color_by_sign=True, money_y=True), width="stretch")

    st.markdown("#### الهامش عند كل مستوى خصم فعلي")
    levels = query(LEVELS, f)
    st.plotly_chart(
        charts.line(levels.assign(discount_pct=levels["discount"] * 100),
                    "discount_pct", ["profit_margin"], "الهامش مقابل مستوى الخصم بالمئة", "الهامش",
                    pct_y=True),
        width="stretch",
    )
    st.dataframe(
        levels.assign(discount=lambda d: (d["discount"] * 100).round(0),
                      profit_margin=lambda d: (d["profit_margin"] * 100).round(1),
                      share_loss_lines=lambda d: (d["share_loss_lines"] * 100).round(1),
                      sales=lambda d: d["sales"].round(0), profit=lambda d: d["profit"].round(0))
              .rename(columns={"discount": "نسبة الخصم", "order_lines": "سطور", "sales": "المبيعات",
                               "profit": "الربح", "profit_margin": "الهامش بالمئة",
                               "share_loss_lines": "نسبة السطور الخاسرة"}),
        hide_index=True, width="stretch",
    )

    st.markdown("#### العلاقة بين الخصم وهامش السطر")
    scatter = query(SCATTER, f)
    st.plotly_chart(
        charts.scatter(scatter, "discount", "line_profit_margin",
                       "الخصم مقابل هامش السطر (عينة 2000 سطر)", color="category",
                       x_title="الخصم", y_title="هامش السطر", pct_y=True,
                       hover=["sales", "profit"],
                       labels={"category": "الفئة", "discount": "الخصم",
                               "line_profit_margin": "هامش السطر"}),
        width="stretch",
    )

    left, right = st.columns(2)
    with left:
        st.plotly_chart(charts.heatmap(query(CATEGORY_BAND, f), "category", "discount_band",
                                       "margin_pct", "الهامش % حسب الفئة والشريحة", "الهامش بالمئة"),
                        width="stretch")
    with right:
        st.plotly_chart(charts.heatmap(query(REGION_BAND, f), "region", "discount_band",
                                       "margin_pct", "الهامش % حسب المنطقة والشريحة", "الهامش بالمئة"),
                        width="stretch")

    st.warning(
        "**قراءة صحيحة للنتيجة:** هذا ارتباط قوي بين الخصم وضعف الهامش، وليس إثباتاً للسببية. "
        "البيانات رصدية، والخصم قد يكون نتيجة تفاوض على صفقات كبيرة. أي قرار بإلغاء خصم يحتاج تجربة "
        "مضبوطة لقياس أثرها على الطلب."
    )
