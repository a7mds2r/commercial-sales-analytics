"""Generate editable Power BI project source. Open the PBIP in Desktop to validate and save as PBIX.

This does not create a PBIX or screenshots. CSV contents and SQL are never modified.
"""
from __future__ import annotations

import csv
import json
import re
from pathlib import Path
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "powerbi" / "desktop"
NAME = "commercial-sales-analytics"
MODEL = OUT / f"{NAME}.SemanticModel"
REPORT = OUT / f"{NAME}.Report"
SCHEMA = "https://developer.microsoft.com/json-schemas/fabric"
TABLES = ("fact_sales", "dim_customer", "dim_product", "dim_geography",
          "dim_date", "dim_shipping", "dim_discount_band", "kpi_reference")
DATES = {"order_date_key", "ship_date_key", "date_key", "first_order_date",
         "last_order_date"}
BOOLS = {"is_discounted", "is_loss_line", "is_weekend", "is_winter",
         "is_spring", "is_summer", "is_autumn", "is_lower_inclusive", "is_upper_inclusive"}
INTS = {"order_line_id", "quantity", "ship_days", "lifetime_orders", "geo_id",
        "year", "quarter", "month", "day_of_month", "iso_day_of_week", "iso_week",
        "service_rank", "line_count", "min_ship_days", "max_ship_days",
        "total_orders", "total_customers", "total_quantity", "total_order_lines"}
DOUBLES = {"sales", "discount", "profit", "line_profit_margin", "lower_bound",
           "upper_bound", "avg_ship_days", "total_sales", "total_profit",
           "profit_margin", "avg_order_value", "avg_profit_per_order",
           "avg_profit_per_customer", "avg_sales_per_customer", "avg_discount_weighted",
           "avg_discount_line", "share_discounted_lines", "negative_profit_sales_share",
           "share_loss_lines"}


def write(path: Path, value: str | dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\n"
                    if isinstance(value, dict) else value, encoding="utf-8")


def data_type(name: str) -> tuple[str, str]:
    if name in DATES:
        return "dateTime", "type date"
    if name in BOOLS:
        return "boolean", "type logical"
    if name in INTS:
        return "int64", "Int64.Type"
    if name in DOUBLES:
        return "double", "type number"
    return "string", "type text"


def dax_measures() -> dict[str, str]:
    text = (ROOT / "powerbi" / "dax_measures.md").read_text(encoding="utf-8")
    code = text.split("```dax", 1)[1].split("```", 1)[0]
    matches = list(re.finditer(r"(?m)^([A-Za-z][A-Za-z0-9 %\-]+) =[ \t]*", code))
    result = {}
    for index, match in enumerate(matches):
        end = matches[index + 1].start() if index + 1 < len(matches) else len(code)
        expression = "\n".join(line for line in code[match.end():end].splitlines()
                               if not line.strip().startswith("--")).strip()
        result[match.group(1)] = expression
    result["Top Customer Profit"] = (
        "IF ( RANKX ( ALLSELECTED ( dim_customer ), [Total Profit], , DESC, DENSE ) <= 10, [Total Profit] )"
    )
    result["Bottom Customer Profit"] = (
        "IF ( RANKX ( ALLSELECTED ( dim_customer ), [Total Profit], , ASC, DENSE ) <= 10, [Total Profit] )"
    )
    result["Customer Cumulative Profit Share"] = (
        "VAR CurrentProfit = [Total Profit] "
        "VAR SelectedCustomers = ALLSELECTED ( dim_customer ) "
        "RETURN DIVIDE ( SUMX ( FILTER ( SelectedCustomers, CALCULATE ( [Total Profit] ) >= CurrentProfit ), "
        "CALCULATE ( [Total Profit] ) ), CALCULATE ( [Total Profit], SelectedCustomers ) )"
    )
    result["Average Ship Days"] = "AVERAGE ( fact_sales[ship_days] )"
    return result


