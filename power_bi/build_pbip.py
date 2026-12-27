"""Generate the Power BI project (PBIP) in the NHS Trust Financial Analytics format.

Same design as the companion report: 1600 x 900 pages, NHS blue banner, NHS theme,
white rounded visuals, slicers under the banner, star schema, one _Measures table.
Identifiers are derived from names, so rebuilding gives a clean Git diff.
"""
from __future__ import annotations

import csv
import json
import shutil
import uuid
from pathlib import Path

HERE = Path(__file__).resolve().parent
NAME = "NHS Productivity vs Funding"
PROJECT = HERE / NAME
REPORT, MODEL = PROJECT / f"{NAME}.Report", PROJECT / f"{NAME}.SemanticModel"
SCHEMA = "https://developer.microsoft.com/json-schemas/fabric"
# Folder holding power_bi/data as Windows sees it. Editable in Desktop: Transform data > Edit parameters.
DATA_FOLDER = r"\\Mac\Home\TeslimWorkSpace\PortfolioRepo\Teslim\p29_nhs_productivity_vs_funding\power_bi\data" + "\\"
# Executive Summary grid: four equal columns, 10 px margins and 10 px gaps, filling the 1600 px page.
GRID_W = 387.5
GRID_X = [10 + i * (GRID_W + 10) for i in range(4)]
BLUE, BRIGHT, ORANGE, GREEN, RED = "#003087", "#0072CE", "#ED8B00", "#009639", "#DA291C"


def tag(*parts: str) -> str:
    return str(uuid.uuid5(uuid.NAMESPACE_URL, "nhs-productivity/" + "/".join(parts)))


def short(*parts: str) -> str:
    return tag(*parts).replace("-", "")[:20]


def write(path: Path, value) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    text = value if isinstance(value, str) else json.dumps(value, indent=2, ensure_ascii=False)
    path.write_text(text.rstrip("\n") + "\n", encoding="utf-8")


# ---------------------------------------------------------------- semantic model
TEXT, INT, NUM, DATE = "string", "int64", "double", "dateTime"
TABLES = {
    "dim_trust": {"org_code": TEXT, "organisation_name": TEXT, "trust_type": TEXT, "sector": TEXT, "region": TEXT},
    "dim_release": {"release_id": TEXT, "release_label": TEXT, "financial_year": TEXT, "release_status": TEXT,
                    "publication_date": DATE, "latest_month_number": INT, "release_order": INT},
    "dim_month": {"month_number": INT, "month_label": TEXT},
    "fact_productivity": {"release_id": TEXT, "org_code": TEXT, "month_number": INT, "estimate_status": TEXT,
                          "activity_growth": NUM, "resource_growth": NUM, "productivity_growth": NUM,
                          "formula_error": NUM, "resource_growth_group": TEXT, "is_latest": INT, "is_flagged": INT},
    "fact_official_benchmark": {"release_id": TEXT, "month_number": INT, "benchmark_level": TEXT,
                                "benchmark_name": TEXT, "activity_growth": NUM, "resource_growth": NUM,
                                "productivity_growth": NUM},
}
SORT_BY = {("dim_release", "release_label"): "release_order", ("dim_month", "month_label"): "month_number"}
RELATIONSHIPS = [("fact_productivity", "org_code", "dim_trust"), ("fact_productivity", "release_id", "dim_release"),
                 ("fact_productivity", "month_number", "dim_month"),
                 ("fact_official_benchmark", "release_id", "dim_release"),
                 ("fact_official_benchmark", "month_number", "dim_month")]
M_TYPE = {TEXT: "type text", INT: "Int64.Type", NUM: "type number", DATE: "type date"}

PCT, PP, WHOLE = r"0.0\%;-0.0\%;0.0\%", r"+0.0\p\p;-0.0\p\p;0.0\p\p", "#,0"
MEASURES: list[tuple[str, str, str, str | None, str]] = []  # family, name, DAX, format, description


def measure(family: str, name: str, dax: str, fmt: str | None, note: str) -> None:
    MEASURES.append((family, name, dax, fmt, note))


REL = "VAR _release = [Selected Release ID] "


def latest(aggregate: str, extra: str = "") -> str:
    return (REL + f"RETURN CALCULATE({aggregate}, dim_release[release_id] = _release, "
            f"fact_productivity[is_latest] = 1{extra})")


def monthly(aggregate: str, extra: str = "") -> str:
    return (REL + "RETURN IF(HASONEVALUE(dim_month[month_number]), "
            f"CALCULATE({aggregate}, dim_release[release_id] = _release{extra}))")


def official(column: str, level: str, name_filter: str) -> str:
    return (REL + "VAR _month = LOOKUPVALUE(dim_release[latest_month_number], dim_release[release_id], _release) "
            f"RETURN CALCULATE(AVERAGE(fact_official_benchmark[{column}]), dim_release[release_id] = _release, "
            f"dim_month[month_number] = _month, {level}{name_filter}) * 100")


C = "Release Context"
measure(C, "Selected Release ID", 'SELECTEDVALUE(dim_release[release_id], "2025_26_march_final_revised")', None,
        "Release in filter context. Falls back to the full year, so two different time windows are never averaged together.")
measure(C, "Selected Release", REL + "RETURN LOOKUPVALUE(dim_release[release_label], dim_release[release_id], _release)", None,
        "Readable name of the release being reported.")

