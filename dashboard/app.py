"""Commercial Sales & Profitability — Streamlit dashboard.

Run from the project root:
    streamlit run dashboard/app.py

Design rules
------------
* Every number on screen comes from a SQL query against `analytics.*` (see utils/db.py).
  Nothing is hardcoded, so the dashboard cannot drift from the validated layer.
* All six pages share one filter set, applied inside the SQL WHERE clause, so a filter
  changes the figures themselves and not only the pictures.
* The database is opened read-only.
"""
from __future__ import annotations

import sys
from datetime import date
from pathlib import Path

import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parent))

from components.kpi import kpi_row  # noqa: E402
from utils.db import Filters, filter_options, kpi_overview, query, validation_summary  # noqa: E402
from pages import (  # noqa: E402
    page1_executive,
    page2_products,
    page3_discounts,
    page4_customers,
    page5_seasonality,
    page6_shipping,
)

# Navigation labels are Arabic only: mixing "1. Arabic | English" in one label makes the
# bidi algorithm move the number to the wrong end, which looks broken. The page order is the
# numbering, and each page prints its English title above its Arabic subtitle.
PAGES = {
    "الرئيسية": None,
    "نظرة عامة": page1_executive,
    "المنتجات والفئات": page2_products,
    "الخصومات": page3_discounts,
    "العملاء": page4_customers,
    "الموسمية": page5_seasonality,
    "الشحن": page6_shipping,
}

st.set_page_config(
    page_title="تحليل مبيعات التجزئة | Sales & Profitability",
    layout="wide",
    initial_sidebar_state="expanded",
)

# Right-to-left for Arabic text blocks only; numbers and charts stay LTR.
st.markdown(
    """
    <style>
      [data-testid="stMarkdownContainer"] { direction: rtl; text-align: right; }
      [data-testid="stMetricLabel"] { direction: rtl; text-align: right; }
      /* values stay left-to-right so a minus sign never jumps to the wrong side */
      [data-testid="stMetricValue"] { direction: ltr; text-align: right; font-size: 1.6rem; }
      /* technical identifiers are isolated so they cannot reorder the Arabic sentence */
      code, .mono { direction: ltr; unicode-bidi: isolate; }
      .block-container { padding-top: 1.6rem; }
      section[data-testid="stSidebar"] { min-width: 290px; }
    </style>
    """,
    unsafe_allow_html=True,
)


@st.cache_data(show_spinner=False)
def sub_categories_for(categories: tuple[str, ...]) -> list[str]:
    if not categories:
        return filter_options()["sub_categories"]
    placeholders = ", ".join(f"'{c}'" for c in categories)
    from utils.db import get_connection
    rows = get_connection().execute(
        f"SELECT DISTINCT sub_category FROM analytics.dim_product "
        f"WHERE category IN ({placeholders}) ORDER BY 1"
    ).fetchall()
    return [r[0] for r in rows]


def sidebar() -> Filters:
    options = filter_options()
    st.sidebar.markdown("### الفلاتر")

    default_start = options["min_date"]
    default_end = options["max_date"]
    picked = st.sidebar.date_input(
        "نطاق التاريخ",
        value=(default_start, default_end),
        min_value=default_start,
        max_value=default_end,
    )
    if isinstance(picked, tuple) and len(picked) == 2:
        start, end = picked
    else:  # the user picked a single day
        start = end = picked if not isinstance(picked, tuple) else picked[0]

    regions = st.sidebar.multiselect("المنطقة", options["regions"])
    categories = st.sidebar.multiselect("الفئة", options["categories"])
    subs = st.sidebar.multiselect("الفئة الفرعية", sub_categories_for(tuple(categories)))
    segments = st.sidebar.multiselect("شريحة العميل", options["segments"])
    modes = st.sidebar.multiselect("وضع الشحن", options["ship_modes"])

    if start > end:
        st.sidebar.error("تاريخ البداية بعد تاريخ النهاية. تم تبديلهما.")
        start, end = end, start

    st.sidebar.caption(
        "كل المؤشرات تُحسب من نفس الطبقة المُتحقَّق منها، ولا يوجد رقم مكتوب يدوياً. "
        "المصدر: `analytics.vw_dashboard_fact`"
    )

    with st.sidebar.expander("حالة التحقق من البيانات"):
        vs = validation_summary()
        for _, row in vs.iterrows():
            st.write(f"**{row['status']}**: {int(row['checks'])}")
        st.caption("التفاصيل الكاملة في reports/data_validation_report.md")

    return Filters(
        start=start,
        end=end,
        regions=tuple(regions),
        categories=tuple(categories),
        sub_categories=tuple(subs),
        segments=tuple(segments),
        ship_modes=tuple(modes),
    )


