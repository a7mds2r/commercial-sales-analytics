# التحقق على Windows

نفّذ الأوامر من PowerShell بالترتيب. كل أمر له نتيجة متوقعة وطريقة تحقق.

كان المشروع مفكوكًا بالفعل في المجلد المذكور، ولم يظهر ملف ZIP يحتاج إلى فك.
الأوامر التالية تعمل من جذر المشروع.

## البيئة

```powershell
Set-Location -LiteralPath (Read-Host 'Project folder')
Get-Location
python --version
```

يظهر مسار المشروع وإصدار Python 3.11 أو أحدث.

```powershell
python -m venv .venv
if ($LASTEXITCODE -ne 0) { throw 'venv creation failed' }
Test-Path .\.venv\Scripts\python.exe
```

المتوقع `True`.

```powershell
. .\.venv\Scripts\Activate.ps1
Get-Command python | Select-Object Source
```

يجب أن يشير المسار إلى `.venv\Scripts\python.exe`.

```powershell
python -m pip install -r requirements.txt
if ($LASTEXITCODE -ne 0) { throw 'pip install failed' }
python -m pip check
```

المتوقع اكتمال التثبيت وظهور `No broken requirements found.`

## DuckDB والاختبارات

```powershell
python scripts/run_pipeline.py
if ($LASTEXITCODE -ne 0) { throw 'Pipeline failed' }
```

يعيد بناء قاعدة البيانات. تحقق من `passed=30, warning=5` ورسالة عدم وجود فشل.
المبيعات 2,297,200.86 والربح 286,397.02 والهامش 12.47٪.

```powershell
python -m pytest -q
if ($LASTEXITCODE -ne 0) { throw 'Tests failed' }
```

المتوقع `27 passed`.

```powershell
streamlit run dashboard/app.py
```

يظهر رابط محلي في الطرفية. افتحه وراجع الرئيسية وصفحات التحليل الست. أوقف الخادم باستخدام Ctrl+C.

للتحقق آليًا من تشغيل الصفحات السبع

```powershell
python scripts\verify_dashboard.py
if ($LASTEXITCODE -ne 0) { throw 'Dashboard verification failed' }
```

المتوقع سبعة أسطر تبدأ بـ `PASS` ثم `7 pages passed`. قد يظهر تحذير
`missing ScriptRunContext` عند تشغيل الاختبار خارج خادم Streamlit. الاختبار يشغّل
الصفحات عبر AppTest ويتحقق من غياب الاستثناءات ورسائل الخطأ.

## Power BI Desktop

افتح ملف PBIX المحفوظ بالأمر التالي.

```powershell
$desktop = 'C:\Program Files\Microsoft Power BI Desktop\bin\PBIDesktop.exe'
if (-not (Test-Path -LiteralPath $desktop)) { throw 'Power BI Desktop executable not found' }
$project = (Resolve-Path -LiteralPath '.\commercial-sales-analytics.pbix').Path
Start-Process -FilePath $desktop -ArgumentList ('"{0}"' -f $project)
```

المتوقع فتح التقرير في Desktop. إذا ظهرت رسالة خطأ، سجّل نصها قبل المتابعة.
راجع الصفحات الست. في صفحة Product Profitability يعرض صف Total في جدول التفاصيل
المبيعات 2,297,200.86 والربح 286,397.02 والهامش 12.47% دون فلاتر.
قد تختصر بطاقات Executive Overview القيم بوحدات M وK.

بعد تحديث صادرات CSV، استخدم Refresh ثم راجع الإجماليات واحفظ عبر Ctrl+S.
المصدر القابل للتحرير متاح في `powerbi/desktop/commercial-sales-analytics.pbip`.
صور الصفحات الفعلية محفوظة في `assets/powerbi_screenshots/`.

```powershell
Get-Item -LiteralPath '.\commercial-sales-analytics.pbix' | Select-Object FullName, Length
Get-ChildItem -LiteralPath '.\assets\powerbi_screenshots' -File | Select-Object Name, Length
```

تحقق من وجود ملف PBIX بحجم غير صفري وست صور. فتح PBIX في Desktop ضروري للتأكد من سلامته.