C = "Core Trust Measures"
for label, col in (("Activity", "activity_growth"), ("Resource", "resource_growth"), ("Productivity", "productivity_growth")):
    measure(C, f"Avg {label} Growth %", latest(f"AVERAGE(fact_productivity[{col}])") + " * 100", PCT,
            f"Simple average of trust {label.lower()} growth at the release's latest year-to-date month. Every trust counts equally.")
    measure(C, f"Median {label} Growth %", latest(f"MEDIAN(fact_productivity[{col}])") + " * 100", PCT,
            f"Middle trust's {label.lower()} growth. Preferred to the average because a few trusts report extreme values.")
measure(C, "Total Trusts", latest("DISTINCTCOUNT(fact_productivity[org_code])"), WHOLE, "Trusts with an estimate in the selected release.")
measure(C, "Trusts Improved", latest("DISTINCTCOUNT(fact_productivity[org_code])", ", fact_productivity[productivity_growth] > 0") + " + 0", WHOLE,
        "Trusts with productivity growth above zero.")
measure(C, "Trusts Flat or Falling", "[Total Trusts] - [Trusts Improved]", WHOLE, "Trusts with productivity growth of zero or less.")
measure(C, "Trusts Meeting 2% Target", latest("DISTINCTCOUNT(fact_productivity[org_code])", ", fact_productivity[productivity_growth] >= 0.02") + " + 0", WHOLE,
        "Trusts at or above 2%. The 2% target is set for the NHS as a whole, so this is a reference point, not a trust-level target.")
measure(C, "Trusts Flagged", latest("DISTINCTCOUNT(fact_productivity[org_code])", ", fact_productivity[is_flagged] = 1") + " + 0", WHOLE,
        "Trusts where NHS England notes a potential data issue, Table 1a note (4).")
measure(C, "Max Formula Difference pp", REL + "RETURN CALCULATE(MAX(fact_productivity[formula_error]), dim_release[release_id] = _release) * 100", r"0.00\p\p",
        "Largest gap between published productivity and the figure rebuilt from rounded activity and resource growth. Works like a control-account reconciliation.")

C = "Official NHS England Totals"
nat = 'fact_official_benchmark[benchmark_level] = "National"'
for label, col in (("Activity", "activity_growth"), ("Resource", "resource_growth"), ("Productivity", "productivity_growth")):
    measure(C, f"England {label} Growth %", official(col, nat, ""), PCT, "Published England total. It does not respond to the sector, trust type or region slicers.")
    measure(C, f"England {label} Growth YTD %", REL + "RETURN IF(HASONEVALUE(dim_month[month_number]), "
            f"CALCULATE(AVERAGE(fact_official_benchmark[{col}]), dim_release[release_id] = _release, {nat})) * 100", PCT,
            "Published England year-to-date figure for each month on the axis. Cumulative, not a single month's movement.")
for level in ("Region", "Provider type"):
    for label, col in (("Activity", "activity_growth"), ("Resource", "resource_growth"), ("Productivity", "productivity_growth")):
        name = f"{'Regional' if level == 'Region' else 'Provider Type'} {label} Growth %"
        measure(C, name, "IF(HASONEVALUE(fact_official_benchmark[benchmark_name]), "
                + official(col, f'KEEPFILTERS(fact_official_benchmark[benchmark_level] = "{level}")', "").replace("VAR _release", "VAR _release", 1) + ")",
                PCT, f"Published {level.lower()} total. Blank at total level, because rates cannot be added up.")
measure(C, "Growth Bridge pp",
        'SWITCH(SELECTEDVALUE(dim_bridge[step]), "Activity growth", [England Activity Growth %], '
        '"Resource effect", [England Productivity Growth %] - [England Activity Growth %], [England Productivity Growth %])', PP,
        "Like an EBITDA bridge: starts with activity growth, then takes off the effect of resource growth to reach productivity growth.")

C = "Resource Growth Groups"
for grp in ("Lower", "Higher"):
    flt = f', fact_productivity[resource_growth_group] = "{grp} resource growth"'
    measure(C, f"{grp} Group Productivity %", latest("AVERAGE(fact_productivity[productivity_growth])", flt) + " * 100", PCT,
            f"Average productivity growth for the half of trusts with {grp.lower()} resource growth.")
    measure(C, f"{grp} Group Median %", latest("MEDIAN(fact_productivity[productivity_growth])", flt) + " * 100", PCT,
            f"Median productivity growth for the {grp.lower()} resource growth half.")
    measure(C, f"{grp} Group Productivity YTD %", monthly("AVERAGE(fact_productivity[productivity_growth])", flt) + " * 100", PCT,
            "Year-to-date version for the monthly trend. Trusts are regrouped each month.")
for kind, a, b in (("", "Lower Group Productivity %", "Higher Group Productivity %"), ("Median ", "Lower Group Median %", "Higher Group Median %")):
    measure(C, f"{kind}Group Gap pp", f"VAR _low = [{a}] VAR _high = [{b}] RETURN IF(NOT ISBLANK(_low) && NOT ISBLANK(_high), _low - _high)", PP,
            "Lower group less higher group. Partly mathematical, because resource growth is the denominator of productivity.")

C = "Benchmarking"
measure(C, "Sector Median Productivity %",
        "VAR _sector = SELECTEDVALUE(dim_trust[sector]) RETURN IF(NOT ISBLANK([Avg Productivity Growth %]) && NOT ISBLANK(_sector), "
        "CALCULATE([Median Productivity Growth %], ALL(dim_trust), dim_trust[sector] = _sector))", PCT,
        "Median of all trusts in the same sector, ignoring the trust in the current row.")
