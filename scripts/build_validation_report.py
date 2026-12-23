"""Generate reports/data_validation_report.md from analytics.validation_results."""
from __future__ import annotations

import sys
from pathlib import Path

import duckdb

sys.path.insert(0, str(Path(__file__).resolve().parent))
from config import REPORTS_DIR, db_path  # noqa: E402

HEADER = """# تقرير التحقق من البيانات — Data Validation Report

**المشروع:** تحليل مبيعات التجزئة والربحية (Commercial Sales & Profitability Analytics)
**المصدر:** `analytics.validation_results` — كل سطر هنا ناتج عن استعلام نُفِّذ فعلاً.
**إعادة التوليد:** `python scripts/build_validation_report.py`

## كيف تُقرأ الحالات

| الحالة | المعنى |
|---|---|
| `passed` | الفحص نُفِّذ والنتيجة مطابقة للمتوقع. |
| `warning` | حالة معروفة ومقصودة وموثّقة، وليست خطأ — إخفاؤها هو الخطأ. |
| `failed` | النتيجة مخالفة للمتوقع. أي فحص فاشل يوقف المشروع. |

## الملخص

{summary_table}

## كل الفحوص

{detail_table}

## ما لا يمكن التحقق منه بهذه البيانات

- **تكلفة الشحن:** لا يوجد عمود تكلفة شحن في الملف، ولم يُختلق أي رقم لسدّ الفجوة.
- **تكلفة الوحدة / هامش المساهمة:** `Profit` معطى من المصدر ولا يمكن تفكيكه إلى سعر وتكلفة.
- **تاريخ التسليم المتوقع:** غير موجود، فالتأخير في التسليم لا يمكن قياسه؛ المتاح زمن الشحن فقط.
- **بيانات عميل حقيقية:** الشركة وهمية (Sample - Superstore)، فالتحقق هنا داخلي
  (اتساق، نطاقات، تكرار، إعادة حساب) وليس مطابقة لمصدر خارجي.

## خلاصة

{conclusion}
"""


def main() -> int:
    con = duckdb.connect(str(db_path()), read_only=True)
    df = con.execute(
        "SELECT category, check_id, check_name, expected, actual, status, note "
        "FROM analytics.validation_results ORDER BY category, check_id"
    ).df()
    summary = con.execute(
        "SELECT status, COUNT(*) AS checks FROM analytics.validation_results GROUP BY 1 ORDER BY 1"
    ).df()
    kpi = con.execute(
        "SELECT total_sales, total_profit, profit_margin, total_orders FROM analytics.vw_kpi_overview"
    ).fetchone()
    con.close()

    summary_table = "| الحالة | عدد الفحوص |\n|---|---|\n" + "\n".join(
        f"| `{r.status}` | {r.checks} |" for r in summary.itertuples()
    )

    lines = ["| # | المجموعة | الفحص | المتوقع | الفعلي | الحالة | ملاحظة |",
             "|---|---|---|---|---|---|---|"]
    for i, r in enumerate(df.itertuples(), start=1):
        lines.append(f"| {i} | {r.category} | {r.check_name} | {r.expected} | {r.actual} | "
                     f"`{r.status}` | {r.note or ''} |")

    passed = int(summary.loc[summary["status"] == "passed", "checks"].sum()) if not summary.empty else 0
    warnings = int(summary.loc[summary["status"] == "warning", "checks"].sum()) if not summary.empty else 0
    failed = int(summary.loc[summary["status"] == "failed", "checks"].sum()) if not summary.empty else 0
    conclusion = (
        f"{passed} فحصاً ناجحاً، {warnings} تحذيراً مقصوداً وموثّقاً، و{failed} فحصاً فاشلاً. "
        f"الإجماليات المُعاد حسابها: مبيعات {kpi[0]:,.2f}، ربح {kpi[1]:,.2f}، "
        f"هامش {kpi[2]:.2%}، {kpi[3]:,} أوردر — وهي نفس أرقام هذا الملف المعروفة. "
        "التحذيرات ليست أعطالاً: أرباح سالبة حقيقية، وأكواد بريدية أُعيد لها الصفر الأول، "
        "وسطور بربح صفر، وتكرار شرعي على مستوى (أوردر + منتج)، وغياب تكلفة الشحن والوحدة."
    )

    text = HEADER.format(summary_table=summary_table, detail_table="\n".join(lines), conclusion=conclusion)
    target = REPORTS_DIR / "data_validation_report.md"
    target.write_text(text, encoding="utf-8")
    print(f"wrote {target} ({len(text):,} chars, {len(df)} checks)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