def home(f: Filters) -> None:
    st.title("تحليل مبيعات التجزئة والربحية")
    st.caption("Commercial Sales & Profitability Analytics")

    st.markdown(
        """
**الغرض التجاري:** الإجابة على أسئلة الإدارة عن الربحية الحقيقية بعد الخصومات: أي فئة وأي منطقة
وأي عميل وأي منتج يربح فعلاً، وأين يتحول الخصم إلى خسارة — بكل رقم قابل للتتبع إلى استعلام SQL.

**البيانات:** ملف Sample - Superstore (Tableau) — 9,994 سطر أوردر، 5,009 أوردر، 793 عميلاً،
2014–2017، شركة **وهمية** في أمريكا فقط. التحليل حقيقي، والبيانات توضيحية عامة.

**حدود معروفة:** لا يوجد عمود تكلفة شحن ولا تكلفة وحدة، فالربح معطى من المصدر ولا يُفكَّك،
وأي تحليل لتكلفة الشحن غير ممكن بهذه البيانات.
        """
    )

    k = kpi_overview().iloc[0]
    from utils.format import integer, money, pct

    kpi_row([
        ("إجمالي المبيعات", money(k["total_sales"]), "SUM(sales)"),
        ("إجمالي الربح", money(k["total_profit"]), "SUM(profit)"),
        ("هامش الربح", pct(k["profit_margin"]), "SUM(profit)/SUM(sales)"),
        ("الأوردرات", integer(k["total_orders"]), "COUNT(DISTINCT order_id)"),
    ])

    st.markdown("### الصفحات")
    st.markdown(
        """
**نظرة عامة**: المؤشرات الستة الرئيسية، اتجاه المبيعات والربح، أداء الفئات والمناطق.

**المنتجات والفئات**: الربح لكل فئة فرعية، الإيراد مقابل الربح، المنتجات الخاسرة.

**الخصومات**: الهامش عند كل مستوى خصم، نقطة التحول لكل فئة، حساسية المناطق.

**العملاء**: الشرائح، تركيز الربح (باريتو)، العملاء الخاسرون.

**الموسمية**: الشهور والأرباع، السنة على سنة، المؤشر الموسمي.

**الشحن**: الأوضاع ومدة التوصيل، وما لا يمكن قياسه.
        """
    )

    st.markdown("### عيّنة من النتائج (كل الأرقام من العروض المُتحقَّق منها)")
    high = query(
        "SELECT SUM(profit) AS profit FROM {{base}} "
        "WHERE discount > 0.20 AND discount <= 0.30", f
    )
    band_value = money(high.iloc[0]["profit"]) if not high.empty and high.iloc[0]["profit"] is not None else "—"
    kpi_row([
        ("ربح الشريحة المرتفعة", band_value, "SUM(profit) للسطور بخصم بين 21 و30 بالمئة داخل الفلاتر"),
        ("نسبة السطور الخاسرة", pct(k["share_loss_lines"]), "analytics.vw_kpi_overview.share_loss_lines"),
        ("متوسط الخصم المرجّح", pct(k["avg_discount_weighted"]), "SUM(sales*discount)/SUM(sales)"),
    ])


def main() -> None:
    f = sidebar()

    # Allow deep links such as ?page=3 for screenshots and sharing.
    default_page = list(PAGES)[0]
    param = st.query_params.get("page")
    if param:
        index = int(param) if str(param).isdigit() else 0
        default_page = list(PAGES)[index] if 0 <= index < len(PAGES) else default_page

    choice = st.sidebar.radio("الصفحة", list(PAGES), index=list(PAGES).index(default_page))
    st.sidebar.markdown("---")
    st.sidebar.caption(
        "المشروع: DuckDB + SQL + Python + Streamlit. "
        "إعادة البناء: `python scripts/run_pipeline.py`"
    )

    module = PAGES[choice]
    if module is None:
        home(f)
    else:
        module.render(f)


if __name__ == "__main__":
    main()