measure(C, "Productivity vs Sector Median pp", "IF(NOT ISBLANK([Sector Median Productivity %]), [Avg Productivity Growth %] - [Sector Median Productivity %])", PP,
        "Trust result less its sector median.")
for name, order in (("Productivity Rank High", "DESC"), ("Productivity Rank Low", "ASC")):
    measure(C, name, f"IF(NOT ISBLANK([Avg Productivity Growth %]), RANKX(FILTER(ALLSELECTED(dim_trust), NOT ISBLANK([Avg Productivity Growth %])), [Avg Productivity Growth %], , {order}, Skip))",
            "0", "Rank within the current slicer selection. Used only to filter the ten-trust charts.")
measure(C, "Data Flag", 'IF([Trusts Flagged] > 0 && HASONEVALUE(dim_trust[org_code]), "Check data")', None,
        "Marks trusts where NHS England notes a potential data issue.")

C = "RAG Status"
RAG = 'SWITCH(TRUE(), ISBLANK(_value), "Grey", _value >= 2, "Green", _value >= 0, "Amber", "Red")'
for scope, source in (("England", "[England Productivity Growth %]"), ("Trust", "[Avg Productivity Growth %]")):
    measure(C, f"{scope} Productivity RAG", f"VAR _value = {source} RETURN {RAG}", None, "Green at 2% or more, Amber from 0% to 2%, Red below 0%.")
    measure(C, f"{scope} Productivity RAG Colour", f'SWITCH([{scope} Productivity RAG], "Green", "#009639", "Amber", "#FFB81C", "Red", "#DA291C", "#E8EDEE")', None, "NHS palette colour for the status.")
    measure(C, f"{scope} Productivity RAG Text Colour", f'SWITCH([{scope} Productivity RAG], "Red", "#FFFFFF", "Green", "#FFFFFF", "#252423")', None, "Readable text colour for the status background.")

C = "Dynamic Titles and Labels"
for key, value in (("England Productivity Label", "England Productivity Growth %"),):
    measure(C, key, f'FORMAT([{value}], "0.0") & "% vs 2% target"', None, "Card text for the headline result.")
measure(C, "Trusts Improved Label", 'FORMAT([Trusts Improved], "0") & " of " & FORMAT([Total Trusts], "0") & " trusts"', None, "Card text for the count of improving trusts.")


def build_model() -> None:
    d = MODEL / "definition"
    for table, columns in TABLES.items():
        lines = [f"table {table}", f"\tlineageTag: {tag(table)}", ""]
        for col, dtype in columns.items():
            hidden = table.startswith("fact_") or col in {"release_id", "release_order", "latest_month_number", "month_number"}
            lines += [f"\tcolumn {col}", f"\t\tdataType: {dtype}"]
            if hidden and col not in {"resource_growth_group", "benchmark_name", "benchmark_level", "estimate_status"}:
                lines.append("\t\tisHidden")
            if dtype in (INT, DATE):
                lines.append("\t\tformatString: " + ("0" if dtype == INT else "dd/MM/yyyy"))
            lines += [f"\t\tlineageTag: {tag(table, col)}", "\t\tsummarizeBy: none", f"\t\tsourceColumn: {col}"]
            if (table, col) in SORT_BY:
                lines.append(f"\t\tsortByColumn: {SORT_BY[table, col]}")
            lines += ["", "\t\tannotation SummarizationSetBy = User", ""]
        types = ", ".join(f'{{"{c}", {M_TYPE[t]}}}' for c, t in columns.items())
        lines += [f"\tpartition {table} = m", "\t\tmode: import", "\t\tsource =", "\t\t\t\tlet",
                  f'\t\t\t\t    Source = Csv.Document(File.Contents(DataFolder & "{table}.csv"), [Delimiter=",", Columns={len(columns)}, Encoding=65001, QuoteStyle=QuoteStyle.Csv]),',
                  '\t\t\t\t    #"Promoted Headers" = Table.PromoteHeaders(Source, [PromoteAllScalars=true]),',
                  # en-GB fixes how numbers and dates are read, whatever the PC's regional settings.
                  f'\t\t\t\t    #"Changed Type" = Table.TransformColumnTypes(#"Promoted Headers", {{{types}}}, "en-GB")',
                  "\t\t\t\tin", '\t\t\t\t    #"Changed Type"', "", "\tannotation PBI_ResultType = Table"]
        write(d / "tables" / f"{table}.tmdl", "\n".join(lines))
    # Two bridge steps; the waterfall visual adds the closing total itself.
    write(d / "tables" / "dim_bridge.tmdl", "\n".join([
        "table dim_bridge", "\tisHidden", f"\tlineageTag: {tag('dim_bridge')}", "",
        "\tcolumn step", "\t\tdataType: string", f"\t\tlineageTag: {tag('dim_bridge', 'step')}", "\t\tsummarizeBy: none",
        "\t\tsourceColumn: step", "\t\tsortByColumn: step_order", "",
        "\tcolumn step_order", "\t\tdataType: int64", "\t\tisHidden", f"\t\tlineageTag: {tag('dim_bridge', 'step_order')}",
        "\t\tsummarizeBy: none", "\t\tsourceColumn: step_order", "",
        "\tpartition dim_bridge = m", "\t\tmode: import", "\t\tsource =",
        '\t\t\t\t#table(type table [step = text, step_order = Int64.Type], {{"Activity growth", 1}, {"Resource effect", 2}})']))
    lines = ["/// Dedicated measure container", "table _Measures", f"\tlineageTag: {tag('_Measures')}", ""]
    for family, name, dax, fmt, note in MEASURES:
        lines += [f"\t/// {note}", f"\tmeasure '{name}' = {dax}"]
        if fmt:
            lines.append(f"\t\tformatString: {fmt}")
        lines += [f"\t\tdisplayFolder: {family}", f"\t\tlineageTag: {tag('_Measures', name)}", ""]
    lines += ["\tcolumn 'Measure Placeholder'", "\t\tisHidden", f"\t\tlineageTag: {tag('placeholder')}", "\t\tisNameInferred",
              "\t\tsourceColumn: [Measure Placeholder]", "", "\tpartition _Measures = calculated", "\t\tmode: import",
              '\t\tsource = ROW("Measure Placeholder", BLANK())']
    write(d / "tables" / "_Measures.tmdl", "\n".join(lines))
    write(HERE / "dax" / "_Measures.tmdl", "\n".join(lines))
    write(d / "relationships.tmdl", "\n\n".join(
        f"relationship {f}_{c}_{t}\n\tfromColumn: {f}.{c}\n\ttoColumn: {t}.{c}" for f, c, t in RELATIONSHIPS))
    write(d / "expressions.tmdl", f'expression DataFolder = "{DATA_FOLDER}" meta [IsParameterQuery=true, Type="Text", IsParameterQueryRequired=true]\n'
          f"\tlineageTag: {tag('DataFolder')}\n\n\tannotation PBI_ResultType = Text")
    refs = [*TABLES, "dim_bridge", "_Measures"]
    write(d / "model.tmdl", "\n".join(["model Model", "\tculture: en-GB", "\tdefaultPowerBIDataSourceVersion: powerBI_V3",
          "\tsourceQueryCulture: en-GB", "\tdataAccessOptions", "\t\tlegacyRedirects", "\t\treturnErrorValuesAsNull", "",
          "annotation __PBI_TimeIntelligenceEnabled = 0", "", *[f"ref table {t}" for t in refs], "", "ref cultureInfo en-GB"]))
    write(d / "cultures" / "en-GB.tmdl", "cultureInfo en-GB")
    write(d / "database.tmdl", "database\n\tcompatibilityLevel: 1600")
    write(MODEL / "definition.pbism", {"$schema": f"{SCHEMA}/item/semanticModel/definitionProperties/1.0.0/schema.json", "version": "4.2", "settings": {}})
    platform(MODEL, "SemanticModel")


