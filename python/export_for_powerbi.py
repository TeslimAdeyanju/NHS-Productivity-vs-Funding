"""Export the star-schema CSVs that the Power BI report imports.

Run after ingest_nhs_productivity.py. The layout mirrors the companion NHS Trust
Financial Analytics project: conformed dimensions (dim_*) around fact tables
(fact_*). Think of dim_trust as the entity list and fact_productivity as the
trial balance: one line per entity, per period, per published version.
"""
from __future__ import annotations

import csv
import re
from pathlib import Path

from openpyxl import load_workbook

from ingest_nhs_productivity import (
    PROCESSED_DIR, RAW_DIR, ROOT, TABLES, financial_month_number,
    load_manifest, parse_month_header, parse_number,
)

OUT = ROOT / "power_bi" / "data"
REFERENCE = ROOT / "data" / "reference" / "trust_reference.csv"
# Provider-type totals sit in Tables 2a to 2c, in the same metric order as 1a to 1c.
TYPE_TABLES = {metric: name.replace("Table 1", "Table 2") for metric, name in TABLES.items()}
METRICS = ("activity_growth", "resource_growth", "productivity_growth")
MONTH_LABELS = ["Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec", "Jan", "Feb", "Mar"]


def write(name: str, rows: list[dict]) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    with (OUT / name).open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    print(f"{name}: {len(rows)} rows")


def official_totals(source: dict) -> list[dict]:
    """Read NHS England's own England, region and provider-type growth rates.

    These are weighted totals (like a consolidated group result). They cannot be
    rebuilt by averaging trusts, because a simple average gives a small community
    trust the same weight as a large teaching hospital.
    """
    book = load_workbook(RAW_DIR / source["file_name"], read_only=True, data_only=True)
    found: dict[tuple, dict] = {}
    for tables in (TABLES, TYPE_TABLES):
        for metric, sheet in tables.items():
            grid = [list(row) for row in book[sheet].iter_rows(values_only=True)]
            by_type = tables is TYPE_TABLES
            header = next(row for row in grid if row and str(row[0]).strip() == ("Provider Type" if by_type else "ODS Code"))
            months = {i: parse_month_header(cell) for i, cell in enumerate(header) if parse_month_header(cell)}
            for row in grid[grid.index(header) + 1:]:
                if by_type:
                    name, level = str(row[0] or "").strip(), "Provider type"
                    # The block ends at the footnotes; "All Providers" repeats the England row.
                    if name not in {"Acute and Specialist", "Community", "Mental Health", "Ambulance"}:
                        continue
                else:
                    name, level = str(row[1] or "").strip(), str(row[2] or "").strip()
                    if level not in {"National", "Region"}:
                        continue
                for i, (_, month, _) in months.items():
                    value = parse_number(row[i], field=metric, location=f"{sheet} {name}")
                    if value is not None:
                        found.setdefault((level, name, financial_month_number(month)), {})[metric] = value
    book.close()
    rows = []
    for (level, name, month), values in found.items():
        if set(values) != set(METRICS):
            raise ValueError(f"Incomplete official total: {level} {name} month {month}")
        rows.append({"release_id": source["release_id"], "month_number": month, "benchmark_level": level,
                     "benchmark_name": name, **{m: values[m] for m in METRICS}})
    return rows


def main() -> None:
    with (PROCESSED_DIR / "nhs_productivity_estimates.csv").open(encoding="utf-8") as stream:
        estimates = list(csv.DictReader(stream))
    with REFERENCE.open(encoding="utf-8") as stream:
        reference = {row["org_code"]: row for row in csv.DictReader(stream)}

    # Trust names can change between releases: keep the most recently published one.
    names: dict[str, str] = {}
    for row in sorted(estimates, key=lambda r: r["publication_date"]):
        names[row["ods_code"]] = row["trust_name"]
    unmatched = sorted(set(names) - set(reference))
    if unmatched:
        raise ValueError(f"Trusts missing from {REFERENCE.name}: {unmatched}")
    write("dim_trust.csv", [
        {"org_code": code, "organisation_name": names[code],
         **{k: reference[code][k] for k in ("trust_type", "sector", "region")}}
        for code in sorted(names)])

    latest = {}
    for row in estimates:
        latest[row["release_id"]] = max(latest.get(row["release_id"], 0), int(row["ytd_month_number"]))

    sources = load_manifest()["records"]
    releases = []
    for order, source in enumerate(sorted(sources, key=lambda s: s["publication_date"]), start=1):
        rid = source["release_id"]
        year = next(r["financial_year"] for r in estimates if r["release_id"] == rid)
        month = latest[rid]
        period = "full year" if month == 12 else f"{month} months to {MONTH_LABELS[month - 1]}"
        releases.append({"release_id": rid, "release_label": f"{year} {period}", "financial_year": year,
                         "release_status": source["release_status"], "publication_date": source["publication_date"],
                         "latest_month_number": month, "release_order": order})
    write("dim_release.csv", releases)
    write("dim_month.csv", [{"month_number": i, "month_label": label} for i, label in enumerate(MONTH_LABELS, 1)])

    write("fact_productivity.csv", [{
        "release_id": r["release_id"], "org_code": r["ods_code"], "month_number": r["ytd_month_number"],
        "estimate_status": r["estimate_status"], **{m: r[m] for m in METRICS},
        "formula_error": r["productivity_formula_error"], "resource_growth_group": r["resource_growth_group"],
        # Year-to-date figures overlap, so only the latest month is a release's result.
        "is_latest": int(int(r["ytd_month_number"]) == latest[r["release_id"]]),
        # Table 1a note (4): NHS England flags a potential data issue for this trust.
        "is_flagged": int(bool(re.search(r"\(4\)", r["notes"]))),
    } for r in estimates])
    write("fact_official_benchmark.csv", [row for source in sources for row in official_totals(source)])


if __name__ == "__main__":
    main()
