# Power BI data model

The editable project source is in `powerbi/desktop/`. The saved PBIX is in the project root.
Desktop refresh and the unfiltered KPI totals were verified on Windows.

## Files to import

From `data/exports/powerbi/` (UTF-8 with BOM, comma separated):

| File | Rows | Role |
|---|---|---|
| `fact_sales.csv` | 9,994 | Fact table, grain = order line |
| `dim_customer.csv` | 793 | Customer dimension |
| `dim_product.csv` | 1,862 | Product dimension |
| `dim_geography.csv` | 632 | Geography dimension |
| `dim_date.csv` | 1,458 | Calendar dimension (continuous, no gaps) |
| `dim_shipping.csv` | 4 | Ship mode dimension |
| `dim_discount_band.csv` | 6 | Discount band definitions (documentation + sort order) |
| `kpi_reference.csv` | 1 | KPI values computed in SQL, for checking the DAX measures |

## Star schema

```
dim_customer ──customer_id──┐
dim_product  ──product_id───┤
dim_geography──geo_key──────┤── fact_sales ──order_date_key── dim_date
dim_shipping ──ship_mode────┤
dim_discount_band──band_key─┘
```

Relationships (all single direction, dimension → fact, one-to-many):

| From | To | Columns | Cardinality | Filter direction |
|---|---|---|---|---|
| `dim_date` | `fact_sales` | `date_key` → `order_date_key` | 1:* | Single |
| `dim_customer` | `fact_sales` | `customer_id` | 1:* | Single |
| `dim_product` | `fact_sales` | `product_id` | 1:* | Single |
| `dim_geography` | `fact_sales` | `geo_key` | 1:* | Single |
| `dim_shipping` | `fact_sales` | `ship_mode` | 1:* | Single |
| `dim_discount_band` | `fact_sales` | `band_key` → `discount_band` | 1:* | Single |

`ship_date_key` is deliberately **not** related: one active date relationship keeps every time
filter unambiguous. Relate it only as an inactive relationship with `USERELATIONSHIP`.

## Model decisions

- **Grain:** `fact_sales` is one row per order line. Order measures use
  `DISTINCTCOUNT(fact_sales[order_id])`; never mix an order-grain table into the same visual.
- **Margins are measures** (`DIVIDE`), never calculated columns, so they respect filter context.
- **`dim_date` is marked as the date table** (`Table tools → Mark as date table`, column `date_key`).
- **Hide technical keys** (`geo_key`, `order_line_id`) from the report view.
- The project source adds `band_order` from the existing CSV row order to sort
  `dim_discount_band[band_label]`. The source CSV is unchanged.

## Report pages (matching the web dashboard)

1. Executive overview — KPI cards, sales and profit by month, category and region bars.
2. Product profitability — sub-category bar, product scatter (sales vs profit), and detail table.
3. Discount analysis — profit and margin by band, line by exact discount level, category × band matrix.
4. Customer performance — segment bars, top 10 / bottom 10 customer tables, Pareto line.
5. Sales trends — month, quarter, year-over-year matrix.
6. Shipping performance — mode bars, ship-days distribution, region × mode matrix, plus the
   "no shipping cost in the data" note.

Slicers: date range, region, category, sub-category, segment, ship mode — the same six as the web
dashboard, so both tools answer the same question the same way.