def platform(folder: Path, kind: str) -> None:
    write(folder / ".platform", {"$schema": f"{SCHEMA}/gitIntegration/platformProperties/2.0.0/schema.json",
          "metadata": {"type": kind, "displayName": NAME}, "config": {"version": "2.0", "logicalId": tag("item", kind)}})


# ---------------------------------------------------------------- report helpers
def lit(value) -> dict:
    if isinstance(value, bool):
        text = str(value).lower()
    elif isinstance(value, (int, float)):
        text = f"{value}D"
    else:
        text = "'" + value.replace("'", "''") + "'"
    return {"expr": {"Literal": {"Value": text}}}


def colour(value: str) -> dict:  # a hex code, or a measure name in [brackets]
    return {"solid": {"color": mref(value[1:-1]) if value.startswith("[") else lit(value)}}


def mfield(name: str) -> dict:
    return {"Measure": {"Expression": {"SourceRef": {"Entity": "_Measures"}}, "Property": name}}


def mref(name: str) -> dict:
    return {"expr": mfield(name)}


def cfield(ref: str) -> dict:
    table, col = ref.split(".")
    return {"Column": {"Expression": {"SourceRef": {"Entity": table}}, "Property": col}}


def proj(ref: str, label: str | None = None) -> dict:
    """A field well entry. 'table.column' is a column; anything else is a measure."""
    is_col = ref.split(".")[0] in {*TABLES, "dim_bridge"}
    out = {"field": cfield(ref) if is_col else mfield(ref), "queryRef": ref if is_col else f"_Measures.{ref}",
           "nativeQueryRef": ref.split(".")[1] if is_col else ref}
    if is_col:
        out["active"] = True
    if label:
        out["displayName"] = label
    return out


def frame(alt: str, title: str | None = None, fill: str = "#FFFFFF", shadow: bool = False) -> dict:
    out = {"general": [{"properties": {"altText": lit(alt)}}],
           "background": [{"properties": {"show": lit(True), "color": colour(fill), "transparency": lit(0)}}],
           "border": [{"properties": {"show": lit(True), "color": colour("#E8EDEE"), "radius": lit(6)}}],
           "title": [{"properties": {"show": lit(bool(title)), **({"text": lit(title), "fontColor": colour(BLUE), "fontSize": lit(12), "bold": lit(True)} if title else {})}}]}
    if shadow:
        out["dropShadow"] = [{"properties": {"show": lit(True), "shadowBlur": lit(8), "color": colour("#000000"), "transparency": lit(88)}}]
    return out


AXES = {"categoryAxis": [{"properties": {"show": lit(True), "showAxisTitle": lit(False), "gridlineStyle": lit("none")}}],
        "valueAxis": [{"properties": {"show": lit(True), "showAxisTitle": lit(False), "gridlineShow": lit(False), "labelDisplayUnits": lit(1)}}]}


