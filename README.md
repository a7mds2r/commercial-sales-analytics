# Commercial Sales & Profitability Analytics

![Executive overview dashboard](assets/dashboard_screenshots/01_executive_overview.png)

An end-to-end, SQL-first data analyst portfolio project: from a raw retail order file to a validated
warehouse, eight executed notebooks, an interactive dashboard, a Power BI specification and a findings
report in which every number is traceable to a named SQL view.

> **ملخص بالعربي:** مشروع تحليل مبيعات كامل: التنظيف والتحويل في SQL على DuckDB، تحليل في Python،
> داشبورد Streamlit بصفحة رئيسية وست صفحات تحليل وفلاتر، وتقرير نتائج كل رقم فيه مرتبط بعرض SQL مسمّى. البيانات هي
> Sample - Superstore (شركة وهمية، 9,994 سطر، 5,009 أوردر، 2014–2017)، والتحليل حقيقي لكن البيانات
> ليست بيانات شركة حقيقية. لا يوجد في الملف تكلفة شحن ولا تكلفة وحدة، ولم يُختلق أي رقم لسدّ الفجوة.

---

## 1. Business problem

A retailer grows sales but not profit. Management needs to know where the money actually comes from
and where it leaks:

- Which categories, regions, products and customers are genuinely profitable?
- At what discount level does profit disappear, and does it differ by category?
- Does the seasonal peak also produce profit?
- What does shipping mode and delivery time do to margin — and what cannot be measured at all?

## 2. Dataset

Tableau's **Sample - Superstore** demo dataset (fictitious company, United States, 2014-2017):
9,994 order lines, 5,009 orders, 793 customers, 1,862 products. Public teaching data, not a real
company's records. Source URL, download date, SHA-256, publisher and licence status are documented in
[`data/raw/SOURCE.md`](data/raw/SOURCE.md). The raw file is never modified.

**Known limitation, stated everywhere it matters:** the file has no shipping-cost column and no unit
cost. `Profit` is given per line and cannot be decomposed. Shipping cost, contribution margin and
"delivery delay vs expected date" are therefore out of scope — not estimated, not invented.

## 3. Architecture

```
data/raw/sample_superstore.csv   (immutable)
        │  sql/01_create_database.sql        raw text table
        ▼
   sql/02_profile_raw_data.sql               profiling, 45 named checks
        ▼
   sql/03_clean_data.sql                     typing + rules R1-R10, 0 rows dropped
        ▼
   sql/04_transform_data.sql                 discount bands, margins, lag bands
        ▼
   sql/05_create_dimensions.sql              dim_date, dim_customer, dim_product,
        ▼                                    dim_geography, dim_shipping
   sql/06_create_fact_tables.sql             fact_sales (order-line grain)
        ▼
   sql/07_create_business_views.sql          24 reusable business views
        ▼
   sql/08_validation_queries.sql             35 checks -> analytics.validation_results
        ▼
   sql/09_business_analysis.sql              18 Q1-Q5 answer views (ans_*)
        │
        ├── notebooks/  8 executed notebooks (analysis + Arabic interpretation)
        ├── dashboard/  Streamlit + Plotly, 6 pages, 6 filters
        ├── data/exports/powerbi/  star-schema CSVs for Power BI Desktop
        └── reports/    findings, validation, data dictionary
```

## 4. Stack

DuckDB · SQL · Python (pandas, numpy, scipy, matplotlib, seaborn, plotly) · Jupyter · Streamlit ·
Power BI (PBIX, editable project source and exports). No Docker, no cloud, no orchestration — it runs on an 8 GB
Windows laptop in a few seconds.

## 5. Quick start (Windows PowerShell)

```powershell
python -m venv .venv
. .\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python scripts\run_pipeline.py
python -m pytest -q
streamlit run dashboard/app.py
```

Run these commands from the project root. The environment is ready when the prompt shows
`(.venv)` and pip completes without errors. The pipeline should print 30 passed, 5 warnings
and no failures. Pytest should print 27 passed. Streamlit prints its local URL and remains
running until Ctrl+C. The home page and six analysis pages can also be checked in the browser.

On macOS/Linux replace `.venv\Scripts\Activate.ps1` with `source .venv/bin/activate` and use `/`
in paths.