def make_model() -> None:
    write(MODEL / "definition.pbism", {
        "$schema": f"{SCHEMA}/item/semanticModel/definitionProperties/1.0.0/schema.json",
        "version": "4.0", "settings": {}})
    definition = MODEL / "definition"
    write(definition / "database.tmdl", "database\n\tcompatibilityLevel: 1600\n")
    refs = "\n".join(f"ref table {t}" for t in (*TABLES, "_Measures"))
    write(definition / "model.tmdl",
          "model Model\n\tculture: en-US\n\tsourceQueryCulture: en-US\n"
          "\tdefaultPowerBIDataSourceVersion: powerBI_V3\n"
          "\tannotation __PBI_TimeIntelligenceEnabled = 0\n\n" + refs + "\n")
    for table in TABLES:
        path = ROOT / "data" / "exports" / "powerbi" / f"{table}.csv"
        with path.open(encoding="utf-8-sig", newline="") as stream:
            columns = next(csv.reader(stream))
        lines = [f"table {table}"]
        if table == "dim_date":
            lines.append("\tdataCategory: Time")
        for column in columns:
            dtype, _ = data_type(column)
            lines += ["", f"\tcolumn {column}", f"\t\tdataType: {dtype}",
                      "\t\tsummarizeBy: none", f"\t\tsourceColumn: {column}"]
            if column in {"geo_key", "order_line_id"} and table == "fact_sales":
                lines.append("\t\tisHidden")
            if table == "dim_date" and column == "date_key":
                lines += ["\t\tisKey", "\t\tformatString: Short Date",
                          "\t\tannotation UnderlyingDateTimeDataType = Date"]
            if table == "dim_discount_band" and column == "band_label":
                lines.append("\t\tsortByColumn: band_order")
        if table == "dim_discount_band":
            lines += ["", "\tcolumn band_order", "\t\tdataType: int64", "\t\tisHidden",
                      "\t\tsummarizeBy: none", "\t\tsourceColumn: band_order"]
        escaped = str(path).replace('"', '""')
        types = ", ".join(f'{{"{c}", {data_type(c)[1]}}}' for c in columns)
        lines += ["", f"\tpartition {table} = m", "\t\tmode: import", "\t\tsource =",
                  f'\t\t\tlet Source = Csv.Document(File.Contents("{escaped}"), [Delimiter=",", Encoding=65001, QuoteStyle=QuoteStyle.Csv]),',
                  "\t\t\t    Headers = Table.PromoteHeaders(Source, [PromoteAllScalars=true]),",
                  f'\t\t\t    Types = Table.TransformColumnTypes(Headers, {{{types}}}, "en-US")']
        if table == "dim_discount_band":
            lines[-1] += ","
            lines.append('\t\t\t    Sorted = Table.AddIndexColumn(Types, "band_order", 0, 1, Int64.Type)')
        lines += ["\t\t\tin " + ("Sorted" if table == "dim_discount_band" else "Types"),
                  "", "\tannotation PBI_ResultType = Table", ""]
        write(definition / "tables" / f"{table}.tmdl", "\n".join(lines))
    lines = ["table _Measures"]
    for name, expr in dax_measures().items():
        fmt = ("#,##0" if "Rank" in name else
               "0.00%" if any(x in name for x in ("Margin", "%", "Share", "Growth", "Discount"))
               and name != "Profit at Discount 30pct Plus" else
               "#,##0.00" if any(x in name for x in ("Sales", "Profit", "Value", "LY"))
               else "#,##0")
        if "\n" in expr:
            expression = "\n" + "\n".join("\t\t\t" + line.strip() for line in expr.splitlines())
            lines += ["", f"\tmeasure '{name}' ={expression}", f"\t\tformatString: {fmt}"]
        else:
            lines += ["", f"\tmeasure '{name}' = {expr}", f"\t\tformatString: {fmt}"]
    lines += ["", "\tcolumn Placeholder", "\t\tdataType: int64", "\t\tisHidden",
              "\t\tsummarizeBy: none", "\t\tsourceColumn: Placeholder", "",
              "\tpartition _Measures = m", "\t\tmode: import", "\t\tsource =",
              '\t\t\t#table(type table [Placeholder = Int64.Type], {{0}})', ""]
    write(definition / "tables" / "_Measures.tmdl", "\n".join(lines))
    pairs = [("order_date_key", "dim_date", "date_key"),
             ("customer_id", "dim_customer", "customer_id"),
             ("product_id", "dim_product", "product_id"),
             ("geo_key", "dim_geography", "geo_key"),
             ("ship_mode", "dim_shipping", "ship_mode"),
             ("discount_band", "dim_discount_band", "band_key")]
    rels = []
    for fact, dim, key in pairs:
        rels += [f"relationship {uuid4()}", f"\tfromColumn: fact_sales.{fact}",
                 f"\ttoColumn: {dim}.{key}", ""]
    write(definition / "relationships.tmdl", "\n".join(rels))


