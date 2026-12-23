"""Generate the eight analysis notebooks.

Why a generator: the notebooks share one preamble and one ten-section structure, and
keeping that in a script means every notebook stays consistent and reproducible. The
notebooks themselves contain the analysis and the Arabic interpretation; this script only
writes the scaffolding and the cells.

Usage:
    python scripts/build_notebooks.py        # write the .ipynb files
    python scripts/execute_notebooks.py      # then execute them in place
"""
from __future__ import annotations

import sys
from pathlib import Path

import nbformat as nbf

sys.path.insert(0, str(Path(__file__).resolve().parent))
from config import NOTEBOOK_DIR  # noqa: E402

PREAMBLE = """
import duckdb, pandas as pd, numpy as np, matplotlib.pyplot as plt, seaborn as sns
from pathlib import Path
from scipy import stats

pd.set_option('display.width', 150)
pd.set_option('display.max_columns', 40)
pd.set_option('display.float_format', lambda v: f'{v:,.4f}')
sns.set_theme(style='whitegrid', context='notebook')
plt.rcParams.update({'figure.dpi': 110, 'font.size': 9, 'axes.titlesize': 10})

ROOT = Path.cwd().parent if Path.cwd().name == 'notebooks' else Path.cwd()
DB = ROOT / 'database' / 'sales_analytics.duckdb'
con = duckdb.connect(str(DB), read_only=True)

def q(sql, params=None):
    \"\"\"Every figure in this notebook is read through this function: SQL only.\"\"\"
    return con.execute(sql, params).df() if params else con.execute(sql).df()

print('DuckDB', duckdb.__version__, '| database:', DB.name)
q('SELECT total_sales, total_profit, profit_margin, total_orders, total_customers FROM analytics.vw_kpi_overview')
"""


def notebook(cells: list[tuple[str, str]]) -> nbf.NotebookNode:
    nb = nbf.v4.new_notebook()
    nb.metadata.update(
        {
            "kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
            "language_info": {"name": "python"},
        }
    )
    for kind, src in cells:
        if kind == "md":
            nb.cells.append(nbf.v4.new_markdown_cell(src.strip("\n")))
        else:
            nb.cells.append(nbf.v4.new_code_cell(src.strip("\n")))
    return nb


# =============================================================================
# 01 — Data quality assessment
# =============================================================================
NB01 = [
    ("md", """
# 01 — تقييم جودة البيانات

**المشروع:** تحليل مبيعات التجزئة والربحية (Commercial Sales & Profitability Analytics)

---

## 1) السؤال التجاري
هل يمكن الاعتماد على هذه البيانات في قرار تجاري؟ أي رقم نبني عليه توصية لازم يكون مبني على بيانات
مفحوصة، وإحنا لازم نعرف بالظبط إيه اللي ناقص أو مشكوك فيه قبل ما نحسب أي هامش ربح.

## 2) الهدف التحليلي
فحص البيانات الخام سطر بسطر: الأنواع، القيم الناقصة، التكرار، تواريخ غير منطقية، خصومات خارج النطاق،
وتوزيع الأرباح السالبة — وتحديد أي مشكلة تم إصلاحها بقاعدة موثقة وأي مشكلة تُركت كما هي ولماذا.

## 3) مصدر البيانات والـ SQL المستخدم
- الملف الخام: `data/raw/sample_superstore.csv` (لم يُعدّل، بصمة SHA-256 في `data/raw/SOURCE.md`).
- الجداول: `raw.raw_superstore` (كل الأعمدة نص) و`staging.clean_sales`.
- الفحوص: `sql/02_profile_raw_data.sql` و`sql/03_clean_data.sql` و`sql/08_validation_queries.sql`.
- العرض المستخدم هنا: `staging.profile_summary`, `staging.transform_log`, `analytics.validation_results`.
"""),
    ("code", PREAMBLE),
    ("md", """
## 4) تجهيز البيانات
لا يوجد أي تعديل هنا: الخلية التالية تقرأ نتيجة الفحص المسجّلة في قاعدة البيانات، وهي نفس الأرقام
التي بُني عليها قرار التنظيف.
"""),
    ("code", """
profile = q('SELECT check_name, value FROM staging.profile_summary ORDER BY check_name')
profile
"""),
    ("md", """
## 5) التحليل

### 5.1 الصفوف والأعمدة والتكرار
"""),
    ("code", """
key_checks = ['total_rows','total_columns','distinct_order_lines','distinct_orders',
              'duplicate_row_id','duplicate_full_rows','duplicate_order_product_lines',
              'null_cells_total','empty_string_cells']
q(f'''SELECT check_name, value FROM staging.profile_summary
       WHERE check_name IN ({",".join("'" + c + "'" for c in key_checks)})''')
"""),
    ("code", """
# السطور المكرّرة على مستوى (رقم الأوردر + المنتج): هل هي تكرار حقيقي ولا بنود منفصلة؟
dup = q('''
SELECT order_id, product_id, COUNT(*) AS lines,
       COUNT(DISTINCT quantity) AS distinct_qty,
       COUNT(DISTINCT discount) AS distinct_discount,
       COUNT(DISTINCT sales)    AS distinct_sales
FROM analytics.fact_sales
GROUP BY order_id, product_id
HAVING COUNT(*) > 1
ORDER BY lines DESC
''')
print(f'عدد التركيبات (أوردر + منتج) المتكررة: {len(dup)}')
print(f'منها بنود بكميات مختلفة: {(dup.distinct_qty > 1).sum()}')
print(f'ومنها بنود بنفس الكمية والسعر والخصم تماماً: {((dup.distinct_qty == 1) & (dup.distinct_sales == 1) & (dup.distinct_discount == 1)).sum()}')
dup.head(10)
"""),
    ("md", """
**القراءة:** التكرار على مستوى (رقم الأوردر + المنتج) ليس خطأ بيانات. نفس المنتج بيتكرر في نفس الأوردر
بكميات أو أسعار أو خصومات مختلفة، وده سلوك طبيعي في أوردرات التجزئة. مفيش سطر واحد اتشال، ورقم السطر
الأصلي (`Row ID`) محفوظ في `fact_sales.order_line_id` عشان أي رقم يتراجع لأصله.

### 5.2 التواريخ والنطاقات
"""),
    ("code", """
q('''SELECT check_name, value FROM staging.profile_summary
     WHERE check_name IN ('order_date_min','order_date_max','ship_date_min','ship_date_max',
                          'unparseable_order_dates','unparseable_ship_dates','ship_before_order_rows',
                          'quantity_zero_or_negative','sales_zero_or_negative','discount_out_of_range',
                          'discount_above_50_pct','non_us_country_rows')
     ORDER BY check_name''')
"""),
    ("code", """
q('''SELECT year, COUNT(*) AS lines, COUNT(DISTINCT order_id) AS orders,
            MIN(order_date_key) AS first_day, MAX(order_date_key) AS last_day
     FROM analytics.vw_dashboard_fact GROUP BY year ORDER BY year''')
"""),
    ("md", """
### 5.3 القيم الناقصة
"""),
    ("code", """
q('''SELECT column_name, column_type, "null_percentage", "count"
     FROM staging.profile_columns
     ORDER BY "null_percentage" DESC, column_name''').head(21)
"""),
    ("md", """
**القراءة:** لا توجد قيمة ناقصة واحدة في الملف (٠ خلية فاضية). عشان كده لم يتم أي "تعبئة" أو تخمين:
لا يوجد ما يُملأ، وأي تعبئة كانت هتكون اختلاق.

### 5.4 الأرباح السالبة والخصومات
"""),
    ("code", """
neg = q('''SELECT
    COUNT(*) FILTER (WHERE profit < 0)                              AS loss_lines,
    COUNT(*) FILTER (WHERE profit = 0)                              AS zero_lines,
    COUNT(*) FILTER (WHERE profit < 0) * 1.0 / COUNT(*)             AS share_loss_lines,
    SUM(profit) FILTER (WHERE profit < 0)                           AS total_negative_profit,
    SUM(profit) FILTER (WHERE profit > 0)                           AS total_positive_profit
FROM analytics.fact_sales''')
neg
"""),
    ("code", """
q('''SELECT category,
            COUNT(*) FILTER (WHERE is_loss_line) AS loss_lines,
            COUNT(*) AS lines,
            COUNT(*) FILTER (WHERE is_loss_line) * 1.0 / COUNT(*) AS share_loss_lines
     FROM analytics.vw_dashboard_fact
     GROUP BY category ORDER BY share_loss_lines DESC''')
"""),
    ("code", """
q('SELECT discount, order_lines, profit, profit_margin, share_loss_lines FROM analytics.vw_discount_distribution')
"""),
    ("md", """
### 5.5 قيم شاذة (Outliers)
"""),
    ("code", """
nums = q('SELECT sales, quantity, discount, profit, ship_days FROM analytics.fact_sales')
rows = []
for col in nums.columns:
    s = nums[col]
    q1, q3 = s.quantile([0.25, 0.75])
    iqr = q3 - q1
    lo, hi = q1 - 1.5 * iqr, q3 + 1.5 * iqr
    rows.append({'column': col, 'min': s.min(), 'p1': s.quantile(.01), 'median': s.median(),
                 'p99': s.quantile(.99), 'max': s.max(),
                 'outliers_iqr': int(((s < lo) | (s > hi)).sum()),
                 'skew': float(stats.skew(s))})
pd.DataFrame(rows)
"""),
    ("code", """
# أعلى 5 قيم مبيعات وأقل 5 قيم ربح: هل هي أخطاء إدخال أم صفقات حقيقية؟
q('''SELECT order_id, product_name, category, quantity, discount, sales, profit
     FROM analytics.vw_dashboard_fact ORDER BY sales DESC LIMIT 5''')
"""),
    ("code", """
q('''SELECT order_id, product_name, category, quantity, discount, sales, profit
     FROM analytics.vw_dashboard_fact ORDER BY profit ASC LIMIT 5''')
"""),
    ("md", """
**القراءة:** القيم الكبيرة مبيعات عالية مع خصم عالي، والقيم السالبة ربح ناتجة عن خصومات ٥٠–٨٠٪.
دي صفقات حقيقية داخل البيانات، مش أخطاء إدخال، فلم يتم حذفها. الحذف كان هيخفي الظاهرة اللي المشروع كله
قائم عليها.

### 5.6 جدول الفحوص الرسمي
"""),
    ("code", """
q('''SELECT category, COUNT(*) AS checks,
            COUNT(*) FILTER (WHERE status='passed')  AS passed,
            COUNT(*) FILTER (WHERE status='warning') AS warnings,
            COUNT(*) FILTER (WHERE status='failed')  AS failed
     FROM analytics.validation_results GROUP BY category ORDER BY category''')
"""),
    ("code", """
q("SELECT check_id, check_name, expected, actual, status, note FROM analytics.validation_results ORDER BY check_id")
"""),
    ("md", """
### 5.7 سجل التحويلات (كل قاعدة موثقة)
"""),
    ("code", """
q('SELECT rule_id, rule_description, rows_affected, note FROM staging.transform_log ORDER BY rule_id')
"""),
    ("md", """
## 6) الرسوم البيانية
"""),
    ("code", """
fig, axes = plt.subplots(1, 3, figsize=(12, 3.2))
d = q('SELECT profit FROM analytics.fact_sales')
axes[0].hist(d['profit'].clip(-500, 500), bins=60, color='#4c72b0')
axes[0].set_title('توزيع الربح لكل سطر (مقطوع عند ±500)')
axes[0].set_xlabel('profit')

q('''SELECT discount, COUNT(*) AS lines FROM analytics.fact_sales GROUP BY discount ORDER BY discount''').pipe(
    lambda t: axes[1].bar(t['discount'].astype(str), t['lines'], color='#dd8452'))
axes[1].set_title('عدد السطور لكل مستوى خصم')
axes[1].tick_params(axis='x', rotation=60)
axes[1].set_xlabel('discount')

m = q('''SELECT EXTRACT(YEAR FROM order_date_key)::INT AS order_year, SUM(sales) AS sales
     FROM analytics.fact_sales GROUP BY 1 ORDER BY 1''')
axes[2].bar(m['order_year'].astype(str), m['sales'], color='#55a868')
axes[2].set_title('المبيعات لكل سنة')
axes[2].set_xlabel('year')
plt.tight_layout(); plt.show()
"""),
    ("md", """
## 7) التفسير
- الملف سليم بنيوياً: ٩٩٩٤ سطر، ٢١ عمود، صفر قيمة ناقصة، صفر تاريخ غير مقروء، صفر خصم خارج النطاق.
- ٤٤٩ كود بريدي (ZIP) فقد الصفر الأول في المصدر (مثال: 6824 بدل 06824 في Fairfield, CT). تم إصلاحه
  بقاعدة موثقة (إضافة أصفار على الشمال للأكواد الرقمية فقط)، وأصل القيمة محفوظ في `postal_code_source`.
  الأثر على المال: صفر. الأثر على تجميع الجغرافيا: منع تجميع خاطئ.
- ١٨٧١ سطر بربح سالب (١٨.٧٪ من السطور) و٦٥ سطر بربح صفر: قيم حقيقية مرتبطة بخصومات عالية، مش أخطاء.
- الخصومات مستويات منفصلة (٠٪، ١٠٪، ١٥٪، ٢٠٪، ٣٠٪، ٣٢٪، ٤٠٪، ٤٥٪، ٥٠٪، ٦٠٪، ٧٠٪، ٨٠٪)،
  فمفيش معنى لتقسيمها كأنها متغير متصل.
- القيم الشاذة في المبيعات والربح هي صفقات كبيرة بخصومات عالية، لا أخطاء إدخال.

## 8) الأثر التجاري
أي تحليل ربحية لازم يبدأ من هنا: البيانات صالحة للتحليل، لكن ثلاث حدود معروفة مسبقاً —
لا يوجد عمود تكلفة شحن، ولا تكلفة وحدة، والأرباح السالبة ليست خطأ. المشروع كله مبني على هذا الأساس.

## 9) الحدود
- لا يمكن قياس تكلفة الشحن أو تكلفة المنتج من هذا الملف، وأي رقم من هذا النوع سيكون مختلقاً.
- الفحوص تغطي البيانات الموجودة فقط؛ ما لا يوجد في الملف لا يمكن فحصه.
- ملف واحد، شركة وهمية، أمريكا فقط، ٢٠١٤–٢٠١٧: النتائج لا تُعمَّم على سوق حقيقي.

## 10) الخلاصة
البيانات نظيفة بدرجة كافية للتحليل، وكل مشكلة فيها معروفة ومُوثَّقة: ٣٠ فحص ناجح، ٥ تحذيرات مقصودة،
صفر فشل. التحليل في النوت بوكس التالية مبني على `analytics.*` بعد هذه الفحوص.
"""),
]

