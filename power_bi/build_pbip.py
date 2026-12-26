"""Generate the source-controlled PBIP report and semantic model."""
from __future__ import annotations

import json
import shutil
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PROJECT = ROOT / "power_bi" / "NHS Productivity vs Funding"
REPORT = PROJECT / "NHS Productivity vs Funding.Report"
MODEL = PROJECT / "NHS Productivity vs Funding.SemanticModel"
PAGES = REPORT / "definition" / "pages"
TABLE = "vw_trust_productivity"


def uid() -> str:
    return uuid.uuid4().hex[:20]


def write_json(path: Path, value: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2) + "\n", encoding="utf-8")


def main() -> None:
    PAGES.mkdir(parents=True, exist_ok=True)
    for old_page in PAGES.iterdir():
        if old_page.is_dir():
            shutil.rmtree(old_page)
    write_json(PROJECT / "NHS Productivity vs Funding.pbip", {
        "$schema": "https://developer.microsoft.com/json-schemas/fabric/pbip/pbipProperties/1.0.0/schema.json",
        "version": "1.0", "artifacts": [{"report": {"path": "NHS Productivity vs Funding.Report"}}],
        "settings": {"enableAutoRecovery": True},
    })
    write_json(REPORT / "definition.pbir", {
        "$schema": "https://developer.microsoft.com/json-schemas/fabric/item/report/definitionProperties/2.0.0/schema.json",
        "version": "4.0", "datasetReference": {"byPath": {"path": "../NHS Productivity vs Funding.SemanticModel"}},
    })
    write_json(REPORT / "definition" / "report.json", {
        "$schema": "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/report/3.0.0/schema.json",
        "settings": {"useEnhancedTooltips": True, "defaultDrillFilterOtherVisuals": True},
    })
    write_json(REPORT / "definition" / "version.json", {"version": "2.0.0"})
    write_json(MODEL / "definition.pbism", {
        "$schema": "https://developer.microsoft.com/json-schemas/fabric/item/semanticModel/definitionProperties/1.0.0/schema.json",
        "version": "4.2", "settings": {},
    })
    write_json(MODEL / ".platform", {"$schema": "https://developer.microsoft.com/json-schemas/fabric/item/platformProperties/1.0.0/schema.json", "metadata": {"type": "SemanticModel"}, "config": {"version": "1.0"}})
    write_json(REPORT / ".platform", {"$schema": "https://developer.microsoft.com/json-schemas/fabric/item/platformProperties/1.0.0/schema.json", "metadata": {"type": "Report"}, "config": {"version": "1.0"}})

    fields = [
        ("release_id", "string", None), ("publication_date", "dateTime", "Long Date"),
        ("release_status", "string", None), ("period_start", "dateTime", "Long Date"),
        ("period_end", "dateTime", "Long Date"), ("financial_year", "string", None),
        ("ytd_month", "dateTime", "Long Date"), ("ytd_month_number", "int64", "0"),
        ("estimate_status", "string", None), ("ods_code", "string", None),
        ("trust_name", "string", None), ("trust_type", "string", None),
        ("activity_growth", "double", "0.0%;-0.0%;0.0%"), ("resource_growth", "double", "0.0%;-0.0%;0.0%"),
        ("productivity_growth", "double", "0.0%;-0.0%;0.0%"), ("implied_productivity_growth", "double", "0.0%;-0.0%;0.0%"),
        ("productivity_formula_error", "double", "0.000000"),
        ("resource_growth_rank", "int64", "0"), ("resource_growth_group", "string", None),
        ("notes", "string", None),
    ]
    model = ["model Model", "\tculture: en-US", "\tdefaultPowerBIDataSourceVersion: powerBI_V3", "\tsourceQueryCulture: en-GB", "\tdataAccessOptions", "\t\treturnErrorValuesAsNull", "", "\tannotation __PBI_TimeIntelligenceEnabled = 0", "", f"\tref table '{TABLE}'", "\tref table Measures", "\tref cultureInfo en-US", ""]
    expr = ["expression MySQLServer = \"127.0.0.1\"", "\tlineageTag: " + str(uuid.uuid4()), "", "expression Source =", '\t\tMySQL.Database(MySQLServer, "nhs_productivity", [ReturnSingleDatabase=true])', "\tlineageTag: " + str(uuid.uuid4()), "\tannotation PBI_ResultType = Table", ""]
    table = [f"table '{TABLE}'", "\tlineageTag: " + str(uuid.uuid4()), ""]
    for name, dtype, fmt in fields:
        table += [f"\tcolumn {name}", f"\t\tdataType: {dtype}"]
        if fmt:
            table.append(f"\t\tformatString: {fmt}")
        table += [f"\t\tsourceColumn: {name}", "\t\tsummarizeBy: none" if dtype in ("string", "dateTime") or name == "resource_growth_rank" else "\t\tsummarizeBy: average", "\t\tlineageTag: " + str(uuid.uuid4()), ""]
    table += ["\tpartition 'vw_trust_productivity' = m", "\t\tmode: import", "\t\tsource =", "\t\t\tlet", "\t\t\t\tSource = MySQL.Database(MySQLServer, \"nhs_productivity\", [ReturnSingleDatabase=true]),", "\t\t\t\tView = Source{[Name=\"vw_trust_productivity\", Kind=\"View\"]}[Data]", "\t\t\tin", "\t\t\t\tView", ""]
    measures = ["table Measures", "\tlineageTag: " + str(uuid.uuid4()), ""]
    release_defs = [
        ("2025/26 Final Revised", "2025_26_march_final_revised", 12),
        ("2026/27 August YTD", "2026_27_august_provisional", 5),
    ]
    for label, release_id, ytd_month in release_defs:
        safe = label.replace("/", " ")
        predicate = "'vw_trust_productivity'[release_id] = " + json.dumps(release_id) + f", 'vw_trust_productivity'[ytd_month_number] = {ytd_month}"
        definitions = [
            (f"{safe} Provider Count", f"CALCULATE(DISTINCTCOUNT('vw_trust_productivity'[ods_code]), {predicate})", "#,0"),
            (f"{safe} Average Productivity", f"CALCULATE(AVERAGE('vw_trust_productivity'[productivity_growth]), {predicate})", "0.0%;-0.0%;0.0%"),
            (f"{safe} Median Productivity", f"CALCULATE(MEDIAN('vw_trust_productivity'[productivity_growth]), {predicate})", "0.0%;-0.0%;0.0%"),
            (f"{safe} Average Activity", f"CALCULATE(AVERAGE('vw_trust_productivity'[activity_growth]), {predicate})", "0.0%;-0.0%;0.0%"),
            (f"{safe} Average Resources", f"CALCULATE(AVERAGE('vw_trust_productivity'[resource_growth]), {predicate})", "0.0%;-0.0%;0.0%"),
            (f"{safe} Productivity Group Gap", f"CALCULATE(AVERAGE('vw_trust_productivity'[productivity_growth]), {predicate}, 'vw_trust_productivity'[resource_growth_group] = {json.dumps('Lower resource growth')}) - CALCULATE(AVERAGE('vw_trust_productivity'[productivity_growth]), {predicate}, 'vw_trust_productivity'[resource_growth_group] = {json.dumps('Higher resource growth')})", "0.0%;-0.0%;0.0%"),
            (f"{safe} Trend Productivity", f"CALCULATE(AVERAGE('vw_trust_productivity'[productivity_growth]), 'vw_trust_productivity'[release_id] = {json.dumps(release_id)})", "0.0%;-0.0%;0.0%"),
            (f"{safe} Trend Activity", f"CALCULATE(AVERAGE('vw_trust_productivity'[activity_growth]), 'vw_trust_productivity'[release_id] = {json.dumps(release_id)})", "0.0%;-0.0%;0.0%"),
            (f"{safe} Trend Resources", f"CALCULATE(AVERAGE('vw_trust_productivity'[resource_growth]), 'vw_trust_productivity'[release_id] = {json.dumps(release_id)})", "0.0%;-0.0%;0.0%"),
        ]
        for measure_name, expression, format_string in definitions:
            measures += [f"\tmeasure '{measure_name}' = {expression}", f"\t\tformatString: {format_string}", "\t\tlineageTag: " + str(uuid.uuid4()), ""]
    (MODEL / "definition" / "model.tmdl").parent.mkdir(parents=True, exist_ok=True)
    (MODEL / "definition" / "model.tmdl").write_text("\n".join(model), encoding="utf-8")
    (MODEL / "definition" / "expressions.tmdl").write_text("\n".join(expr), encoding="utf-8")
    (MODEL / "definition" / "database.tmdl").write_text("database\n\tcompatibilityLevel: 1600\n", encoding="utf-8")
    culture = MODEL / "definition" / "cultures" / "en-US.tmdl"
    culture.parent.mkdir(parents=True, exist_ok=True)
    culture.write_text('cultureInfo en-US\n\n\tlinguisticMetadata =\n\t\t\t{\n\t\t\t  "Version": "1.0.0",\n\t\t\t  "Language": "en-US"\n\t\t\t}\n\t\tcontentType: json\n', encoding="utf-8")
    (MODEL / "definition" / "tables" / f"{TABLE}.tmdl").parent.mkdir(parents=True, exist_ok=True)
    (MODEL / "definition" / "tables" / f"{TABLE}.tmdl").write_text("\n".join(table), encoding="utf-8")
    (MODEL / "definition" / "tables" / "Measures.tmdl").write_text("\n".join(measures), encoding="utf-8")

    pages = [("summary", "2025/26 Final Revised", ["2025 26 Final Revised Provider Count", "2025 26 Final Revised Average Productivity", "2025 26 Final Revised Average Activity", "2025 26 Final Revised Average Resources", "2025 26 Final Revised Productivity Group Gap"], "2025 26 Final Revised"),
             ("comparison", "2026/27 August YTD provisional", ["2026 27 August YTD Provider Count", "2026 27 August YTD Average Productivity", "2026 27 August YTD Average Activity", "2026 27 August YTD Average Resources", "2026 27 August YTD Productivity Group Gap"], "2026 27 August YTD"),
             ("data_notes", "Data coverage", ["2025 26 Final Revised Provider Count", "2026 27 August YTD Provider Count"], None)]
    order = []
    for page_slug, title, cards, trend_prefix in pages:
        page = uid()
        order.append(page)
        page_dir = PAGES / page
        write_json(page_dir / "page.json", {"$schema": "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/page/2.0.0/schema.json", "name": page, "displayName": title, "displayOption": "FitToPage", "height": 720, "width": 1280})
        visual_names = []
        for index, measure_name in enumerate(cards):
            name = uid()
            visual_names.append(name)
            x = 28 + index * 245
            y = 70
            write_json(page_dir / "visuals" / name / "visual.json", {
                "$schema": "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/visualContainer/2.5.0/schema.json",
                "name": name, "position": {"x": x, "y": y, "z": index, "height": 150, "width": 225, "tabOrder": index},
                "visual": {"visualType": "cardVisual", "query": {"queryState": {"Data": {"projections": [{"field": {"Measure": {"Expression": {"SourceRef": {"Entity": "Measures"}}, "Property": measure_name}}, "queryRef": f"Measures.{measure_name}", "nativeQueryRef": measure_name}]}}}, "drillFilterOtherVisuals": True},
            })
        if trend_prefix:
            trend_measures = [f"{trend_prefix} Trend Productivity", f"{trend_prefix} Trend Activity", f"{trend_prefix} Trend Resources"]
            trend_name = uid()
            def measure_projection(measure_name: str) -> dict:
                return {"field": {"Measure": {"Expression": {"SourceRef": {"Entity": "Measures"}}, "Property": measure_name}}, "queryRef": f"Measures.{measure_name}", "nativeQueryRef": measure_name}
            month_projection = {"field": {"Column": {"Expression": {"SourceRef": {"Entity": TABLE}}, "Property": "ytd_month"}}, "queryRef": f"{TABLE}.ytd_month", "nativeQueryRef": "YTD month"}
            write_json(page_dir / "visuals" / trend_name / "visual.json", {
                "$schema": "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/visualContainer/2.5.0/schema.json",
                "name": trend_name, "position": {"x": 28, "y": 280, "z": 10, "height": 360, "width": 740, "tabOrder": 10},
                "visual": {"visualType": "lineChart", "query": {"queryState": {"Category": {"projections": [month_projection]}, "Y": {"projections": [measure_projection(m) for m in trend_measures]}}}, "drillFilterOtherVisuals": True},
            })
            group_name = uid()
            group_projection = {"field": {"Column": {"Expression": {"SourceRef": {"Entity": TABLE}}, "Property": "resource_growth_group"}}, "queryRef": f"{TABLE}.resource_growth_group", "nativeQueryRef": "Resource growth group"}
            write_json(page_dir / "visuals" / group_name / "visual.json", {
                "$schema": "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/visualContainer/2.5.0/schema.json",
                "name": group_name, "position": {"x": 800, "y": 280, "z": 11, "height": 360, "width": 450, "tabOrder": 11},
                "visual": {"visualType": "clusteredColumnChart", "query": {"queryState": {"Category": {"projections": [group_projection]}, "Y": {"projections": [measure_projection(f"{trend_prefix} Average Productivity")]}}}, "drillFilterOtherVisuals": True},
            })
        write_json(page_dir / "page.json", {"$schema": "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/page/2.0.0/schema.json", "name": page, "displayName": title, "displayOption": "FitToPage", "height": 720, "width": 1280, "visualInteractions": []})
    write_json(PAGES / "pages.json", {"$schema": "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/pagesMetadata/1.0.0/schema.json", "pageOrder": order, "activePageName": order[0]})


if __name__ == "__main__":
    main()