## 6. What is in each folder

| Path | Contents |
|---|---|
| `sql/` | 9 ordered scripts; SQL does all cleaning, modelling and business logic |
| `notebooks/` | 8 executed notebooks, each with the 10-section structure (question → conclusion) |
| `dashboard/` | `app.py`, six page modules, shared components and DB utilities |
| `reports/` | `business_findings_report.md` (Arabic), `data_validation_report.md` (generated), `data_dictionary.md` |
| `powerbi/` | Model and DAX documentation, report source in `desktop/`, and its generator |
| `tests/` | 27 pytest tests: data quality, metrics, transformations |
| `scripts/` | pipeline, exports, notebook build/execute, screenshot capture, validation report |
| `assets/dashboard_screenshots/` | one screenshot per dashboard page |

## 7. KPI definitions

| KPI | Formula | View |
|---|---|---|
| Total Sales / Profit | `SUM(sales)` / `SUM(profit)` | `vw_kpi_overview` |
| Profit Margin | `SUM(profit) / SUM(sales)` (aggregate ratio, never an average of ratios) | `vw_kpi_overview` |
| Total Orders / Customers | `COUNT(DISTINCT order_id)` / `COUNT(DISTINCT customer_id)` | `vw_kpi_overview` |
| Average Order Value | `SUM(sales) / COUNT(DISTINCT order_id)` | `vw_kpi_overview` |
| Average Discount | `SUM(sales*discount) / SUM(sales)` (sales-weighted) | `vw_kpi_overview` |
| Growth | `value / LAG(value) - 1`, NULL when the baseline is 0/missing | `vw_sales_by_month` |
| Ship duration | `AVG(ship_days)`, `median`, p90 | `vw_shipping_performance` |

Full field-level documentation: [`reports/data_dictionary.md`](reports/data_dictionary.md).

## 8. Dashboard

Six pages, one shared filter set (date range, region, category, sub-category, segment, ship mode)
applied inside SQL, so filters change the figures and not only the pictures. Every KPI is read from
`analytics.*`; the DuckDB file is opened read-only.

| Page | Screenshot |
|---|---|
| Executive overview | `assets/dashboard_screenshots/01_executive_overview.png` |
| Product profitability | `assets/dashboard_screenshots/02_product_profitability.png` |
| Discount analysis | `assets/dashboard_screenshots/03_discount_analysis.png` |
| Customer analytics | `assets/dashboard_screenshots/04_customer_analytics.png` |
| Seasonality | `assets/dashboard_screenshots/05_seasonality.png` |
| Shipping | `assets/dashboard_screenshots/06_shipping.png` |

#### Streamlit screenshots

![Streamlit executive overview](assets/dashboard_screenshots/01_executive_overview.png)

<details>
<summary>Home page</summary>

![Streamlit home](assets/dashboard_screenshots/00_home.png)
</details>

<details>
<summary>Product profitability</summary>

![Streamlit product profitability](assets/dashboard_screenshots/02_product_profitability.png)
</details>

<details>
<summary>Discount analysis</summary>

![Streamlit discount analysis](assets/dashboard_screenshots/03_discount_analysis.png)
</details>

<details>
<summary>Customer analytics</summary>

![Streamlit customer analytics](assets/dashboard_screenshots/04_customer_analytics.png)
</details>

<details>
<summary>Seasonality</summary>

![Streamlit seasonality](assets/dashboard_screenshots/05_seasonality.png)
</details>

<details>
<summary>Shipping</summary>

![Streamlit shipping](assets/dashboard_screenshots/06_shipping.png)
</details>

### Power BI

Open [commercial-sales-analytics.pbix](commercial-sales-analytics.pbix) in Power BI Desktop.
The [editable project](powerbi/desktop/commercial-sales-analytics.pbip) contains the model,
relationships, DAX measures and six report pages. The model imports local CSV exports from
`data/exports/powerbi/`. Its source paths are absolute. If the project moves, update the
Power Query source paths before refreshing.

Desktop refresh and rendering were verified. Unfiltered totals match the pipeline and
`kpi_reference.csv` to the displayed precision.