# =============================================================================
# 02 — Exploratory data analysis
# =============================================================================
NB02 = [
    ("md", """
# 02 — تحليل استكشافي للبيانات (EDA)

## 1) السؤال التجاري
إيه شكل النشاط التجاري في هذه البيانات قبل أي تحليل ربحية؟ أحجام الأوردرات، توزيع الخصومات،
التركيز الجغرافي، والفروق بين الفئات.

## 2) الهدف التحليلي
رسم صورة عامة: توزيعات المتغيرات الرقمية، الارتباطات، والتوزيع الفئوي — لتحديد أين يستحق التحليل
المتعمق أن يذهب.

## 3) مصدر البيانات والـ SQL
- `analytics.vw_dashboard_fact` (سطر لكل بند أوردر، منضم للأبعاد).
- `analytics.vw_kpi_overview` للمؤشرات الرئيسية.
- `analytics.vw_profit_by_category`, `vw_profit_by_region`, `vw_profit_by_subcategory`.
"""),
    ("code", PREAMBLE),
    ("md", """
## 4) تجهيز البيانات
لا تنظيف هنا: كل الأرقام تُقرأ من طبقة `analytics` المُتحقَّق منها في النوت بوك 01.
"""),
    ("code", """
kpi = q('SELECT * FROM analytics.vw_kpi_overview')
kpi.T.rename(columns={0: 'value'})
"""),
    ("md", """
## 5) التحليل
### 5.1 التوزيعات
"""),
    ("code", """
fig, axes = plt.subplots(2, 3, figsize=(13, 6))
d = q('SELECT sales, profit, quantity, discount, ship_days, line_profit_margin FROM analytics.fact_sales')

axes[0,0].hist(np.log1p(d['sales']), bins=50, color='#4c72b0')
axes[0,0].set_title('log(1+Sales) لكل سطر')
axes[0,1].hist(d['profit'].clip(-400, 400), bins=60, color='#c44e52')
axes[0,1].set_title('Profit لكل سطر (مقطوع عند ±400)')
axes[0,2].bar(*np.unique(d['quantity'], return_counts=True), color='#55a868')
axes[0,2].set_title('الكمية لكل سطر')
axes[1,0].bar(*np.unique(d['discount'], return_counts=True), color='#dd8452')
axes[1,0].set_title('الخصم لكل سطر'); axes[1,0].tick_params(axis='x', rotation=60)
axes[1,1].bar(*np.unique(d['ship_days'], return_counts=True), color='#8172b3')
axes[1,1].set_title('مدة الشحن بالأيام')
axes[1,2].hist(d['line_profit_margin'].clip(-1, 1), bins=60, color='#937860')
axes[1,2].set_title('هامش الربح لكل سطر (مقطوع عند ±1)')
plt.tight_layout(); plt.show()
"""),
    ("code", """
desc = d.describe(percentiles=[.01, .25, .5, .75, .95, .99]).T
desc['skew'] = [float(stats.skew(d[c])) for c in d.columns]
desc['kurtosis'] = [float(stats.kurtosis(d[c])) for c in d.columns]
desc
"""),
    ("md", """
**القراءة:** التوزيعات شديدة الالتواء لليمين (skew عالي في المبيعات والربح). ده متوقع في بيانات التجزئة:
عدد قليل من الصفقات الكبيرة بيسحب المتوسط لفوق. عشان كده المتوسطات المالية هنا بتتحسب على مستوى
الإجمالي (SUM/SUM) مش كمتوسط لنسب السطور.

### 5.2 الارتباطات
"""),
    ("code", """
corr = d.corr(numeric_only=True)
fig, ax = plt.subplots(figsize=(6, 4.5))
sns.heatmap(corr, annot=True, fmt='.2f', cmap='RdBu_r', center=0, ax=ax, cbar_kws={'shrink': .8})
ax.set_title('مصفوفة ارتباط المتغيرات الرقمية (مستوى السطر)')
plt.tight_layout(); plt.show()
corr['profit'].sort_values()
"""),
    ("md", """
**القراءة:** أقوى ارتباط مع الربح هو الخصم (سالب)، ومعه هامش السطر. الارتباط وحده مش دليل سببية،
والنوت بوك 04 بيختبر العلاقة إحصائياً بدل ما يستنتج من رقم الارتباط.

### 5.3 التوزيع الفئوي
"""),
    ("code", """
cat = q('SELECT category, sales, profit, profit_margin, orders, share_loss_lines FROM analytics.vw_profit_by_category')
reg = q('SELECT region, sales, profit, profit_margin, orders, share_loss_lines FROM analytics.vw_profit_by_region')
seg = q('SELECT segment, customers, sales, profit, profit_margin FROM analytics.vw_segment_performance')
mode = q('SELECT ship_mode, orders, sales, profit, profit_margin FROM analytics.vw_shipping_performance')
display(cat); display(reg); display(seg); display(mode)
"""),
    ("code", """
fig, axes = plt.subplots(1, 4, figsize=(14, 3.2))
for ax, (df, key, val) in zip(axes, [(cat,'category','sales'), (cat,'category','profit'),
                                     (reg,'region','sales'), (reg,'region','profit')]):
    colors = ['#c44e52' if v < 0 else '#4c72b0' for v in df[val]]
    ax.bar(df[key], df[val], color=colors)
    ax.set_title(f'{val} حسب {key}')
    ax.tick_params(axis='x', rotation=30)
plt.tight_layout(); plt.show()
"""),
    ("code", """
q('''SELECT sub_category, category, sales, profit, profit_margin
     FROM analytics.vw_profit_by_subcategory ORDER BY profit''')
"""),
    ("md", """
### 5.4 حجم النشاط عبر الزمن
"""),
    ("code", """
m = q('SELECT year_month, sales, profit, orders, is_incomplete_month FROM analytics.vw_sales_by_month ORDER BY year_month')
fig, ax = plt.subplots(figsize=(12, 3.4))
ax.plot(m['year_month'], m['sales'], marker='o', ms=3, label='sales')
ax.plot(m['year_month'], m['profit'] * 10, marker='s', ms=3, label='profit × 10')
ax.set_xticks(range(0, len(m), 3)); ax.set_xticklabels(m['year_month'][::3], rotation=45, ha='right')
ax.set_title('المبيعات والربح شهرياً (الربح مضروب في 10 للمقارنة على نفس المقياس)')
ax.legend(); plt.tight_layout(); plt.show()
print('شهور غير مكتملة في البيانات:', int(m['is_incomplete_month'].sum()))
"""),
    ("md", """
## 6) الرسوم البيانية
الرسوم أعلاه: توزيعات، ارتباطات، مقارنات فئوية، وسلاسل زمنية — كلها من طبقة `analytics`.

## 7) التفسير
- حجم النشاط ٢.٣ مليون دولار مبيعات و٢٨٦ ألف دولار ربح على ٤ سنوات، بهامش إجمالي ١٢.٥٪.
- ٥٢٪ من السطور عليها خصم، ومتوسط الخصم المرجّح بالمبيعات ١٤٪.
- Office Supplies هي أكبر عدد سطور (٦٠٢٦)، وTechnology أعلى ربح، وFurniture هي الأضعف ربحية رغم
  إنها ثاني أكبر فئة مبيعات.
- الغرب أقوى منطقة ربحاً، والوسط الأضعف بوضوح.

## 8) الأثر التجاري
الفروق بين الفئات والمناطق مش فروق شكلية: Furniture بـ٢.٥٪ هامش والوسط بـ٧.٩٪ يستهلكان جزءاً كبيراً من
ربح الشركة. التحليل لازم ينزل مستوى الفئة الفرعية والمنتج والعميل، وده اللي بيحصل في 03 و05.

## 9) الحدود
- المتوسطات مضللة في توزيعات ملتوية؛ الاعتماد هنا على الإجماليات والنسب المجمّعة.
- الشهر الأخير في البيانات غير مكتمل (حتى ٣٠ ديسمبر)، فأي مقارنة شهرية معه محدودة.
- لا يوجد عمود تكلفة، فالربح معطى جاهز ولا يمكن تفكيكه.

## 10) الخلاصة
الصورة العامة: نشاط نامٍ بمبيعات متزايدة، لكن الهامش لا يتحسن بنفس النسبة، والسبب الأول المطروح للفحص
هو الخصومات — وهو موضوع النوت بوك 04.
"""),
]