def span(first: int, last: int) -> tuple[float, float]:
    """x position and width of a visual covering grid columns first to last (0 to 3)."""
    return GRID_X[first], GRID_X[last] + GRID_W - GRID_X[first]


class Page:
    def __init__(self, title: str):
        self.title, self.id, self.count = title, short("page", title), 0
        write(REPORT / "definition/pages" / self.id / "page.json", {
            "$schema": f"{SCHEMA}/item/report/definition/page/2.0.0/schema.json", "name": self.id, "displayName": title,
            "displayOption": "FitToPage", "height": 900, "width": 1600,
            "objects": {"background": [{"properties": {"color": colour("#F3F2F1"), "transparency": lit(0)}}]}})
        run = lambda text, size, col, bold: {"value": text, "textStyle": {"fontSize": size, "color": col,
               "fontFamily": "Segoe UI Semibold, wf_segoe-ui_semibold, helvetica, arial, sans-serif" if bold else "Segoe UI, wf_segoe-ui_normal, helvetica, arial, sans-serif", **({"fontWeight": "bold"} if bold else {})}}
        self.add("textbox", (0, 0, 1600, 70), objects={"general": [{"properties": {"paragraphs": [{"textRuns": [
            run("   " + NAME, "20px", "#FFFFFF", True), run("   " + title, "14px", "#DEEFFF", False)], "horizontalTextAlignment": "left"}]}}]},
            box={"background": [{"properties": {"show": lit(True), "color": colour(BLUE), "transparency": lit(0)}}]})

    def add(self, kind, box_xywh, wells=None, objects=None, box=None, extra=None, sort=None):
        self.count += 1
        name = short("visual", self.title, str(self.count))
        x, y, w, h = box_xywh
        visual = {"visualType": kind}
        if wells:
            visual["query"] = {"queryState": {k: {"projections": v} for k, v in wells.items()}}
            if sort:
                field, direction = sort
                visual["query"]["sortDefinition"] = {"sort": [{"field": proj(field)["field"], "direction": direction}], "isDefaultSort": False}
        if objects:
            visual["objects"] = objects
        if box:
            visual["visualContainerObjects"] = box
        extra = dict(extra or {})
        if "syncGroup" in extra:
            visual["syncGroup"] = extra.pop("syncGroup")
        visual["drillFilterOtherVisuals"] = True
        write(REPORT / "definition/pages" / self.id / "visuals" / name / "visual.json", {
            "$schema": f"{SCHEMA}/item/report/definition/visualContainer/2.5.0/schema.json", "name": name,
            "position": {"x": x, "y": y, "z": 1000 + self.count, "width": w, "height": h, "tabOrder": 1000 + self.count},
            "visual": visual, **extra})

    def slicers(self, *fields, grid=False):
        labels = {"dim_release.release_label": "Release", "dim_trust.sector": "Sector", "dim_trust.trust_type": "Trust Type", "dim_trust.region": "Region"}
        for i, ref in enumerate(fields or labels):
            objects = {"data": [{"properties": {"mode": lit("Dropdown")}}],
                       "header": [{"properties": {"show": lit(True), "text": lit(labels[ref])}}]}
            if ref == "dim_release.release_label":
                # One release at a time: a full year and a part year must not be mixed.
                objects["selection"] = [{"properties": {"strictSingleSelect": lit(True)}}]
                objects["general"] = [{"properties": {"filter": {"filter": {"Version": 2, "From": [{"Name": "d", "Entity": "dim_release", "Type": 0}],
                    "Where": [{"Condition": {"In": {"Expressions": [{"Column": {"Expression": {"SourceRef": {"Source": "d"}}, "Property": "release_label"}}],
                                                    "Values": [[lit(DEFAULT_RELEASE)["expr"]]]}}}]}}}}]
            x, w = span(i, i) if grid else (10 + i * 230, 220)
            self.add("slicer", (x, 85, w, 65), {"Values": [proj(ref, labels[ref])]}, objects,
                     {"general": [{"properties": {"altText": lit(f"Slicer: {labels[ref]}. Applies to every page.")}}]},
                     {"syncGroup": {"groupName": labels[ref], "fieldChanges": True, "filterChanges": True}})

    def card(self, slot, measure_name, label, alt, rag=False, y=165, grid=False):
        x, w = span(slot, slot) if grid else [(10, 380), (400, 380), (790, 380), (1180, 410)][slot]
        text, fill = ("[England Productivity RAG Text Colour]", "[England Productivity RAG Colour]") if rag else (BLUE, "#FFFFFF")
        self.add("cardVisual", (x, y, w, 130), {"Data": [proj(measure_name, label)]},
                 {"value": [{"properties": {"fontColor": colour(text), "fontSize": lit(22)}}],
                  "label": [{"properties": {"fontColor": colour(text), "fontSize": lit(11)}}]},
                 frame(alt, fill=fill, shadow=True))

    def chart(self, kind, xywh, category, series, title, alt, sort=None, extra=None, labels=True):
        """series: list of (measure, label, colour)."""
        fills = [{"properties": {"fill": colour(c)}, **({"selector": {"metadata": f"_Measures.{m}"}} if len(series) > 1 else {})} for m, _, c in series]
        objects = {"dataPoint": fills, **AXES, "labels": [{"properties": {"show": lit(labels)}}],
                   "legend": [{"properties": {"show": lit(len(series) > 1), "position": lit("Top")}}]}
        if kind == "lineChart":
            objects["lineStyles"] = [{"properties": {"showMarker": lit(True), "strokeWidth": lit(3)}}]
        self.add(kind, xywh, {"Category": [proj(category)], "Y": [proj(m, l) for m, l, _ in series]}, objects, frame(alt, title), extra, sort)

    def matrix(self, xywh, rows, values, title, alt, sort=None, rag=None, total=False):
        objects = {"columnHeaders": [{"properties": {"fontColor": colour("#FFFFFF"), "backColor": colour(BLUE), "wordWrap": lit(True)}}],
                   "grid": [{"properties": {"gridVertical": lit(False)}}],
                   "subTotals": [{"properties": {"rowSubtotals": lit(total)}}]}
        if rag:  # colour one value column by status, as the companion report's cards do
            objects["values"] = [{"properties": {"backColor": colour("[Trust Productivity RAG Colour]"), "fontColor": colour("[Trust Productivity RAG Text Colour]")},
                                  "selector": {"data": [{"dataViewWildcard": {"matchingOption": 1}}], "metadata": f"_Measures.{rag}"}}]
        self.add("pivotTable", xywh, {"Rows": [proj(*rows)], "Values": [proj(*v) for v in values]}, objects, frame(alt, title), None, sort)

    def note(self, xywh, heading, paragraphs):
        style = lambda size, bold: {"fontSize": size, "color": BLUE if bold else "#231F20", "fontFamily": "Segoe UI, wf_segoe-ui_normal, helvetica, arial, sans-serif", **({"fontWeight": "bold"} if bold else {})}
        body = [{"textRuns": [{"value": heading, "textStyle": style("12pt", True)}]}]
        body += [{"textRuns": [{"value": p, "textStyle": style("11pt", False)}]} for p in paragraphs]
        self.add("textbox", xywh, objects={"general": [{"properties": {"paragraphs": body}}]}, box=frame(heading))


