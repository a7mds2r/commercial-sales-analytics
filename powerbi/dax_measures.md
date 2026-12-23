# DAX measures

Create these in a dedicated table (`_Measures`) after importing the CSVs described in
`powerbi/data_model.md`. Each measure matches the SQL view named beside it, so Power BI and the
web dashboard cannot disagree.

```dax
-- Base measures
Total Sales = SUM ( fact_sales[sales] )
Total Profit = SUM ( fact_sales[profit] )
Total Quantity = SUM ( fact_sales[quantity] )
Total Orders = DISTINCTCOUNT ( fact_sales[order_id] )
Total Customers = DISTINCTCOUNT ( fact_sales[customer_id] )
Total Order Lines = COUNTROWS ( fact_sales )

-- Ratios: DIVIDE on aggregates, never an average of row ratios
Profit Margin = DIVIDE ( [Total Profit], [Total Sales] )
Average Order Value = DIVIDE ( [Total Sales], [Total Orders] )
Average Profit per Order = DIVIDE ( [Total Profit], [Total Orders] )
Average Profit per Customer = DIVIDE ( [Total Profit], [Total Customers] )

-- Sales-weighted discount, matching SUM(sales*discount)/SUM(sales)
Average Discount =
DIVIDE ( SUMX ( fact_sales, fact_sales[sales] * fact_sales[discount] ), [Total Sales] )

-- Loss and discount structure
Loss Lines = CALCULATE ( COUNTROWS ( fact_sales ), fact_sales[is_loss_line] = TRUE )
Share of Loss Lines = DIVIDE ( [Loss Lines], [Total Order Lines] )
Loss-Making Sales = CALCULATE ( [Total Sales], fact_sales[is_loss_line] = TRUE )
Negative Profit Sales % = DIVIDE ( [Loss-Making Sales], [Total Sales] )
Profit at Discount 30pct Plus = CALCULATE ( [Total Profit], fact_sales[discount] > 0.30 )

Loss Orders =
CALCULATE (
    COUNTROWS (
        FILTER (
            ADDCOLUMNS ( VALUES ( fact_sales[order_id] ), "@p", CALCULATE ( [Total Profit] ) ),
            [@p] < 0
        )
    )
)
Share of Loss Orders = DIVIDE ( [Loss Orders], [Total Orders] )

-- Growth: BLANK when the baseline is zero or missing
Sales LY = CALCULATE ( [Total Sales], SAMEPERIODLASTYEAR ( dim_date[date_key] ) )
Sales Growth YoY = DIVIDE ( [Total Sales] - [Sales LY], [Sales LY] )
Profit LY = CALCULATE ( [Total Profit], SAMEPERIODLASTYEAR ( dim_date[date_key] ) )
Profit Growth YoY = DIVIDE ( [Total Profit] - [Profit LY], [Profit LY] )

-- Customer profitability
Profit per Customer Rank = RANKX ( ALLSELECTED ( dim_customer[customer_id] ), [Total Profit], , DESC )
```

## Consistency checks before publishing

1. KPI cards vs `kpi_reference.csv`: Total Sales 2,297,200.86, Total Profit 286,397.02,
   Profit Margin 12.47%, Total Orders 5,009, Total Customers 793, Average Order Value 458.61.
2. Discount bands must match `analytics.vw_discount_band_summary`:
   no discount +320,987.60; 21-30% -10,369.28; >50% -76,559.05.
3. Loss orders: 1,022 of 5,009.
4. The exact "customers holding 80% of profit" cut (153 of 793) is computed in SQL
   (`analytics.ans_q4_pareto`). DAX running totals over a measure are easy to get subtly wrong;
   use the SQL number as the reference rather than a visual approximation.
5. If a figure differs, suspect a missing relationship or an average of ratios before editing a measure.