def field(table: str, name: str, measure: bool = False) -> dict:
    kind = "Measure" if measure else "Column"
    return {kind: {"Expression": {"SourceRef": {"Entity": table}}, "Property": name}}


def projection(table: str, name: str, measure: bool = False) -> dict:
    return {"field": field(table, name, measure), "queryRef": f"{table}.{name}",
            "nativeQueryRef": name}


def make_report() -> None:
    write(OUT / f"{NAME}.pbip", {
        "$schema": f"{SCHEMA}/pbip/pbipProperties/1.0.0/schema.json", "version": "1.0",
        "artifacts": [{"report": {"path": f"{NAME}.Report"}}]})
    write(REPORT / "definition.pbir", {
        "$schema": f"{SCHEMA}/item/report/definitionProperties/1.0.0/schema.json",
        "version": "4.0", "datasetReference": {"byPath": {"path": f"../{NAME}.SemanticModel"}}})
    d = REPORT / "definition"
    write(d / "version.json", {"$schema": f"{SCHEMA}/item/report/definition/versionMetadata/1.0.0/schema.json",
                                "version": "2.0.0"})
    write(d / "report.json", {"$schema": f"{SCHEMA}/item/report/definition/report/2.0.0/schema.json",
                              "themeCollection": {},
                              "settings": {"useDefaultAggregateDisplayName": True}})
    m = lambda n: projection("_Measures", n, True)
    c = lambda t, n: projection(t, n)
    pages = [
        ("Executive Overview", [
            ("card", "Total Sales", {"Values": [m("Total Sales")]}),
            ("card", "Total Profit", {"Values": [m("Total Profit")]}),
            ("card", "Profit Margin", {"Values": [m("Profit Margin")]}),
            ("card", "Total Orders", {"Values": [m("Total Orders")]}),
            ("lineChart", "Sales and profit by month", {"Category": [c("dim_date", "year_month")], "Y": [m("Total Sales"), m("Total Profit")]}),
            ("clusteredBarChart", "Sales by category", {"Category": [c("dim_product", "category")], "Y": [m("Total Sales")]}),
            ("clusteredBarChart", "Profit by region", {"Category": [c("dim_geography", "region")], "Y": [m("Total Profit")]})]),
        ("Product Profitability", [
            ("clusteredBarChart", "Profit by sub-category", {"Category": [c("dim_product", "sub_category")], "Y": [m("Total Profit")]}),
            ("scatterChart", "Product sales and profit", {"Category": [c("dim_product", "product_id")], "X": [m("Total Sales")], "Y": [m("Total Profit")]}),
            ("tableEx", "Product detail", {"Values": [c("dim_product", "product_name"), m("Total Sales"), m("Total Profit"), m("Profit Margin")]})]),
        ("Discount Analysis", [
            ("clusteredBarChart", "Profit by discount band", {"Category": [c("dim_discount_band", "band_label")], "Y": [m("Total Profit"), m("Profit Margin")]}),
            ("lineChart", "Profit by discount level", {"Category": [c("fact_sales", "discount")], "Y": [m("Total Profit")]}),
            ("pivotTable", "Category by discount band", {"Rows": [c("dim_product", "category")], "Columns": [c("dim_discount_band", "band_label")], "Values": [m("Total Profit"), m("Profit Margin")]})]),
        ("Customer Performance", [
            ("clusteredBarChart", "Profit by segment", {"Category": [c("dim_customer", "segment")], "Y": [m("Total Profit")]}),
            ("tableEx", "Top customers by profit", {"Values": [c("dim_customer", "customer_name"), m("Top Customer Profit")]}),
            ("tableEx", "Bottom customers by profit", {"Values": [c("dim_customer", "customer_name"), m("Bottom Customer Profit")]}),
            ("lineChart", "Cumulative profit share", {"Category": [c("dim_customer", "customer_id")], "Y": [m("Customer Cumulative Profit Share")], "Tooltips": [m("Total Profit")]})]),
        ("Sales Trends", [
            ("lineChart", "Monthly sales", {"Category": [c("dim_date", "year_month")], "Y": [m("Total Sales")]}),
            ("clusteredColumnChart", "Quarterly sales", {"Category": [c("dim_date", "year_quarter")], "Y": [m("Total Sales")]}),
            ("pivotTable", "Year-over-year performance", {"Rows": [c("dim_date", "year")], "Columns": [c("dim_date", "quarter")], "Values": [m("Total Sales"), m("Sales Growth YoY"), m("Total Profit")]})]),
        ("Shipping Performance", [
            ("clusteredBarChart", "Profit by ship mode", {"Category": [c("dim_shipping", "ship_mode")], "Y": [m("Total Profit")]}),
            ("columnChart", "Order lines by shipping days", {"Category": [c("fact_sales", "ship_days")], "Y": [m("Total Order Lines")]}),
            ("pivotTable", "Region by ship mode", {"Rows": [c("dim_geography", "region")], "Columns": [c("dim_shipping", "ship_mode")], "Values": [m("Total Sales"), m("Total Profit"), m("Average Ship Days")]})]),
    ]
    order = []
    for index, (title, visuals) in enumerate(pages):
        page = f"page{index + 1:02d}"
        order.append(page)
        base = d / "pages" / page
        write(base / "page.json", {"$schema": f"{SCHEMA}/item/report/definition/page/1.0.0/schema.json",
              "name": page, "displayName": title, "displayOption": "FitToPage", "height": 720, "width": 1280})
        def visual(vid: str, typ: str, label: str, roles: dict, x: int, y: int, w: int, h: int) -> None:
            v = {"visualType": typ}
            if roles:
                v["query"] = {"queryState": {k: {"projections": p} for k, p in roles.items()}}
            if label == "Cumulative profit share":
                v["query"]["sortDefinition"] = {
                    "sort": [{"field": field("_Measures", "Total Profit", True), "direction": "Descending"}]}
            if typ == "textbox":
                v["objects"] = {"general": [{"properties": {"paragraphs": [{"textRuns": [{"value": label}]}]}}]}
            else:
                v["visualContainerObjects"] = {"title": [{"properties": {
                    "show": {"expr": {"Literal": {"Value": "true"}}},
                    "text": {"expr": {"Literal": {"Value": "'" + label.replace("'", "''") + "'"}}}}}]}
            write(base / "visuals" / vid / "visual.json", {
                "$schema": f"{SCHEMA}/item/report/definition/visualContainer/2.0.0/schema.json",
                "name": vid, "position": {"x": x, "y": y, "width": w, "height": h, "z": 0}, "visual": v})
        visual("heading", "textbox", title, {}, 20, 8, 1000, 44)
        if index == 5:
            visual("shippingnote", "textbox", "Shipping cost is not available in the source data.", {}, 20, 55, 900, 30)
        for j, (typ, label, roles) in enumerate(visuals):
            if index == 0 and j < 4:
                x, y, w, h = 20 + j * 245, 105, 230, 110
            else:
                k = j - 4 if index == 0 else j
                if index != 0 and len(visuals) == 3 and k == 2:
                    x, y, w, h = 20, 400, 970, 300
                else:
                    start = 230 if index == 0 else 105
                    step = 240 if index == 0 else 290
                    height = 225 if index == 0 else 275
                    x, y, w, h = 20 + (k % 2) * 490, start + (k // 2) * step, 475, height
            visual(f"visual{j + 1:02d}", typ, label, roles, x, y, w, h)
        for j, (table, col) in enumerate((("dim_date", "date_key"), ("dim_geography", "region"),
                                          ("dim_product", "category"), ("dim_product", "sub_category"),
                                          ("dim_customer", "segment"), ("dim_shipping", "ship_mode"))):
            visual(f"slicer{j + 1:02d}", "slicer", col, {"Values": [c(table, col)]},
                   1030, 50 + j * 108, 230, 100)
    write(d / "pages" / "pages.json", {"$schema": f"{SCHEMA}/item/report/definition/pagesMetadata/1.0.0/schema.json",
                                       "pageOrder": order, "activePageName": order[0]})


if __name__ == "__main__":
    if OUT.exists():
        raise SystemExit(f"Output exists: {OUT}. Move it before generating a new project.")
    make_model()
    make_report()
    print(f"Project source created: {OUT / (NAME + '.pbip')}")
    print("Open in Power BI Desktop, refresh, validate, and Save As PBIX.")