# =============================================================================
# 03 — Sales and profitability
# =============================================================================
NB03 = [
    ("md", """
# 03 — تحليل المبيعات والربحية

## 1) السؤال التجاري
هل الإيراد العالي معناه ربح عالي؟ وإيه الفئات والمناطق والمنتجات اللي بتولّد أرباح حقيقية، وإيه اللي
بيبيع كتير ويربح قليل؟

## 2) الهدف التحليلي
تفكيك الربح على مستوى الفئة والفئة الفرعية والمنطقة والمنتج، وبناء مقارنة صريحة بين ترتيب المنتجات
بالمبيعات وترتيبها بالربح.

## 3) مصدر البيانات والـ SQL
`analytics.vw_profit_by_category`, `vw_profit_by_subcategory`, `vw_profit_by_region`,
`vw_profit_by_state`, `vw_product_performance`, `vw_high_sales_low_margin_products`,
`ans_q1_revenue_profit_quadrants`, `ans_q1_worst_products`.
"""),
    ("code", PREAMBLE),
    ("md", "## 4) تجهيز البيانات\nكل الأرقام من عروض `analytics`؛ لا حساب مكرر في Pandas."),
    ("code", """
cat = q('SELECT * FROM analytics.vw_profit_by_category')
sub = q('SELECT * FROM analytics.vw_profit_by_subcategory')
reg = q('SELECT * FROM analytics.vw_profit_by_region')
cat
"""),
    ("md", "## 5) التحليل\n### 5.1 الفئات والمناطق"),
    ("code", """
fig, axes = plt.subplots(1, 3, figsize=(14, 3.6))
axes[0].bar(cat['category'], cat['profit'], color=['#55a868','#4c72b0','#c44e52'])
axes[0].set_title('الربح حسب الفئة')
axes[0].tick_params(axis='x', rotation=15)
axes[1].bar(cat['category'], cat['profit_margin'] * 100, color=['#55a868','#4c72b0','#c44e52'])
axes[1].set_title('هامش الربح حسب الفئة (%)'); axes[1].tick_params(axis='x', rotation=15)
axes[2].bar(reg['region'], reg['profit_margin'] * 100, color='#4c72b0')
axes[2].set_title('هامش الربح حسب المنطقة (%)')
plt.tight_layout(); plt.show()
"""),
    ("code", """
sub_sorted = sub.sort_values('profit')
colors = ['#c44e52' if v < 0 else '#4c72b0' for v in sub_sorted['profit']]
fig, ax = plt.subplots(figsize=(11, 4.2))
ax.barh(sub_sorted['sub_category'], sub_sorted['profit'], color=colors)
ax.set_title('الربح حسب الفئة الفرعية (الأحمر = خسارة)')
ax.set_xlabel('profit'); plt.tight_layout(); plt.show()
sub_sorted[['sub_category','category','sales','profit','profit_margin','avg_discount_weighted']]
"""),
    ("md", """
### 5.2 المنتجات: الإيراد مقابل الربح
"""),
    ("code", """
prod = q('''SELECT product_name, category, sales, profit, profit_margin, sales_rank, profit_rank, rank_gap
            FROM analytics.vw_product_performance''')
fig, ax = plt.subplots(figsize=(8, 5))
for c, color in zip(prod['category'].unique(), ['#4c72b0','#55a868','#c44e52']):
    s = prod[prod['category'] == c]
    ax.scatter(s['sales'], s['profit'], s=12, alpha=.6, label=c, color=color)
ax.set_xscale('log'); ax.axhline(0, color='k', lw=.8)
ax.set_xlabel('Sales (log scale)'); ax.set_ylabel('Profit')
ax.set_title('كل نقطة منتج: المبيعات مقابل الربح'); ax.legend()
plt.tight_layout(); plt.show()
q('SELECT * FROM analytics.ans_q1_revenue_profit_quadrants')
"""),
    ("code", """
# منحنى باريتو للأرباح على مستوى المنتج: كام منتج بيعمل 80% من الربح؟
p = q('''SELECT product_name, profit FROM analytics.vw_product_performance ORDER BY profit DESC''')
p['cum_share'] = p['profit'].cumsum() / p['profit'].sum()
p['share_products'] = (np.arange(len(p)) + 1) / len(p)
n80 = int((p['cum_share'] < 0.80).sum() + 1)
fig, ax = plt.subplots(figsize=(7, 3.6))
ax.plot(p['share_products'] * 100, p['cum_share'] * 100, color='#4c72b0')
ax.axhline(80, ls='--', color='gray'); ax.axvline(n80 / len(p) * 100, ls='--', color='gray')
ax.set_xlabel('% من المنتجات (مرتبة بالربح تنازلياً)'); ax.set_ylabel('% تراكمي من الربح')
ax.set_title(f'باريتو المنتجات: {n80} منتج ({n80/len(p):.1%}) يصنعون 80% من الربح')
plt.tight_layout(); plt.show()
"""),
    ("code", """
print('أسوأ 10 منتجات:')
display(q('SELECT product_name, category, sales, profit, profit_margin, avg_discount_weighted FROM analytics.ans_q1_worst_products LIMIT 10'))
print('منتجات بمبيعات عالية وهامش ضعيف:')
display(q('SELECT product_name, category, sales, profit, profit_margin FROM analytics.ans_q1_high_revenue_weak_margin LIMIT 10'))
"""),
    ("code", """
# اختبار إحصائي: هل الفروق بين الفئات في هامش السطر معنوية؟
groups = [g['line_profit_margin'].dropna().values for _, g in
          q('SELECT category, line_profit_margin FROM analytics.vw_dashboard_fact').groupby('category')]
kw = stats.kruskal(*groups)
print(f'Kruskal-Wallis على هامش السطر بين الفئات الثلاث: H={kw.statistic:.1f}, p={kw.pvalue:.3e}')
print('أحجام العينات:', [len(g) for g in groups])
"""),
    ("md", """
## 6) الرسوم البيانية
الرسوم أعلاه: أعمدة الفئات والمناطق، الفئات الفرعية مرتبة، سحابة منتجات (إيراد لوغاريتمي مقابل ربح)،
ومنحنى باريتو.

## 7) التفسير
- Technology: ٨٣٦ ألف مبيعات، ١٤٥ ألف ربح، هامش ١٧.٤٪ — أعلى فئة ربحاً.
- Office Supplies: ٧١٩ ألف مبيعات، ١٢٢ ألف ربح، هامش ١٧.٠٪ — كفاءة عالية على عدد سطور كبير.
- Furniture: ٧٤٢ ألف مبيعات (ثاني أكبر) لكن ١٨.٥ ألف ربح فقط، هامش ٢.٥٪ — الفئة اللي بتاكل الربح.
- على مستوى الفئة الفرعية: Tables −17,725 وBookcases −3,473 وSupplies −1,189 خسائر صريحة،
  بينما Copiers +55,618 وPaper +34,054 وPhones +44,516 هي المحركات.
- على مستوى المنطقة: West ١٤.٩٪، East ١٣.٥٪، South ١١.٩٪، Central ٧.٩٪.
- ربع المنتجات الأعلى إيراداً (٦١١ منتج) يولّد ١.٥٨ مليون مبيعات مقابل ٤٩.٩ ألف ربح فقط (هامش ٣.٢٪)،
  بينما ٣٢٠ منتج بإيراد أقل من المتوسط وعائد مرتفع تولّد ٢١٠ آلاف ربح بهامش ٣٤٪.
- ٢٩٩ منتج من ١٨٦٢ (١٦٪) خاسرون، بإجمالي −76,721.

## 8) الأثر التجاري
الإيراد مش مؤشر كفاءة. أي تقييم أداء للمنتجات لازم يكون بالربح وبالهامش، وإلا هنكرّر نفس مشكلة
Furniture: نمو في المبيعات وتراجع في الربح. المنتجات الخاسرة (٢٩٩) قابلة للمراجعة فردياً، وأولها
Tables وBookcases.

## 9) الحدود
- لا تكلفة وحدة، فالربح معطى من المصدر ولا يمكن فحص كيف تكوّن.
- Kruskal-Wallis يختبر اختلاف التوزيعات لا حجم الأثر، ولذلك أُرفقت أحجام العينات.
- ترتيب المنتجات يتأثر بأسعار البيع وليس بالكميات فقط.

## 10) الخلاصة
الربح مركّز في Technology وOffice Supplies، والفئة الفرعية تحدد النتيجة أكثر من الفئة. المنتجات
عالية الإيراد منخفضة الهامش هي المساحة الأولى للمراجعة.
"""),
]

