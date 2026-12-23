# تقرير التحقق من البيانات — Data Validation Report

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

| الحالة | عدد الفحوص |
|---|---|
| `passed` | 30 |
| `warning` | 5 |

## كل الفحوص

| # | المجموعة | الفحص | المتوقع | الفعلي | الحالة | ملاحظة |
|---|---|---|---|---|---|---|
| 1 | completeness | No missing values in fact measures | 0 | 0 | `passed` |  |
| 2 | completeness | Every fact row is assigned a discount band | 0 | 0 | `passed` | Band rules cover 0-100% |
| 3 | completeness | dim_date covers every day between first and last order | 1 | 1 | `passed` | No gap in the calendar |
| 4 | data_quality | Product name is unique per product id | 0 | 0 | `passed` | A name change would show up here |
| 5 | data_quality | Order lines sharing order id + product id (possible duplicates) | info | 8 | `warning` | Investigated in the findings report: legitimate repeated lines, not deleted |
| 6 | data_quality | Postal codes normalised by left-padding | info | 449 | `warning` | Source lost leading zeros; geography keys only, money unaffected |
| 7 | data_quality | Rows with zero profit | info | 65 | `warning` | Valid business case (break-even lines), kept |
| 8 | data_quality | Missing shipping cost and unit cost in the source | unavailable | unavailable | `warning` | Not measurable from this dataset; no value was invented to fill the gap |
| 9 | domain | Order dates fall inside 2014-01-01 .. 2017-12-31 | 0 | 0 | `passed` |  |
| 10 | domain | Ship date is never before order date | 0 | 0 | `passed` |  |
| 11 | domain | Ship duration is between 0 and 30 days | 0 | 0 | `passed` | No negative or absurd transit times |
| 12 | domain | Quantity is a positive integer | 0 | 0 | `passed` |  |
| 13 | domain | Discount is inside the 0 .. 1 range | 0 | 0 | `passed` |  |
| 14 | domain | Sales are strictly positive | 0 | 0 | `passed` | No returns or credit lines exist in this dataset |
| 15 | domain | Profit may be negative (valid business case, not an error) | info | 1871 | `warning` | Negative-profit lines are kept; they are the subject of the analysis |
| 16 | financial | Total sales equals 2,297,200.86 | 2297200.86 | 2297200.86 | `passed` | Independent of the dashboard |
| 17 | financial | Total profit equals 286,397.02 | 286397.02 | 286397.02 | `passed` |  |
| 18 | financial | Total quantity equals 37,873 | 37873 | 37873 | `passed` |  |
| 19 | financial | Sum of category sales equals total sales | 2297200.86 | 2297200.86 | `passed` | Aggregation consistency |
| 20 | financial | Sum of monthly sales equals total sales | 2297200.86 | 2297200.86 | `passed` | Aggregation consistency |
| 21 | financial | Order-level profit equals line-level profit | 286397.02 | 286397.02 | `passed` | The two grains reconcile |
| 22 | financial | Profit margin in vw_kpi_overview equals profit / sales | 0.1246721724 | 0.1246721724 | `passed` | Aggregate ratio, not an average of ratios |
| 23 | referential | Every fact customer exists in dim_customer | 0 | 0 | `passed` |  |
| 24 | referential | Every fact product exists in dim_product | 0 | 0 | `passed` |  |
| 25 | referential | Every fact geography exists in dim_geography | 0 | 0 | `passed` |  |
| 26 | referential | Every fact order date exists in dim_date | 0 | 0 | `passed` |  |
| 27 | referential | Every fact ship mode exists in dim_shipping | 0 | 0 | `passed` |  |
| 28 | structural | Raw row count matches the documented dataset (9,994 order lines) | 9994 | 9994 | `passed` | Source: Tableau Sample - Superstore |
| 29 | structural | Clean table row count equals raw row count | 9994 | 9994 | `passed` | No row is dropped during cleaning |
| 30 | structural | Fact table row count equals clean table row count | 9994 | 9994 | `passed` | fact_sales grain = order line |
| 31 | structural | Order-line identifier is unique in the fact table | 9994 | 9994 | `passed` | order_line_id = source Row ID |
| 32 | structural | Distinct orders equals the documented 5,009 | 5009 | 5009 | `passed` | One order can contain several lines |
| 33 | structural | Distinct customers equals the documented 793 | 793 | 793 | `passed` |  |
| 34 | structural | Distinct products equals the documented 1,862 | 1862 | 1862 | `passed` |  |
| 35 | structural | No row failed the critical parsing / range checks | 0 | 0 | `passed` | Flagged rows would be kept but excluded from analytics |

## ما لا يمكن التحقق منه بهذه البيانات

- **تكلفة الشحن:** لا يوجد عمود تكلفة شحن في الملف، ولم يُختلق أي رقم لسدّ الفجوة.
- **تكلفة الوحدة / هامش المساهمة:** `Profit` معطى من المصدر ولا يمكن تفكيكه إلى سعر وتكلفة.
- **تاريخ التسليم المتوقع:** غير موجود، فالتأخير في التسليم لا يمكن قياسه؛ المتاح زمن الشحن فقط.
- **بيانات عميل حقيقية:** الشركة وهمية (Sample - Superstore)، فالتحقق هنا داخلي
  (اتساق، نطاقات، تكرار، إعادة حساب) وليس مطابقة لمصدر خارجي.

## خلاصة

30 فحصاً ناجحاً، 5 تحذيراً مقصوداً وموثّقاً، و0 فحصاً فاشلاً. الإجماليات المُعاد حسابها: مبيعات 2,297,200.86، ربح 286,397.02، هامش 12.47%، 5,009 أوردر — وهي نفس أرقام هذا الملف المعروفة. التحذيرات ليست أعطالاً: أرباح سالبة حقيقية، وأكواد بريدية أُعيد لها الصفر الأول، وسطور بربح صفر، وتكرار شرعي على مستوى (أوردر + منتج)، وغياب تكلفة الشحن والوحدة.
