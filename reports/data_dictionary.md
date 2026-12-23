# Data Dictionary — قاموس البيانات

Every field that exists in the project, with its source, type, grain and meaning.
The raw file is never edited; every derived field is defined here and produced in SQL.

## 1. Source file

`data/raw/sample_superstore.csv` — 9,994 rows, 21 columns, cp1252 encoding, SHA-256 in
`data/raw/SOURCE.md`.

| # | Source column | Raw type | Meaning | Notes |
|---|---|---|---|---|
| 1 | Row ID | text → INTEGER | Source line identifier | Unique; becomes `order_line_id` |
| 2 | Order ID | text | Order identifier | 5,009 distinct; one order = several lines |
| 3 | Order Date | text MM/DD/YYYY → DATE | Order date | Month-first confirmed on the whole file |
| 4 | Ship Date | text MM/DD/YYYY → DATE | Ship date | Always ≥ order date |
| 5 | Ship Mode | text | Delivery service level | 4 values |
| 6 | Customer ID | text | Customer key | 793 distinct |
| 7 | Customer Name | text | Customer name | Unique per customer id |
| 8 | Segment | text | Commercial segment | Consumer / Corporate / Home Office |
| 9 | Country | text | Country | United States only |
| 10 | City | text | City | 531 distinct |
| 11 | State | text | State | 49 distinct |
| 12 | Postal Code | text | ZIP code | 449 values lost a leading zero in the source |
| 13 | Region | text | Sales region | West / East / South / Central |
| 14 | Product ID | text | Product key | 1,862 distinct |
| 15 | Product Name | text | Product name | Unique per product id |
| 16 | Category | text | Product category | 3 values |
| 17 | Sub-Category | text | Product sub-category | 17 values |
| 18 | Sales | text → DECIMAL(18,4) | Line revenue, net of discount | Not rounded |
| 19 | Quantity | text → INTEGER | Units on the line | Always > 0 |
| 20 | Discount | text → DECIMAL(6,4) | Discount rate applied to the line | 0–0.8, 12 discrete levels |
| 21 | Profit | text → DECIMAL(18,4) | Line profit as reported by the source | Given, not derived; may be negative |

## 2. Derived fields (all created in SQL)

| Field | Table / view | Definition | Why |
|---|---|---|---|
| `ship_days` | `staging.clean_sales` | `ship_date - order_date` (calendar days) | Delivery speed measure |
| `postal_code` | `staging.clean_sales` | numeric codes < 5 chars left-padded to 5 | Restores lost leading zeros |
| `postal_code_source` | `staging.clean_sales` | The original value, unchanged | Traceability |
| `is_valid_row` | `staging.clean_sales` | All critical fields parsed and in range | Explicit, auditable filter |
| `is_discounted` | `staging.enriched_sales` | `discount > 0` | Discount vs no discount comparison |
| `profit_margin` | `staging.enriched_sales` | `profit / sales` at line level | Line-level margin (never aggregated as an average) |
| `is_loss_line` | `staging.enriched_sales` | `profit < 0` | Loss lines are the subject, not an error |
| `avg_unit_price` | `staging.enriched_sales` | `sales / quantity` | Reference only; not a cost |
| `band_key` | `staging.enriched_sales` | Discount band (see `analytics.discount_bands`) | Grouping on observed levels |
| `ship_days_band` | `staging.enriched_sales` | 0-1 / 2-3 / 4-5 / 6-7 / 8+ days | Lag analysis |
| `order_year`, `order_quarter`, `order_month`, `year_month` | `staging.enriched_sales` | Calendar parts of `order_date` | Convenience for grouping |
| `geo_key` | `analytics.dim_geography`, `analytics.fact_sales` | `city || '|' || state || '|' || postal_code` | Geography key |
| `line_profit_margin` | `analytics.fact_sales` | `profit / sales` per line | Same as `profit_margin`, named for the fact table |
| `cumulative_profit_share` | `analytics.vw_customer_profitability` | Running share of total profit, customers ordered by profit | Pareto analysis |
| `rank_gap` | `analytics.vw_product_performance` | `sales_rank - profit_rank` | Surfaces high-revenue / low-profit products |

## 3. Tables and views by grain

| Object | Grain | Rows (full data) |
|---|---|---|
| `raw.raw_superstore` | Source line, all text | 9,994 |
| `staging.clean_sales` | Order line, typed | 9,994 |
| `staging.enriched_sales` (view) | Order line + derived attributes | 9,994 |
| `analytics.fact_sales` | Order line | 9,994 |
| `analytics.dim_customer` | Customer | 793 |
| `analytics.dim_product` | Product | 1,862 |
| `analytics.dim_geography` | City + state + ZIP | 632 |
| `analytics.dim_date` | Calendar day | 1,458 |
| `analytics.dim_shipping` | Ship mode | 4 |
| `analytics.discount_bands` | Discount band definition | 6 |
| `analytics.vw_order_summary` | Order | 5,009 |
| `analytics.vw_customer_profitability` | Customer | 793 |
| `analytics.vw_product_performance` | Product | 1,862 |

## 4. KPI definitions (single source of truth)

| KPI | Formula | Grain | View |
|---|---|---|---|
| Total Sales | `SUM(sales)` | line | `vw_kpi_overview` |
| Total Profit | `SUM(profit)` | line | `vw_kpi_overview` |
| Profit Margin | `SUM(profit) / SUM(sales)` | aggregate ratio | `vw_kpi_overview` |
| Total Orders | `COUNT(DISTINCT order_id)` | order | `vw_kpi_overview` |
| Total Customers | `COUNT(DISTINCT customer_id)` | customer | `vw_kpi_overview` |
| Average Order Value | `SUM(sales) / COUNT(DISTINCT order_id)` | order | `vw_kpi_overview` |
| Average Discount (weighted) | `SUM(sales * discount) / SUM(sales)` | line, sales-weighted | `vw_kpi_overview` |
| Negative-profit sales share | `SUM(sales) FILTER (is_loss_line) / SUM(sales)` | line | `vw_kpi_overview` |
| Growth (MoM / QoQ / YoY) | `value / LAG(value) - 1`, NULL when baseline is 0/missing | period | `vw_sales_by_month`, `vw_sales_by_quarter`, `vw_sales_by_year` |
| Ship duration | `AVG(ship_days)`, `median(ship_days)`, p90 | line | `vw_shipping_performance` |

**Rules that are never broken in this project:** a margin is an aggregate ratio, never the average of
row-level ratios; order-level and line-level figures are never mixed; growth against a zero baseline
is NULL, never 0% or infinity; incomplete periods are flagged (`is_incomplete_month`).