# =============================================================================
# 04 — Discount impact
# =============================================================================
NB04 = [
    ("md", """
# 04 — أثر الخصومات على الربحية

## 1) السؤال التجاري
إلى أي حد الخصومات بتضرب الهامش؟ عند أي مستوى خصم يتحول الربح المجمّع إلى خسارة؟ وهل الفئات
والمناطق مختلفة في حساسيتها للخصم؟

## 2) الهدف التحليلي
وصف منحنى الربح مقابل الخصم على المستويات الحقيقية في البيانات، تحديد نقطة التحول لكل فئة، واختبار
العلاقة إحصائياً — مع فصل صريح بين الارتباط والسببية.

## 3) مصدر البيانات والـ SQL
`analytics.vw_discount_distribution`, `vw_profit_by_discount_level`, `vw_discount_band_summary`,
`vw_discount_by_category`, `vw_discount_by_region`, `ans_q2_discount_curve`,
`ans_q2_breakeven_by_category`, `ans_q2_discounted_vs_undiscounted`, `ans_q2_band_by_category`,
`analytics.discount_bands` (تعريف الشرائح وحدودها).
"""),
    ("code", PREAMBLE),
    ("md", "## 4) تجهيز البيانات\nمستويات الخصم تُقرأ كما هي من البيانات؛ لا إعادة تصنيف ولا قصّ للقيم."),
    ("code", """
q('SELECT * FROM analytics.discount_bands ORDER BY lower_bound')
"""),
    ("md", "## 5) التحليل\n### 5.1 منحنى الخصم على المستويات الحقيقية"),
    ("code", """
curve = q('SELECT * FROM analytics.ans_q2_discount_curve')
curve[['discount','order_lines','share_of_lines','sales','profit','profit_margin','share_loss_lines']]
"""),
    ("code", """
fig, axes = plt.subplots(1, 3, figsize=(14, 3.6))
axes[0].bar(curve['discount'].astype(str), curve['order_lines'], color='#4c72b0')
axes[0].set_title('عدد السطور لكل مستوى خصم'); axes[0].tick_params(axis='x', rotation=60)
axes[0].set_xlabel('discount')

axes[1].plot(curve['discount'] * 100, curve['profit_margin'] * 100, marker='o', color='#c44e52')
axes[1].axhline(0, color='k', lw=.8)
axes[1].set_title('هامش الربح المجمّع لكل مستوى خصم (%)')
axes[1].set_xlabel('discount %')

axes[2].bar(curve['discount'].astype(str), curve['share_loss_lines'] * 100, color='#dd8452')
axes[2].set_title('نسبة السطور الخاسرة لكل مستوى خصم (%)')
axes[2].tick_params(axis='x', rotation=60); axes[2].set_xlabel('discount')
plt.tight_layout(); plt.show()
"""),
    ("md", "### 5.2 الشرائح (Bands) ونقطة التحول لكل فئة"),
    ("code", """
q('''SELECT band_key, band_label, order_lines, orders, sales, profit, profit_margin,
            loss_lines, share_loss_lines, sales_share
     FROM analytics.vw_discount_band_summary ORDER BY lower_bound''')
"""),
    ("code", """
q('SELECT * FROM analytics.ans_q2_breakeven_by_category')
"""),
    ("code", """
piv = q('SELECT category, discount_band, profit_margin, order_lines FROM analytics.vw_discount_by_category')
order = ['none','low','medium','high','very_high','extreme']
mat = piv.pivot(index='category', columns='discount_band', values='profit_margin').reindex(columns=order)
counts = piv.pivot(index='category', columns='discount_band', values='order_lines').reindex(columns=order)
fig, ax = plt.subplots(figsize=(8, 3.2))
sns.heatmap(mat * 100, annot=True, fmt='.1f', cmap='RdYlGn', center=0, ax=ax,
            cbar_kws={'label': 'هامش الربح %'})
ax.set_title('هامش الربح % حسب الفئة وشريحة الخصم')
ax.set_xlabel('discount band'); ax.set_ylabel('')
plt.tight_layout(); plt.show()
counts
"""),
    ("md", "### 5.3 خصم مقابل لا خصم (على مستويي السطر والأوردر)"),
    ("code", """
q('SELECT * FROM analytics.ans_q2_discounted_vs_undiscounted')
"""),
    ("code", """
lines = q('SELECT discount, line_profit_margin, sales, profit FROM analytics.fact_sales')
orders = q('SELECT avg_discount_weighted, profit, sales, profit_margin FROM analytics.vw_order_summary')

rho, p_rho = stats.spearmanr(lines['discount'], lines['line_profit_margin'])
print(f'Spearman (خصم السطر vs هامش السطر): rho={rho:.3f}, p={p_rho:.3e}, n={len(lines):,}')

disc = orders.loc[orders['avg_discount_weighted'] > 0, 'profit_margin']
nod  = orders.loc[orders['avg_discount_weighted'] == 0, 'profit_margin']
u, p_u = stats.mannwhitneyu(disc, nod, alternative='less')
print(f'Mann-Whitney (هامش الأوردر: مخصوم < غير مخصوم): U={u:,.0f}, p={p_u:.3e}, n_disc={len(disc):,}, n_nod={len(nod):,}')

rng = np.random.default_rng(42)
diffs = []
for _ in range(2000):
    a = rng.choice(nod.values, len(nod), replace=True)
    b = rng.choice(disc.values, len(disc), replace=True)
    diffs.append(a.mean() - b.mean())
lo, hi = np.percentile(diffs, [2.5, 97.5])
print(f'فرق الهامش (غير مخصوم − مخصوم) = {nod.mean() - disc.mean():.4f}')
print(f'فاصل ثقة 95% بالبوتستراب: [{lo:.4f}, {hi:.4f}]  (2000 عينة)')
"""),
    ("code", """
alt = q('''
WITH alt_bands AS (
    SELECT *,
        CASE WHEN discount = 0 THEN 'A: 0%'
             WHEN discount < 0.20 THEN 'B: (0,20%)'
             WHEN discount < 0.40 THEN 'C: [20%,40%)'
             ELSE 'D: 40%+' END AS alt_band
    FROM analytics.fact_sales
)
SELECT alt_band, COUNT(*) AS lines, SUM(sales) AS sales, SUM(profit) AS profit,
       SUM(profit)/SUM(sales) AS profit_margin
FROM alt_bands GROUP BY alt_band ORDER BY alt_band''')
alt
"""),
    ("md", """
## 6) الرسوم البيانية
منحنى الهامش مقابل مستوى الخصم، نسبة السطور الخاسرة لكل مستوى، خريطة حرارية للفئة × الشريحة،
وجدول بديل للشرائح لاختبار حساسية التقسيم.

## 7) التفسير
- ٤٨٪ من السطور بدون خصم وبهامش ٢٩.٥٪؛ ٥٢٪ عليها خصم وبهامش −2.9٪ على مستوى السطر.
- الخصم ١٠٪ لسه مربح (١٦.٦٪)، و٢٠٪ مربح مجمّعاً (١١.٨٪)، و٣٠٪ أول مستوى يصبح فيه الربح المجمّع سالباً
  (−10.0٪)، ثم يسوء بسرعة: ٤٠٪ (−19.8٪)، ٥٠٪ (−34.8٪)، ٧٠٪ (−98.7٪)، ٨٠٪ (−180٪).
- نقطة التحول مختلفة بالفئة: Furniture عند ٣٠٪، Technology عند ٤٠٪، Office Supplies عند ٧٠٪.
- السطور بخصم ٣٠٪ أو أكثر: ١٣٩٣ سطر، ٣٦٣ ألف مبيعات، و−135,376 ربح.
- سبيرمان: ارتباط سالب قوي بين الخصم وهامش السطر (rho = −0.65، p ≈ 0)، وارتباط بيرسون على نفس الزوج −0.86.
- مان-ويتني: هامش الأوردرات المخصومة أقل بوضوح إحصائياً، وفاصل الثقة بالبوتستراب لا يشمل الصفر.
- إعادة التقسيم بطريقة مختلفة (B/C/D) تعطي نفس الترتيب، فالنتيجة ليست حساسة لحدود الشرائح.

## 8) الأثر التجاري
الخصم فوق ٣٠٪ هو المنطقة اللي بيتحول فيها النشاط من ربح إلى خسارة، والفئات ليست متساوية: خصم ٣٠٪
على Furniture خسارة مؤكدة، ونفس الخصم على Technology لسه مقبول. القرار العملي: سقف خصم لكل فئة،
ومراجعة الأوردرات اللي على ٤٠٪+ قبل الموافقة.

## 9) الحدود
- **لا سببية:** البيانات رصدية، والخصم قد يكون نتيجة تفاوض على صفقات كبيرة وليس سبباً مستقلاً.
- مستويات ٣٢٪ و٤٥٪ عليها ٢٧ و١١ سطر فقط؛ أي رقم منها غير موثوق إحصائياً.
- لا تكلفة وحدة ولا تكلفة شحن، فنقطة التحول هي نقطة تحول في الربح المعطى من المصدر.

## 10) الخلاصة
الخصم هو المتغير الأقوى ارتباطاً بالربحية، والعتبة العملية هي ٣٠٪ إجمالاً (٢٠–٣٠٪ بحسب الفئة).
التوصية في النوت بوك 08 مبنية على هذا الرقم، وبتحديد صريح لكونه ارتباطاً موثقاً لا سبباً مُثبتاً.
"""),
]
# =============================================================================
# 05 — Customer segmentation
# =============================================================================
NB05 = [
    ("md", """
# 05 — ربحية العملاء وتقسيمهم

## 1) السؤال التجاري
مين العملاء اللي بيعملون الربح فعلاً؟ كام عميل بيمثل ٨٠٪ من الربح؟ ومين العملاء اللي بيخسّروا،
وهل الشرائح الثلاث (Consumer / Corporate / Home Office) مختلفة فعلاً؟

## 2) الهدف التحليلي
تحليل RFM لبناء تقسيم قابل للتنفيذ، حساب تركيز الربح (باريتو)، وتحديد العملاء الخاسرين وحجمهم،
مع تحليل أجيال (cohorts) لمعرفة الاحتفاظ.

## 3) مصدر البيانات والـ SQL
`analytics.vw_customer_profitability` (مستوى العميل), `vw_segment_performance`,
`ans_q4_pareto`, `ans_q4_loss_customers`, `ans_q4_worst_customers`, `vw_order_summary`.
"""),
    ("code", PREAMBLE),
    ("md", "## 4) تجهيز البيانات\nRFM يُحسب من `vw_order_summary` على مستوى العميل؛ الربح والمبيعات من العرض المُتحقَّق منه."),
    ("code", """
cust = q('SELECT * FROM analytics.vw_customer_profitability')
print(f'عدد العملاء: {len(cust):,}')
cust.head()
"""),
    ("md", "## 5) التحليل\n### 5.1 RFM"),
    ("code", """
orders = q('SELECT customer_id, order_date, sales, profit FROM analytics.vw_order_summary')
snapshot = orders['order_date'].max()
rfm = orders.groupby('customer_id').agg(
    recency=('order_date', lambda s: (snapshot - s.max()).days),
    frequency=('order_date', 'nunique'),
    monetary=('sales', 'sum'),
    profit=('profit', 'sum'),
).reset_index()

rfm['R'] = pd.qcut(rfm['recency'], 5, labels=[5,4,3,2,1]).astype(int)
rfm['F'] = pd.qcut(rfm['frequency'].rank(method='first'), 5, labels=[1,2,3,4,5]).astype(int)
rfm['M'] = pd.qcut(rfm['monetary'], 5, labels=[1,2,3,4,5]).astype(int)
rfm['RFM_score'] = rfm['R'] + rfm['F'] + rfm['M']

def segment(row):
    if row['R'] >= 4 and row['F'] >= 4 and row['M'] >= 4: return 'Champions'
    if row['R'] >= 3 and row['F'] >= 3:                    return 'Loyal'
    if row['R'] >= 4 and row['F'] <= 2:                    return 'New / promising'
    if row['R'] <= 2 and row['F'] >= 4:                    return 'At risk (was valuable)'
    if row['R'] <= 2 and row['F'] <= 2:                    return 'Hibernating'
    return 'Needs attention'

rfm['segment'] = rfm.apply(segment, axis=1)
seg = (rfm.groupby('segment')
          .agg(customers=('customer_id','count'), sales=('monetary','sum'), profit=('profit','sum'),
               avg_recency=('recency','mean'), avg_orders=('frequency','mean'))
          .assign(profit_margin=lambda d: d['profit']/d['sales'])
          .sort_values('profit', ascending=False))
seg['share_customers'] = seg['customers']/seg['customers'].sum()
seg['share_profit'] = seg['profit']/seg['profit'].sum()
seg
"""),
    ("code", """
fig, axes = plt.subplots(1, 2, figsize=(12, 3.8))
axes[0].scatter(rfm['recency'], rfm['monetary'], s=8, alpha=.5, c=rfm['RFM_score'], cmap='viridis')
axes[0].set_xlabel('Recency (أيام من آخر أوردر)'); axes[0].set_ylabel('Monetary (مبيعات)')
axes[0].set_title('RFM: الحداثة مقابل القيمة (اللون = مجموع الدرجات)')
axes[1].bar(seg.index, seg['share_profit'] * 100, color='#4c72b0')
axes[1].set_title('مساهمة كل شريحة في الربح (%)'); axes[1].tick_params(axis='x', rotation=25)
plt.tight_layout(); plt.show()
"""),
    ("md", "### 5.2 تركيز الربح (باريتو) والعملاء الخاسرون"),
    ("code", """
q('SELECT * FROM analytics.ans_q4_pareto')
"""),
    ("code", """
c = cust.sort_values('profit', ascending=False).reset_index(drop=True)
c['cum_share'] = c['profit'].cumsum() / c['profit'].sum()
c['share_customers'] = (np.arange(len(c)) + 1) / len(c)
n80 = int((c['cum_share'] < 0.80).sum() + 1)
fig, ax = plt.subplots(figsize=(7, 3.6))
ax.plot(c['share_customers'] * 100, c['cum_share'] * 100, color='#4c72b0')
ax.axhline(80, ls='--', color='gray'); ax.axvline(n80 / len(c) * 100, ls='--', color='gray')
ax.set_xlabel('% من العملاء (مرتبين بالربح)'); ax.set_ylabel('% تراكمي من الربح')
ax.set_title(f'{n80} عميل ({n80/len(c):.1%}) يصنعون 80% من الربح')
plt.tight_layout(); plt.show()
"""),
    ("code", """
q('SELECT * FROM analytics.ans_q4_loss_customers')
"""),
    ("code", """
q('SELECT customer_name, segment, orders, sales, profit, profit_margin, avg_discount_weighted FROM analytics.ans_q4_worst_customers LIMIT 10')
"""),
    ("md", "### 5.3 الشرائح التجارية والأجيال (Cohorts)"),
    ("code", """
q('SELECT * FROM analytics.vw_segment_performance')
"""),
    ("code", """
o = q('SELECT customer_id, order_date, sales FROM analytics.vw_order_summary')
o['cohort'] = o.groupby('customer_id')['order_date'].transform('min').dt.to_period('Q')
o['order_q'] = o['order_date'].dt.to_period('Q')
o['period'] = (o['order_q'] - o['cohort']).apply(lambda x: x.n)
cohort = o.groupby(['cohort', 'period'])['customer_id'].nunique().unstack(fill_value=0)
size = cohort[0]
retention = cohort.div(size, axis=0)
plt.figure(figsize=(9, 3.6))
sns.heatmap((retention.iloc[:, :8] * 100).astype(float), annot=True, fmt='.0f', cmap='Blues',
            cbar_kws={'label': '% من عملاء الجيل'})
plt.title('الاحتفاظ بالعملاء حسب جيل أول أوردر (%)')
plt.xlabel('عدد الأرباع منذ أول أوردر'); plt.ylabel('جيل أول أوردر')
plt.tight_layout(); plt.show()
retention.iloc[:, :5].round(3)
"""),
    ("code", """
g = [grp['profit'].values for _, grp in cust.groupby('segment')]
kw = stats.kruskal(*g)
print(f'Kruskal-Wallis على ربح العميل بين الشرائح: H={kw.statistic:.2f}, p={kw.pvalue:.3f}')
print({k: f'{v:,.0f}' for k, v in cust.groupby('segment')['profit'].median().items()})
"""),
    ("md", """
## 6) الرسوم البيانية
خريطة RFM، مساهمة الشرائح في الربح، منحنى باريتو للعملاء، ومصفوفة الاحتفاظ بالأجيال.

## 7) التفسير
- ١٥٣ عميل من ٧٩٣ (١٩.٣٪) بيعملون ٨٠٪ من الربح: التركيز عالٍ جداً.
- ١٥٥ عميل (١٩.٥٪) بربح إجمالي سالب: −71,224 على مبيعات 391,950.
- الشرائح الثلاث متقاربة في الهامش (Consumer ١١.٥٪، Corporate ١٣.٠٪، Home Office ١٤.٠٪)، والفرق
  الأساسي في الحجم: Consumer ٤٠٩ عميل و١.١٦ مليون مبيعات.
- اختبار كروسكال-واليس على ربح العميل بين الشرائح الثلاث: p = 0.45، أي **لا فرق معنوي** في ربحية العميل
  (الوسيط 221 / 248 / 226 دولاراً). الفرق بين الشرائح في الحجم لا في الكفاءة، فلا يوجد مبرر لخطة
  تستهدف شريحة بعينها بافتراض أنها أربح.
- جدول الاحتفاظ يوضح أن نسبة كبيرة من العملاء لا تعود بعد الربع الأول؛ الأرقام الفعلية في المخرجات.

## 8) الأثر التجاري
الشركة لا تحتاج "زيادة عدد العملاء" بقدر ما تحتاج (١) حماية الـ١٥٣ عميل اللي بيصنعوا الربح،
(٢) مراجعة الـ١٥٥ عميل الخاسرين — خاصة اللي بياخدوا خصومات عالية، و(٣) خطة إعادة تنشيط للأجيال
القديمة اللي وقفت.

## 9) الحدود
- RFM تقسيم وصفي، مش نموذج تنبؤي؛ حدود الدرجات (quintiles) قرار تحليلي موثق هنا.
- لم أستخدم k-means: مع ٧٩٣ عميلاً وثلاثة متغيرات، التقسيم بالقواعد أوضح وأسهل شرحاً لصاحب القرار،
  وإضافة نموذج كانت ستزيد التعقيد دون إضافة قابلة للتحقق.
- لا يوجد تاريخ آخر نشاط غير الأوردرات، فالـ recency مبني على تاريخ آخر أوردر فقط.
- الأجيال محدودة بأربع سنوات، والربع الأخير غير مكتمل بطبيعته.

## 10) الخلاصة
الربح مركّز في شريحة صغيرة من العملاء، وخُمس العملاء خاسرون. أي قرار تسعير أو خصم يجب أن يُقرأ
على مستوى العميل، لا على مستوى متوسط السوق.
"""),
]
# =============================================================================
# 06 — Seasonality
# =============================================================================
NB06 = [
    ("md", """
# 06 — الموسمية والاتجاهات

## 1) السؤال التجاري
إمتى بتبيع الشركة أكثر، وإمتى تربح أكثر؟ وهل المبيعات والربح بيتحركوا في نفس الاتجاه، ولا فيه شهور
مبيعاتها عالية وربحها ضعيف؟

## 2) الهدف التحليلي
قياس الموسمية على مستوى الشهر والربع، حساب مؤشر موسمي لكل شهر، وتحديد الشهور اللي فيها تناقض بين
المبيعات والربحية.

## 3) مصدر البيانات والـ SQL
`analytics.vw_sales_by_month`, `vw_sales_by_quarter`, `vw_sales_by_year`, `vw_seasonality_month`,
`ans_q3_calendar_month`, `ans_q3_quarter_pattern`, `ans_q3_high_sales_weak_margin_months`.
"""),
    ("code", PREAMBLE),
    ("md", "## 4) تجهيز البيانات\nالشهر الأخير (ديسمبر ٢٠١٧) غير مكتمل ويُعلَّم صراحة في العرض؛ لا يُحذف ولا يُعدَّل."),
    ("code", """
m = q('SELECT * FROM analytics.vw_sales_by_month ORDER BY year_month')
print('شهور غير مكتملة:', int(m['is_incomplete_month'].sum()))
m[['year_month','sales','profit','profit_margin','orders','sales_growth_mom','sales_growth_yoy','is_incomplete_month']].tail(8)
"""),
    ("md", "## 5) التحليل\n### 5.1 السلسلة الشهرية والاتجاه"),
    ("code", """
fig, axes = plt.subplots(2, 1, figsize=(12, 6), sharex=True)
x = np.arange(len(m))
axes[0].plot(x, m['sales'], marker='o', ms=3, color='#4c72b0', label='sales')
axes[0].plot(x, m['sales'].rolling(12).mean(), color='#c44e52', lw=1.6, label='متوسط متحرك 12 شهر')
axes[0].set_title('المبيعات الشهرية والاتجاه'); axes[0].legend()
axes[1].plot(x, m['profit'], marker='o', ms=3, color='#55a868', label='profit')
axes[1].plot(x, m['profit'].rolling(12).mean(), color='#c44e52', lw=1.6, label='متوسط متحرك 12 شهر')
axes[1].set_title('الربح الشهري والاتجاه'); axes[1].legend()
axes[1].set_xticks(range(0, len(m), 3)); axes[1].set_xticklabels(m['year_month'][::3], rotation=45, ha='right')
plt.tight_layout(); plt.show()
"""),
    ("code", """
q('SELECT * FROM analytics.vw_sales_by_year')
"""),
    ("code", """
q('SELECT * FROM analytics.vw_sales_by_quarter')
"""),
    ("md", "### 5.2 المؤشر الموسمي لكل شهر"),
    ("code", """
s = q('SELECT * FROM analytics.ans_q3_calendar_month')
s['seasonal_index'] = s['sales_all_years'] / s['sales_all_years'].mean()
fig, ax = plt.subplots(figsize=(9, 3.4))
ax.bar(s['month_name'], s['seasonal_index'], color='#4c72b0')
ax.axhline(1, color='k', lw=.8)
ax.set_title('المؤشر الموسمي للمبيعات (1.0 = متوسط السنة)')
ax.tick_params(axis='x', rotation=40)
plt.tight_layout(); plt.show()
s[['month','month_name','sales_all_years','profit_all_years','profit_margin_all_years',
   'sales_rank','profit_rank','margin_rank','seasonal_index','coefficient_of_variation']]
"""),
    ("code", """
per_year = q('SELECT year, month, SUM(sales) AS sales FROM analytics.vw_dashboard_fact GROUP BY year, month')
groups = [g['sales'].values for _, g in per_year.groupby('month')]
f, p = stats.f_oneway(*groups)
print(f'ANOVA على مبيعات الشهر بين الأشهر (4 سنوات × 12 شهر): F={f:.2f}, p={p:.3f}')
print('عدد المشاهدات لكل شهر:', [len(g) for g in groups])

sales = m['sales'].values
acf = {lag: float(np.corrcoef(sales[:-lag], sales[lag:])[0,1]) for lag in range(1, 13)}
pd.Series(acf, name='autocorrelation')
"""),
    ("md", "### 5.3 شهور بمبيعات عالية وربح ضعيف"),
    ("code", """
q('SELECT * FROM analytics.ans_q3_high_sales_weak_margin_months LIMIT 10')
"""),
    ("code", """
heat = m.pivot_table(index=m['year'], columns=m['month'], values='profit_margin')
fig, ax = plt.subplots(figsize=(10, 3.2))
sns.heatmap(heat * 100, annot=True, fmt='.0f', cmap='RdYlGn', center=heat.values.mean()*100, ax=ax,
            cbar_kws={'label': 'هامش الربح %'})
ax.set_title('هامش الربح % حسب السنة والشهر'); ax.set_xlabel('month'); ax.set_ylabel('year')
plt.tight_layout(); plt.show()
"""),
    ("md", """
## 6) الرسوم البيانية
السلسلة الشهرية مع اتجاه، المبيعات والربح لكل سنة وربع، المؤشر الموسمي، وخريطة حرارية للهامش
حسب السنة والشهر.

## 7) التفسير
- الاتجاه صاعد: المبيعات ٤٨٤ ألف (٢٠١٤) ← ٧٣٣ ألف (٢٠١٧)، والربح ٤٩.٥ ألف ← ٩٣.٤ ألف.
- الموسم واضح: نوفمبر أعلى شهر مبيعات (٣٥٢ ألف) ثم ديسمبر (٣٢٥ ألف) وسبتمبر (٣٠٨ ألف)،
  وفبراير أقل شهر (٥٩.٨ ألف).
- الربح لا يتبع المبيعات: ديسمبر أعلى شهر ربحاً (٤٣.٤ ألف) لكن نوفمبر — أعلى مبيعات — ربحه ٣٥.٥ ألف
  بهامش ١٠.١٪ فقط. فبراير أقل مبيعات لكنه أعلى هامش (١٧.٢٪)، وأبريل أدنى هامش (٨.٤٪).
- الربع الرابع هو الأقوى مبيعاً وربحاً (٨٧٨ ألف مبيعات، هامش ١٢.٦٪).
- الشهور اللي مبيعاتها في الثلث الأعلى وهامشها في الثلث الأدنى: 2017-11، 2017-12، 2014-09،
  2016-11، 2015-12 — ذروة الموسم ليست ذروة كفاءة.

## 8) الأثر التجاري
خطة الربع الرابع لازم تكون خطة ربح لا خطة مبيعات: الحجم موجود، لكن الهامش بينزل. مراجعة الخصومات
في نوفمبر وديسمبر تحديداً قد تكون أعلى أثر من أي مبادرة بيع جديدة.

## 9) الحدود
- ٤ سنوات فقط (٤٨ شهراً) — عدد قليل لحكم موسمي قوي، والشهر الأخير غير مكتمل.
- لا توجد بيانات أسعار أو تكاليف تفسر سبب انخفاض الهامش في الذروة؛ التفسير المرجّح (الخصومات)
  مدعوم من النوت بوك 04 لكنه ليس مُثبتاً هنا.
- لا توجد مقارنة بقطاع أو منافسين، فالموسمية وصفية لهذه الشركة الوهمية فقط.

## 10) الخلاصة
النشاط موسمي بوضوح في الربع الرابع، لكن الموسم يجيب مبيعات لا هامشاً. الربط بين الموسمية والخصومات
هو مفتاح أي تحسين في الربحية.
"""),
]
# =============================================================================
# 07 — Shipping performance
# =============================================================================
NB07 = [
    ("md", """
# 07 — أداء الشحن

## 1) السؤال التجاري
هل وضع الشحن ومدة التوصيل لهم علاقة بالربحية؟ وهل الشحن السريع أكفأ؟ وإيه اللي **لا** يمكن قياسه
من هذه البيانات؟

## 2) الهدف التحليلي
تحليل الربح والهامش حسب وضع الشحن ومدة الشحن، ومقارنة المناطق، واختبار العلاقة بين مدة التوصيل
والهامش — مع توضيح صريح أن الملف لا يحتوي تكلفة شحن.

## 3) مصدر البيانات والـ SQL
`analytics.vw_shipping_performance`, `vw_shipping_lag_distribution`, `vw_shipping_by_region`,
`ans_q5_ship_mode`, `ans_q5_lag_band`, `ans_q5_lag_margin_correlation`, `dim_shipping`.
"""),
    ("code", PREAMBLE),
    ("md", """
## 4) تجهيز البيانات
مدة الشحن محسوبة في SQL كفرق بين تاريخ الأوردر وتاريخ الشحن (`ship_days`). لا يوجد تاريخ تسليم
متوقع ولا تكلفة شحن في المصدر، ولم يُختلق أي منهما.
"""),
    ("code", """
q('SELECT * FROM analytics.dim_shipping ORDER BY service_rank')
"""),
    ("md", "## 5) التحليل\n### 5.1 أوضاع الشحن"),
    ("code", """
sm = q('SELECT * FROM analytics.ans_q5_ship_mode')
sm
"""),
    ("code", """
fig, axes = plt.subplots(1, 3, figsize=(13, 3.4))
axes[0].bar(sm['ship_mode'], sm['sales'], color='#4c72b0'); axes[0].set_title('المبيعات حسب وضع الشحن')
axes[1].bar(sm['ship_mode'], sm['profit_margin'] * 100, color='#55a868'); axes[1].set_title('هامش الربح %')
axes[2].bar(sm['ship_mode'], sm['avg_ship_days'], color='#dd8452'); axes[2].set_title('متوسط مدة الشحن (يوم)')
for ax in axes: ax.tick_params(axis='x', rotation=25)
plt.tight_layout(); plt.show()
"""),
    ("md", "### 5.2 مدة الشحن مقابل الهامش"),
    ("code", """
lag = q('SELECT * FROM analytics.ans_q5_lag_band')
lag
"""),
    ("code", """
dist = q('SELECT ship_days, order_lines, profit_margin FROM analytics.vw_shipping_lag_distribution')
fig, ax = plt.subplots(figsize=(8, 3.2))
ax.bar(dist['ship_days'], dist['order_lines'], color='#4c72b0')
ax2 = ax.twinx(); ax2.plot(dist['ship_days'], dist['profit_margin'] * 100, color='#c44e52', marker='o')
ax2.set_ylabel('هامش الربح %', color='#c44e52')
ax.set_xlabel('مدة الشحن بالأيام'); ax.set_ylabel('عدد السطور')
ax.set_title('توزيع مدة الشحن (أعمدة) والهامش (خط)')
plt.tight_layout(); plt.show()
"""),
    ("code", """
q('SELECT * FROM analytics.ans_q5_lag_margin_correlation')
"""),
    ("code", """
f = q('SELECT ship_mode, line_profit_margin, ship_days FROM analytics.fact_sales')
groups = [g['line_profit_margin'].dropna().values for _, g in f.groupby('ship_mode')]
kw = stats.kruskal(*groups)
print(f'Kruskal-Wallis على هامش السطر بين أوضاع الشحن: H={kw.statistic:.2f}, p={kw.pvalue:.4f}')
rho, p = stats.spearmanr(f['ship_days'], f['line_profit_margin'])
print(f'Spearman (مدة الشحن vs هامش السطر): rho={rho:.4f}, p={p:.3f}, n={len(f):,}')
"""),
    ("md", "### 5.3 الشحن حسب المنطقة"),
    ("code", """
rm = q('SELECT * FROM analytics.vw_shipping_by_region')
heat = rm.pivot(index='region', columns='ship_mode', values='profit_margin')
fig, ax = plt.subplots(figsize=(8, 3))
sns.heatmap(heat * 100, annot=True, fmt='.1f', cmap='RdYlGn', center=0, ax=ax,
            cbar_kws={'label': 'هامش الربح %'})
ax.set_title('هامش الربح % حسب المنطقة ووضع الشحن')
plt.tight_layout(); plt.show()
rm.sort_values(['region','profit_margin'])
"""),
    ("md", """
## 6) الرسوم البيانية
أعمدة الأوضاع، توزيع مدة الشحن مع الهامش، وخريطة حرارية للمنطقة × الوضع.

## 7) التفسير
- الفروق بين أوضاع الشحن في الهامش ضيقة: First Class ١٣.٩٪، Second Class ١٢.٥٪، Same Day ١٢.٤٪،
  Standard Class ١٢.١٪. أي قرار "غيّر وضع الشحن" لن يحرّك الهامش كثيراً.
- مدة الشحن من ٠ إلى ٧ أيام فقط، والهامش في كل شريحة بين ١١.٥٪ و١٤.٤٪ — بلا نمط واضح.
- الارتباط بين مدة الشحن وهامش السطر ≈ −0.012 (لا علاقة تقريباً).
- Same Day له أعلى نسبة سطور خاسرة (١٨.٠٪) لكنه أصغر الأوضاع حجماً (٢٦٤ أوردر).

## 8) الأثر التجاري
الشحن ليس رافعة ربحية في هذه البيانات. الأولوية تبقى للخصومات والمزيج المنتجي. تحسين الشحن هنا
قصة خدمة عملاء لا قصة هامش — ولا يمكن تقييم تكلفته لأنها غير موجودة.

## 9) الحدود
- **لا تكلفة شحن ولا تكلفة وحدة في الملف.** كل ما سبق يقيس العلاقة بين وضع الشحن/المدة والربح المعطى،
  ولا يقيس أثر تكلفة الشحن على الربح. أي رقم من نوع "تكلفة الشحن" هنا سيكون مختلقاً.
- لا يوجد تاريخ تسليم متوقع، فتأخير التسليم لا يمكن قياسه؛ المتاح هو زمن الشحن فقط.
- مدة الشحن محسوبة بالتقويم (أيام)، لا بأيام عمل، فتشمل عطلات نهاية الأسبوع.

## 10) الخلاصة
وضع الشحن ومدة التوصيل ليسا محركي ربحية في هذه البيانات، ويُقال ذلك صراحةً بدل اختلاق تحليل تكلفة
غير موجود.
"""),
]

