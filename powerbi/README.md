# Power BI

Open `commercial-sales-analytics.pbix` from the project root in Power BI Desktop.
The editable source is `powerbi/desktop/commercial-sales-analytics.pbip`.

The report has six pages. It imports the CSV snapshots in `data/exports/powerbi/` and
uses the relationships in `data_model.md` and measures in `dax_measures.md`.
Power BI Desktop refresh and rendering were verified on Windows.
Unfiltered totals matched the pipeline at displayed precision.

| KPI | Verified value |
|---|---:|
| Total Sales | 2,297,200.86 |
| Total Profit | 286,397.02 |
| Profit Margin | 12.47% |

After updating the warehouse, export the CSVs again and refresh the report in Desktop.
The editable project uses absolute source paths. Update the Power Query paths if the
project is moved. Check the unfiltered totals against `kpi_reference.csv` after refresh.

Page captures are in `assets/powerbi_screenshots/`. Windows verification commands and
expected results are in `reports/windows_verification.md`.

Streamlit queries DuckDB views directly. Power BI imports CSV snapshots and applies
DAX measures and model relationships. Both use date, region, category, sub-category,
segment and ship mode filters. Page layouts and visual formatting differ.