def top_ten(rank: str) -> dict:
    side = lambda kind, n: {"Comparison": {"ComparisonKind": kind, "Left": {"Measure": {"Expression": {"SourceRef": {"Source": "m"}}, "Property": rank}}, "Right": {"Literal": {"Value": f"{n}L"}}}}
    # Rank between 1 and 10. The lower bound drops trusts with no estimate (blank reads as 0).
    return {"filterConfig": {"filters": [{"name": short("filter", rank), "field": mfield(rank), "type": "Advanced", "filter": {
        "Version": 2, "From": [{"Name": "m", "Entity": "_Measures", "Type": 0}],
        "Where": [{"Condition": {"And": {"Left": side(2, 1), "Right": side(4, 10)}}}]}}]}}


THREE = [("Activity", BLUE), ("Resource", ORANGE), ("Productivity", GREEN)]


def trio(pattern: str) -> list[tuple]:
    return [(pattern.format(n), f"{n} growth", c) for n, c in THREE]


def build_report() -> None:
    pages = []
    p = Page("Executive Summary"); pages.append(p); p.slicers(grid=True)
    p.card(0, "England Productivity Label", "England productivity growth (official)", "KPI card: England productivity growth against the 2% national target, coloured by status.", rag=True, grid=True)
    p.card(1, "England Activity Growth %", "England activity growth (official)", "KPI card: England cost-weighted activity growth.", grid=True)
    p.card(2, "England Resource Growth %", "England real-terms resource growth (official)", "KPI card: England real-terms resource growth.", grid=True)
    p.card(3, "Trusts Improved Label", "Trusts with rising productivity", "KPI card: number of trusts with rising productivity out of all trusts in the selection.", grid=True)
    p.chart("clusteredBarChart", (GRID_X[0], 310, span(0, 1)[1], 320), "dim_trust.sector", [("Median Productivity Growth %", "Median productivity growth", BLUE)],
            "Median trust productivity growth by sector", "Bar chart: median trust productivity growth by sector.", ("Median Productivity Growth %", "Descending"))
    p.add("donutChart", (GRID_X[3], 645, GRID_W, 245), {"Y": [proj("Trusts Improved", "Improved"), proj("Trusts Flat or Falling", "Flat or falling")]},
          {"legend": [{"properties": {"show": lit(True), "position": lit("Bottom")}}],
           "labels": [{"properties": {"show": lit(True), "labelStyle": lit("Data value, percent of total")}}],
           "dataPoint": [{"properties": {"fill": colour(c)}, "selector": {"metadata": f"_Measures.{m}"}} for m, c in (("Trusts Improved", GREEN), ("Trusts Flat or Falling", RED))]},
          frame("Donut chart: trusts with rising productivity versus flat or falling.", "Trusts improving versus not"))
    p.chart("clusteredBarChart", (GRID_X[2], 310, span(2, 3)[1], 320), "dim_trust.region", [("Median Productivity Growth %", "Median productivity growth", BRIGHT)],
            "Median trust productivity growth by region", "Bar chart: median trust productivity growth by region.", ("Median Productivity Growth %", "Descending"))
    p.chart("lineChart", (GRID_X[0], 645, span(0, 2)[1], 245), "dim_month.month_label", trio("England {} Growth YTD %"),
            "England year-to-date growth by month (cumulative)", "Line chart: England year-to-date activity, resource and productivity growth by month.", labels=False)

    p = Page("Productivity Drivers"); pages.append(p); p.slicers()
    p.add("waterfallChart", (10, 165, 780, 350), {"Category": [proj("dim_bridge.step")], "Y": [proj("Growth Bridge pp", "Growth")]},
          {"sentimentColors": [{"properties": {"increaseFill": colour(GREEN), "decreaseFill": colour(RED), "totalFill": colour(BLUE)}}],
           **AXES, "labels": [{"properties": {"show": lit(True)}}], "legend": [{"properties": {"show": lit(False)}}]},
          frame("Waterfall chart: England activity growth, less the effect of resource growth, giving productivity growth.", "England bridge: activity growth to productivity growth (total)"))
    p.chart("clusteredColumnChart", (800, 165, 790, 350), "fact_official_benchmark.benchmark_name", trio("Provider Type {} Growth %"),
            "Official growth rates by provider type", "Column chart: official activity, resource and productivity growth by provider type.")
    p.chart("clusteredBarChart", (10, 525, 780, 365), "fact_official_benchmark.benchmark_name",
            [("Regional Activity Growth %", "Activity growth", BLUE), ("Regional Resource Growth %", "Resource growth", ORANGE), ("Regional Productivity Growth %", "Productivity growth", GREEN)],
            "Official growth rates by region", "Bar chart: official activity, resource and productivity growth by region.", ("Regional Productivity Growth %", "Descending"))
    p.matrix((800, 525, 790, 365), ("dim_trust.organisation_name", "Trust"),
             [("Avg Activity Growth %", "Activity"), ("Avg Resource Growth %", "Resource"), ("Avg Productivity Growth %", "Productivity")],
             "Growth by trust", "Matrix: activity, resource and productivity growth for each trust.", ("Avg Productivity Growth %", "Descending"), rag="Avg Productivity Growth %")

    p = Page("Resource Growth Comparison"); pages.append(p); p.slicers()
    p.card(0, "Lower Group Productivity %", "Average productivity: lower resource growth", "KPI card: average productivity growth in the lower resource growth group.")
    p.card(1, "Higher Group Productivity %", "Average productivity: higher resource growth", "KPI card: average productivity growth in the higher resource growth group.")
    p.card(2, "Group Gap pp", "Gap on averages", "KPI card: gap between the group averages in percentage points.")
    p.card(3, "Median Group Gap pp", "Gap on medians", "KPI card: gap between the group medians in percentage points.")
    p.chart("clusteredColumnChart", (10, 310, 780, 320), "fact_productivity.resource_growth_group", trio("Median {} Growth %"),
            "Median growth by resource growth group", "Column chart: median activity, resource and productivity growth for each resource growth group.")
    p.chart("lineChart", (800, 310, 790, 320), "dim_month.month_label",
            [("Lower Group Productivity YTD %", "Lower resource growth", BLUE), ("Higher Group Productivity YTD %", "Higher resource growth", ORANGE)],
            "Average productivity growth by group, year to date", "Line chart: year-to-date average productivity growth for each resource growth group.", labels=False)
    p.matrix((10, 645, 780, 245), ("dim_trust.sector", "Sector"),
             [("Total Trusts", "Trusts"), ("Lower Group Median %", "Lower group median"), ("Higher Group Median %", "Higher group median"), ("Median Group Gap pp", "Gap")],
             "Group comparison within each sector", "Matrix: median productivity growth for each resource growth group within each sector.", total=True)
    p.note((800, 645, 790, 245), "How to read this page", [
        "Trusts are ranked by real-terms resource growth and split into two halves across England.",
        "The gap is partly mathematical. Productivity is activity growth divided by resource growth, so lower resource growth lifts productivity even when activity does not change.",
        "The gap does not show that spending less causes better productivity. Resource growth measures what trusts used, not the funding they were given."])

    p = Page("Trust Benchmarking"); pages.append(p); p.slicers()
    for y, rank, c, direction, word in ((165, "Productivity Rank High", GREEN, "Descending", "highest"), (530, "Productivity Rank Low", RED, "Ascending", "lowest")):
        p.chart("clusteredBarChart", (10, y, 780, 355 if y == 165 else 360), "dim_trust.organisation_name", [("Avg Productivity Growth %", "Productivity growth", c)],
                f"Ten {word} trusts by productivity growth", f"Bar chart: the ten trusts with the {word} productivity growth.", ("Avg Productivity Growth %", direction), top_ten(rank))
    p.matrix((800, 165, 790, 725), ("dim_trust.organisation_name", "Trust"),
             [("Avg Productivity Growth %", "Productivity"), ("Sector Median Productivity %", "Sector median"), ("Productivity vs Sector Median pp", "Difference"), ("Data Flag", "NHS England note")],
             "Trust productivity growth against sector median", "Matrix: each trust's productivity growth against its sector median, with data quality flags.", ("Productivity vs Sector Median pp", "Descending"), rag="Avg Productivity Growth %")

    p = Page("Data Coverage and Method"); pages.append(p)
    p.matrix((10, 85, 780, 230), ("dim_release.release_label", "Release"),
             [("Total Trusts", "Trusts"), ("Trusts Flagged", "Trusts with data notes"), ("Trusts Meeting 2% Target", "Trusts at 2% or more"), ("Max Formula Difference pp", "Largest formula difference")],
             "Coverage and checks by release", "Matrix: trust count, flagged trusts and formula check for each release.")
    p.chart("clusteredColumnChart", (800, 85, 790, 400), "dim_release.release_label",
            [("England Productivity Growth %", "England (official)", BLUE), ("Median Productivity Growth %", "Median trust", BRIGHT), ("Avg Productivity Growth %", "Average trust", ORANGE)],
            "Why the measures differ: official total, median and average", "Column chart: official England productivity growth beside the median and average trust, by release.")
    p.note((10, 330, 780, 560), "Method", [
        "Source: NHS England Digital, NHS Productivity Growth Estimates. March 2026 Final Revised, published 13/08/2026, and August 2026, published 10/12/2026.",
        "Formula: (1 + activity growth) / (1 + real-terms resource growth) - 1. Published figures are rounded, so small differences are expected.",
        "Year to date: each month is cumulative and compares with the same months a year earlier. Cards and tables use the latest month in the release.",
        "England, region and provider type figures are NHS England's own totals. They do not change with the sector, trust type or region slicers.",
        "Trust averages and medians count every trust equally, whatever its size.",
        "Status colours: green at 2% or more, amber from 0% to 2%, red below 0%. The 2% is the national target in the 10 Year Health Plan. It is not a target set for each trust.",
        "Sector, region and trust type come from the NHS Trust Financial Analytics project. NHS England's provider types group trusts differently."])
    p.note((800, 500, 790, 390), "Limits", [
        "The two releases cover different periods. The 2026/27 figures cover five months, include provisional data and will be revised.",
        "NHS England advises caution where a trust has a data note. Several of the largest rises and falls may reflect recording changes.",
        "Productivity here covers the volume of care against resources used. It does not measure quality, outcomes or access.",
        "The results describe patterns between trusts. They do not show cause and effect.",
        "Independent analysis of public data by Teslim Uthman Adeyanju."])

    d = REPORT / "definition"
    write(d / "pages/pages.json", {"$schema": f"{SCHEMA}/item/report/definition/pagesMetadata/1.0.0/schema.json", "pageOrder": [p.id for p in pages], "activePageName": pages[0].id})
    write(d / "version.json", {"$schema": f"{SCHEMA}/item/report/definition/versionMetadata/1.0.0/schema.json", "version": "2.0.0"})
    imported = {"visual": "2.5.0", "report": "3.0.0", "page": "2.0.0"}
    write(d / "report.json", {"$schema": f"{SCHEMA}/item/report/definition/report/3.0.0/schema.json",
        "themeCollection": {"baseTheme": {"name": "CY26SU02", "reportVersionAtImport": imported, "type": "SharedResources"},
                            "customTheme": {"name": "NHSTheme", "reportVersionAtImport": imported, "type": "RegisteredResources"}},
        "resourcePackages": [
            {"name": "SharedResources", "type": "SharedResources", "items": [{"name": "CY26SU02", "path": "BaseThemes/CY26SU02.json", "type": "BaseTheme"}]},
            {"name": "RegisteredResources", "type": "RegisteredResources", "items": [{"name": "NHSTheme", "path": "NHSTheme.json", "type": "CustomTheme"}]}],
        "settings": {"useStylableVisualContainerHeader": True, "exportDataMode": "AllowSummarized", "defaultDrillFilterOtherVisuals": True,
                     "allowChangeFilterTypes": True, "useEnhancedTooltips": True, "useDefaultAggregateDisplayName": True}})
    for source, target in (("NHSTheme", "RegisteredResources"), ("CY26SU02", "SharedResources/BaseThemes")):
        dest = REPORT / "StaticResources" / target
        dest.mkdir(parents=True, exist_ok=True)
        shutil.copy(HERE / "theme" / f"{source}.json", dest)
    write(REPORT / "definition.pbir", {"$schema": f"{SCHEMA}/item/report/definitionProperties/2.0.0/schema.json", "version": "4.0",
          "datasetReference": {"byPath": {"path": f"../{NAME}.SemanticModel"}}})
    platform(REPORT, "Report")