# =============================================================================
# 08 — Business recommendations
# =============================================================================
NB08 = [
    ("md", """
# 08 — النتائج والتوصيات التجارية

## 1) السؤال التجاري
إيه اللي المفروض الإدارة تعمله الأسبوع الجاي بناءً على الأرقام دي، وإزاي تقيس إنه نجح؟

## 2) الهدف التحليلي
تجميع النتائج المُتحقَّق منها في جدول واحد، وترتيب التوصيات بالأثر المتوقع مقابل الجهد، مع تحديد
مؤشر قياس لكل توصية — بدون اختراع أرقام أو وعود.

## 3) مصدر البيانات والـ SQL
كل الأرقام تُقرأ من عروض `analytics`، والمصدر مذكور في عمود `source_view` في جدول الملخص أدناه.
"""),
    ("code", PREAMBLE),
    ("md", "## 4) تجهيز البيانات\nجدول ملخص واحد، كل سطر فيه رقم من عرض محدد، عشان أي توصية تتراجع."),
    ("code", """
summary = q('''
WITH k AS (SELECT * FROM analytics.vw_kpi_overview),
c AS (SELECT * FROM analytics.vw_profit_by_category),
p AS (SELECT * FROM analytics.ans_q4_pareto),
l AS (SELECT * FROM analytics.ans_q4_loss_customers),
o AS (SELECT COUNT(*) FILTER (WHERE is_loss_order) AS loss_orders, COUNT(*) AS orders,
             SUM(profit) FILTER (WHERE is_loss_order) AS loss_orders_profit
      FROM analytics.vw_order_summary),
h AS (SELECT COUNT(*) AS lines, SUM(sales) AS sales, SUM(profit) AS profit
      FROM analytics.fact_sales WHERE discount >= 0.30)
SELECT 'إجمالي المبيعات' AS metric, printf('%.2f', k.total_sales) AS value,
       'analytics.vw_kpi_overview' AS source_view FROM k
UNION ALL SELECT 'إجمالي الربح', printf('%.2f', k.total_profit), 'analytics.vw_kpi_overview' FROM k
UNION ALL SELECT 'هامش الربح', printf('%.2f%%', k.profit_margin*100), 'analytics.vw_kpi_overview' FROM k
UNION ALL SELECT 'هامش Furniture', printf('%.2f%%', c.profit_margin*100), 'analytics.vw_profit_by_category' FROM c WHERE category='Furniture'
UNION ALL SELECT 'هامش Technology', printf('%.2f%%', c.profit_margin*100), 'analytics.vw_profit_by_category' FROM c WHERE category='Technology'
UNION ALL SELECT 'سطور بخصم 30%+', printf('%d', h.lines), 'analytics.fact_sales (discount>=0.30)' FROM h
UNION ALL SELECT 'ربح سطور بخصم 30%+', printf('%.2f', h.profit), 'analytics.fact_sales (discount>=0.30)' FROM h
UNION ALL SELECT 'أوردرات خاسرة', printf('%d من %d', o.loss_orders, o.orders), 'analytics.vw_order_summary' FROM o
UNION ALL SELECT 'ربح الأوردرات الخاسرة', printf('%.2f', o.loss_orders_profit), 'analytics.vw_order_summary' FROM o
UNION ALL SELECT 'عملاء يمثلون 80% من الربح', printf('%d من 793', p.customers_for_80pct_profit), 'analytics.ans_q4_pareto' FROM p
UNION ALL SELECT 'عملاء خاسرون', printf('%d (%.1f%%)', l.loss_customers, l.share_loss_customers*100), 'analytics.ans_q4_loss_customers' FROM l
UNION ALL SELECT 'خسارة العملاء الخاسرين', printf('%.2f', l.loss_customers_profit), 'analytics.ans_q4_loss_customers' FROM l
''')
summary
"""),
    ("md", "## 5) التحليل\n### 5.1 حساب سيناريو (Arithmetic Scenario) — ليس توقعاً"),
    ("code", """
tot = q('SELECT SUM(profit) AS profit FROM analytics.fact_sales').iloc[0,0]
bad = q('SELECT SUM(profit) AS profit, COUNT(*) AS lines FROM analytics.fact_sales WHERE discount >= 0.30').iloc[0]
uplift = -bad['profit']
print(f'الربح الحالي: {tot:,.0f}')
print(f'خسارة السطور بخصم 30%+: {bad["profit"]:,.0f} على {bad["lines"]:,} سطر')
print(f'لو ساهمت بصفر بدل الخسارة: {tot + uplift:,.0f}  (زيادة {uplift/tot:.1%})')
print()
print('تحذير: هذا حساب حسابي فقط. لو إلغاء الخصم قلّل الطلب، الجزء الأكبر من المبيعات قد يختفي،')
print('فالرقم ليس وعداً ولا توقعاً، وهو مذكور هنا لتقدير حجم المشكلة لا لقياس النتيجة المتوقعة.')
"""),
    ("md", "### 5.2 ترتيب التوصيات"),
    ("code", """
recs = pd.DataFrame([
 {'priority':1,'recommendation':'سقف خصم لكل فئة: 20% لـ Furniture، 30% لـ Technology، ومراجعة أي طلب فوقه',
  'evidence':'Furniture أول مستوى خصم سلبي عند 30% (−10.8%)، Technology عند 40%','metric':'هامش الفئة الفرعية والمنتج'},
 {'priority':2,'recommendation':'مراجعة 1,393 سطراً على خصم 30%+ قبل الموافقة (موافقة استثنائية)',
  'evidence':'خصم 30%+ = 363 ألف مبيعات و−135,376 ربح','metric':'ربح السطور بخصم 30%+'},
 {'priority':3,'recommendation':'إعادة تسعير/مراجعة مزيج Tables وBookcases وSupplies',
  'evidence':'−17,725 و−3,473 و−1,189 ربحاً؛ 299 منتجاً خاسراً بإجمالي −76,721','metric':'ربح الفئة الفرعية'},
 {'priority':4,'recommendation':'خطة حماية لأهم 153 عميلاً (19.3% يصنعون 80% من الربح)',
  'evidence':'تركيز عالٍ للربح في شريحة صغيرة','metric':'عدد العملاء المحتفظ بهم وربحهم'},
 {'priority':5,'recommendation':'مراجعة 155 عميلاً خاسراً: خصوماتهم وأحجام أوردراتهم',
  'evidence':'−71,224 ربحاً على 391,950 مبيعات','metric':'ربح العملاء الخاسرين'},
 {'priority':6,'recommendation':'خطة ربح للربع الرابع لا خطة مبيعات: مراجعة خصومات نوفمبر وديسمبر',
  'evidence':'نوفمبر أعلى مبيعات (352 ألف) بهامش 10.1% مقابل 17.2% في فبراير','metric':'هامش Q4'},
 {'priority':7,'recommendation':'لا تُبنى مبادرة ربحية على تغيير وضع الشحن في هذه البيانات',
  'evidence':'الهامش بين 12.1% و13.9% فقط، والارتباط بين المدة والهامش ≈ 0','metric':'هامش وضع الشحن'},
])
recs
"""),
    ("md", "### 5.3 لوحة القياس المقترحة"),
    ("code", """
tracking = pd.DataFrame([
 {'kpi':'هامش الربح الإجمالي','current':'12.47%','target_direction':'أعلى','source':'analytics.vw_kpi_overview'},
 {'kpi':'ربح السطور بخصم 30%+','current':'-135,376','target_direction':'نحو الصفر أو أعلى','source':'analytics.fact_sales'},
 {'kpi':'نسبة الأوردرات الخاسرة','current':'20.4%','target_direction':'أقل','source':'analytics.vw_order_summary'},
 {'kpi':'هامش Furniture','current':'2.49%','target_direction':'أعلى','source':'analytics.vw_profit_by_category'},
 {'kpi':'هامش Q4','current':'12.6%','target_direction':'أعلى من متوسط السنة','source':'analytics.ans_q3_quarter_pattern'},
 {'kpi':'ربح العملاء الخاسرين','current':'-71,224','target_direction':'نحو الصفر','source':'analytics.ans_q4_loss_customers'},
])
tracking
"""),
    ("md", """
## 6) الرسوم البيانية
لا رسوم جديدة هنا: كل رقم في هذا النوت بوك سبق رسمه أو جدولته في النوت بوكس 01–07، وهذا النوت بوك
يجمعها في قرار واحد.

## 7) التفسير
المشكلة ليست في الطلب: المبيعات نمت من ٤٨٤ ألف إلى ٧٣٣ ألف. المشكلة في جودة الربح: الهامش ثابت حول
١٢.٥٪، وخُمس الأوردرات خاسرة، والخصومات فوق ٣٠٪ تستهلك أكثر من ١٣٥ ألف دولار من الربح.

## 8) الأثر التجاري
ثلاث توصيات فقط تكفي للبدء: سقف خصم لكل فئة، مراجعة الأوردرات عالية الخصم، ومراجعة المنتجات
الخاسرة. كلها قابلة للقياس من نفس العروض المستخدمة هنا، بدون أي تغيير في النظام.

## 9) الحدود
- السيناريو الحسابي ليس توقعاً؛ الطلب قد يتغير مع الخصم ولا يمكن تقدير ذلك من بيانات رصدية.
- لا تكلفة وحدة أو شحن، فأي تحسين هامش يُقاس على الربح المعطى من المصدر.
- البيانات وهمية (شركة Superstore)، والتوصيات توضيح لمنهج التحليل لا نصيحة لشركة حقيقية.

## 10) الخلاصة
الربحية تُدار من ثلاث نقاط: سياسة الخصم، مزيج المنتجات، ومحفظة العملاء. كل رقم في هذه التوصيات
مُشتق من عرض SQL مسمّى، وقابل لإعادة الحساب من الملف الخام في أي وقت.
"""),
]

NOTEBOOKS = [
    ("01_data_quality_assessment", NB01),
    ("02_exploratory_data_analysis", NB02),
    ("03_sales_and_profitability_analysis", NB03),
    ("04_discount_impact_analysis", NB04),
    ("05_customer_segmentation_analysis", NB05),
    ("06_seasonality_analysis", NB06),
    ("07_shipping_performance_analysis", NB07),
    ("08_business_recommendations", NB08),
]

if __name__ == "__main__":
    NOTEBOOK_DIR.mkdir(parents=True, exist_ok=True)
    for name, cells in NOTEBOOKS:
        nb = notebook(cells)
        target = NOTEBOOK_DIR / f"{name}.ipynb"
        nbf.write(nb, target)
        print("wrote", target.name, len(nb.cells), "cells")