| KPI | Verified value |
|---|---:|
| Total Sales | 2,297,200.86 |
| Total Profit | 286,397.02 |
| Profit Margin | 12.47% |

#### Power BI page captures

![Executive Overview](assets/powerbi_screenshots/01_executive_overview.png)

<details>
<summary>Product Profitability</summary>

![Product Profitability](assets/powerbi_screenshots/02_product_profitability.png)
</details>

<details>
<summary>Discount Analysis</summary>

![Discount Analysis](assets/powerbi_screenshots/03_discount_analysis.png)
</details>

<details>
<summary>Customer Performance</summary>

![Customer Performance](assets/powerbi_screenshots/04_customer_performance.png)
</details>

<details>
<summary>Sales Trends</summary>

![Sales Trends](assets/powerbi_screenshots/05_sales_trends.png)
</details>

<details>
<summary>Shipping Performance</summary>

![Shipping Performance](assets/powerbi_screenshots/06_shipping_performance.png)
</details>

#### Streamlit and Power BI

Streamlit includes a home page and six analysis pages. It queries DuckDB views with SQL filters.
Power BI has six report pages and filters the imported CSV model with DAX and relationships.
Visual layouts and formatting differ. After changing the warehouse, re-export the CSVs and
refresh Power BI Desktop, then compare unfiltered totals with the pipeline output.
Copyable PowerShell commands and expected results are in
[Windows verification](reports/windows_verification.md).

## 9. Key findings (all from the validated layer)

- Margin is **12.47%** overall: 2,297,200.86 sales, 286,397.02 profit.
- **Furniture** runs at **2.5%** margin on 32.3% of sales; Tables (−17,725) and Bookcases (−3,473) lose money.
- **Discounts**: 52% of lines are discounted and carry a **−2.9%** aggregate margin, against **29.5%**
  undiscounted. **30%** is the first discount level with negative aggregate profit
  (Furniture at 30%, Technology at 40%, Office Supplies at 70%).
- Lines at **30%+ discount**: 1,393 lines, 362,770 sales, **−135,376** profit.
- **1,022 of 5,009 orders (20.4%)** lose money; total loss −139,934. Loss orders average a 42.6%
  discount vs 8.5% for profitable ones.
- **153 of 793 customers (19.3%)** generate 80% of profit; **155 customers** lose **−71,224**.
- **Seasonality**: November has the highest sales (352,461) at a 10.1% margin; February has the
  highest margin (17.2%) on the lowest sales.
- **Shipping is not a profitability lever here**: margins 12.1%-13.9% across modes, and the
  correlation between delivery lag and line margin is −0.012.

Correlation is not causation: the discount findings are documented as association, with the
statistical tests and their assumptions in notebook 04.

## 10. Testing and validation

- `sql/08_validation_queries.sql` → 35 checks in `analytics.validation_results`:
  **30 passed, 5 documented warnings, 0 failed**. The report is generated from that table.
- `pytest`: 27 tests covering row counts, domain rules, referential integrity, dimension grain,
  growth edge cases, and SQL-vs-pandas agreement on totals.
- `scripts/export_data.py` re-computes the totals in pandas from the exported CSV and fails if SQL
  and pandas disagree (they agree to the cent).

## 11. Reproducibility

Everything is a function of `data/raw/sample_superstore.csv` and `sql/`. `python scripts/run_pipeline.py`
deletes and rebuilds the database in about two seconds; no manual edits, no hidden steps. The
notebooks and the dashboard only read.

## 12. Limitations

1. Fictitious company, US only, four years: findings describe this dataset, not a market.
2. No shipping cost, no unit cost → no contribution margin, no shipping-cost analysis.
3. Observational data → associations, not causal effects.
4. Discount levels 32% and 45% have very small samples (27 and 11 lines).
5. December 2017 is incomplete and is flagged (`is_incomplete_month`), never silently included.
6. Power BI uses imported snapshots. Refresh and recheck totals after changing the warehouse.

## 13. Future work

- Add an experiment design for the discount cap (holdout group) so the causal question can be answered.
- Extend the model with returns and cost data if a version of the dataset with those fields is used.
- Add a scheduled refresh path (e.g. a small Python job that re-runs the pipeline nightly).