def build_measure_guide() -> None:
    out = ["# DAX Measures: NHS Productivity vs Funding", "",
           f"All {len(MEASURES)} measures live in the `_Measures` table. This file is generated by `build_pbip.py`. "
           "The exact definitions are in [`dax/_Measures.tmdl`](dax/_Measures.tmdl).", "",
           "Trust measures filter to one release and its latest year-to-date month inside `CALCULATE`. This matters because year-to-date months overlap: "
           "averaging them would be like adding a March cumulative balance to a February one.", ""]
    family = None
    for fam, name, dax, _, note in MEASURES:
        if fam != family:
            out += [f"## {fam}", ""]
            family = fam
        out += [f"### {name}", "", note, "", "```dax", f"{name} =", dax, "```", ""]
    write(HERE / "dax_measures.md", "\n".join(out))


if __name__ == "__main__":
    with (HERE / "data" / "dim_release.csv").open(encoding="utf-8") as stream:
        DEFAULT_RELEASE = next(r["release_label"] for r in csv.DictReader(stream) if r["latest_month_number"] == "12")
    # Generated folders only: clear them so renamed pages or tables leave nothing behind.
    for generated in (REPORT / "definition", MODEL / "definition"):
        shutil.rmtree(generated, ignore_errors=True)
    build_model()
    build_report()
    build_measure_guide()
    write(PROJECT / f"{NAME}.pbip", {"$schema": f"{SCHEMA}/pbip/pbipProperties/1.0.0/schema.json", "version": "1.0",
          "artifacts": [{"report": {"path": f"{NAME}.Report"}}], "settings": {"enableAutoRecovery": True}})
    print(f"Built {len(MEASURES)} measures and {len(list(REPORT.glob('definition/pages/*/page.json')))} pages")
