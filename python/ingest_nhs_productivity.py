"""Download and normalize NHS England's trust-level productivity workbooks.

The NHS release reports YTD growth snapshots by trust. This loader preserves
each publication vintage and YTD month; it does not turn overlapping YTD
snapshots into monthly flows.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import re
import sys
import urllib.request
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any

try:
    from openpyxl import load_workbook
except ImportError as exc:  # pragma: no cover - exercised in user setup
    raise SystemExit("Install project dependencies first: python -m pip install -r requirements.txt") from exc


ROOT = Path(__file__).resolve().parents[1]
MANIFEST_PATH = ROOT / "data" / "source_manifest.json"
RAW_DIR = ROOT / "data" / "raw"
PROCESSED_DIR = ROOT / "data" / "processed"
OUTPUT_NAME = "nhs_productivity_estimates.csv"
QUALITY_NAME = "ingestion_quality_report.json"

TABLES = {
    "productivity_growth": "Table 1a",
    "activity_growth": "Table 1b",
    "resource_growth": "Table 1c",
}
EXPECTED_HEADERS = ("ODS Code", "Organisation Name", "Organisation Type")
MONTHS = {
    "Apr": 4,
    "May": 5,
    "Jun": 6,
    "Jul": 7,
    "Aug": 8,
    "Sep": 9,
    "Oct": 10,
    "Nov": 11,
    "Dec": 12,
    "Jan": 1,
    "Feb": 2,
    "Mar": 3,
}
HEADER_RE = re.compile(r"^([A-Za-z]{3})-(\d{2})(?:\s*\(([^)]+)\))?$")
OUTPUT_FIELDS = [
    "release_id",
    "publication_date",
    "release_status",
    "period_start",
    "period_end",
    "financial_year",
    "ytd_month",
    "ytd_month_number",
    "estimate_status",
    "ods_code",
    "trust_name",
    "trust_type",
    "productivity_growth",
    "activity_growth",
    "resource_growth",
    "implied_productivity_growth",
    "productivity_formula_error",
    "resource_growth_rank",
    "resource_growth_group",
    "notes",
    "source_file",
]


def parse_number(value: Any, *, field: str, location: str) -> float | None:
    if value is None or (isinstance(value, str) and not value.strip()):
        return None
    if isinstance(value, str):
        value = value.replace(",", "").strip()
    try:
        number = float(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"Non-numeric {field} at {location}: {value!r}") from exc
    if not math.isfinite(number):
        raise ValueError(f"Non-finite {field} at {location}: {value!r}")
    return number


def parse_month_header(value: Any) -> tuple[int, int, str] | None:
    if not isinstance(value, str):
        return None
    match = HEADER_RE.match(" ".join(value.split()))
    if not match:
        return None
    month_name, year_short, status = match.groups()
    month = MONTHS.get(month_name.title())
    if month is None:
        return None
    year = 2000 + int(year_short)
    return year, month, (status or "Unlabelled").strip()


def financial_year_for(year: int, month: int) -> str:
    start_year = year if month >= 4 else year - 1
    return f"{start_year}/{(start_year + 1) % 100:02d}"


def financial_month_number(month: int) -> int:
    return ((month - 4) % 12) + 1


def load_manifest() -> dict[str, Any]:
    return json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def download_sources(records: list[dict[str, Any]]) -> None:
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    for source in records:
        destination = RAW_DIR / source["file_name"]
        if destination.exists() and destination.stat().st_size > 0:
            print(f"Using cached source: {destination.relative_to(ROOT)}")
            continue
        request = urllib.request.Request(
            source["download_url"],
            headers={"User-Agent": "nhs-productivity-vs-funding/0.1 (public data analysis)"},
        )
        print(f"Downloading {source['release_id']} from NHS England Digital")
        with urllib.request.urlopen(request, timeout=60) as response, destination.open("wb") as output:
            while block := response.read(1024 * 1024):
                output.write(block)
        if destination.stat().st_size == 0:
            destination.unlink(missing_ok=True)
            raise RuntimeError(f"Downloaded empty file: {destination}")


def read_metric_table(workbook: Any, sheet_name: str, metric: str) -> dict[tuple[str, int, int], dict[str, Any]]:
    if sheet_name not in workbook.sheetnames:
        raise ValueError(f"Missing expected worksheet {sheet_name!r}; found {workbook.sheetnames}")
    worksheet = workbook[sheet_name]
    headers = list(next(worksheet.iter_rows(min_row=8, max_row=8, min_col=1, max_col=16, values_only=True)))
    if tuple(headers[:3]) != EXPECTED_HEADERS:
        raise ValueError(f"Unexpected columns in {sheet_name}: {headers[:3]!r}")

    month_columns: list[tuple[int, int, str, int]] = []
    for column in range(4, 16):
        parsed = parse_month_header(headers[column - 1])
        if parsed:
            year, month, status = parsed
            month_columns.append((year, month, status, column))
    if not month_columns:
        raise ValueError(f"No month columns found in {sheet_name}")

    values: dict[tuple[str, int, int], dict[str, Any]] = {}
    for row_num, row in enumerate(
        worksheet.iter_rows(min_row=9, max_row=worksheet.max_row, min_col=1, max_col=16, values_only=True),
        start=9,
    ):
        ods_code, trust_name, trust_type = row[:3]
        if not ods_code or str(trust_type).strip().casefold() != "provider":
            continue
        code = str(ods_code).strip().upper()
        notes = row[15]
        for year, month, status, column in month_columns:
            value = parse_number(
                row[column - 1],
                field=metric,
                location=f"{sheet_name}!row {row_num}, column {column}",
            )
            if value is None:
                continue
            key = (code, year, month)
            values[key] = {
                metric: value,
                "trust_name": str(trust_name).strip(),
                "trust_type": str(trust_type).strip(),
                "estimate_status": status,
                "notes": "" if notes is None else str(notes).strip(),
            }
    return values


def extract_release(source: dict[str, Any]) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    path = RAW_DIR / source["file_name"]
    if not path.exists():
        raise FileNotFoundError(f"Source missing: {path}. Run without --no-download or download it manually.")
    workbook = load_workbook(path, read_only=True, data_only=True)
    try:
        metrics = {
            name: read_metric_table(workbook, sheet, name)
            for name, sheet in TABLES.items()
        }
    finally:
        workbook.close()

    key_sets = {name: set(table) for name, table in metrics.items()}
    if not key_sets["productivity_growth"]:
        raise ValueError(f"No provider observations found in {path.name}")
    for metric, keys in key_sets.items():
        if keys != key_sets["productivity_growth"]:
            missing = sorted(key_sets["productivity_growth"] - keys)[:5]
            extra = sorted(keys - key_sets["productivity_growth"])[:5]
            raise ValueError(f"Provider/month keys differ in {metric}: missing={missing}, extra={extra}")

    rows: list[dict[str, Any]] = []
    max_formula_error = 0.0
    formula_checks = 0
    statuses: set[str] = set()
    month_keys: set[tuple[int, int]] = set()
    for key in sorted(key_sets["productivity_growth"]):
        ods_code, year, month = key
        product = metrics["productivity_growth"][key]
        activity = metrics["activity_growth"][key]
        resources = metrics["resource_growth"][key]
        if product["trust_name"] != activity["trust_name"] or product["trust_name"] != resources["trust_name"]:
            raise ValueError(f"Organisation names do not align for {ods_code}, {year}-{month:02d}")
        if len({product["estimate_status"], activity["estimate_status"], resources["estimate_status"]}) != 1:
            raise ValueError(f"Estimate statuses do not align for {ods_code}, {year}-{month:02d}")

        activity_growth = activity["activity_growth"]
        resource_growth = resources["resource_growth"]
        reported = product["productivity_growth"]
        implied = ((1 + activity_growth) / (1 + resource_growth) - 1) if resource_growth != -1 else None
        error = abs(reported - implied) if implied is not None else None
        if error is not None:
            formula_checks += 1
            max_formula_error = max(max_formula_error, error)
        statuses.add(product["estimate_status"])
        month_keys.add((year, month))
        rows.append({
            "release_id": source["release_id"],
            "publication_date": source["publication_date"],
            "release_status": source["release_status"],
            "period_start": source["period_start"],
            "period_end": source["period_end"],
            "financial_year": financial_year_for(year, month),
            "ytd_month": date(year, month, 1).strftime("%b-%Y"),
            "ytd_month_number": financial_month_number(month),
            "estimate_status": product["estimate_status"],
            "ods_code": ods_code,
            "trust_name": product["trust_name"],
            "trust_type": product["trust_type"],
            "productivity_growth": reported,
            "activity_growth": activity_growth,
            "resource_growth": resource_growth,
            "implied_productivity_growth": implied,
            "productivity_formula_error": error,
            "notes": product["notes"],
            "source_file": source["file_name"],
        })

    if max_formula_error > 0.002:
        raise ValueError(
            f"Published productivity does not reconcile to rounded activity/resource figures; "
            f"max error={max_formula_error:.6f} exceeds tolerance 0.002"
        )
    by_period: dict[tuple[int, int], list[dict[str, Any]]] = {}
    for row in rows:
        parsed_period = datetime.strptime(row["ytd_month"], "%b-%Y")
        by_period.setdefault((parsed_period.year, parsed_period.month), []).append(row)
    for period_rows in by_period.values():
        ranked = sorted(period_rows, key=lambda row: (row["resource_growth"], row["ods_code"]))
        split_at = len(ranked) // 2
        for index, row in enumerate(ranked, start=1):
            row["resource_growth_rank"] = index
            row["resource_growth_group"] = "Lower resource growth" if index <= split_at else "Higher resource growth"

    metadata = {
        "release_id": source["release_id"],
        "publication_url": source["publication_url"],
        "download_url": source["download_url"],
        "publication_date": source["publication_date"],
        "release_status": source["release_status"],
        "period_start": source["period_start"],
        "period_end": source["period_end"],
        "source_file": source["file_name"],
        "source_sha256": sha256_file(path),
        "observations": len(rows),
        "provider_count": len({row["ods_code"] for row in rows}),
        "ytd_snapshots": len(month_keys),
        "first_ytd_period": min(month_keys),
        "last_ytd_period": max(month_keys),
        "estimate_statuses": sorted(statuses),
        "formula_checks": formula_checks,
        "maximum_formula_error": max_formula_error,
        "formula_tolerance": 0.002,
    }
    return rows, metadata


def write_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=OUTPUT_FIELDS)
        writer.writeheader()
        writer.writerows(rows)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--no-download", action="store_true", help="Process source files already in data/raw")
    args = parser.parse_args()

    manifest = load_manifest()
    sources = manifest["records"]
    if not args.no_download:
        download_sources(sources)

    all_rows: list[dict[str, Any]] = []
    release_reports: list[dict[str, Any]] = []
    for source in sources:
        rows, report = extract_release(source)
        all_rows.extend(rows)
        release_reports.append(report)
        print(
            f"{source['release_id']}: {report['provider_count']} providers × "
            f"{report['ytd_snapshots']} YTD snapshots = {report['observations']} rows; "
            f"formula max error {report['maximum_formula_error']:.6f}"
        )

    key_fields = ("release_id", "ods_code", "ytd_month")
    keys = [tuple(row[field] for field in key_fields) for row in all_rows]
    if len(keys) != len(set(keys)):
        raise ValueError("Duplicate release/trust/YTD observations in combined output")

    output = PROCESSED_DIR / OUTPUT_NAME
    write_csv(output, all_rows)
    quality = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "source_access_date": manifest.get("access_date"),
        "source_manifest": str(MANIFEST_PATH.relative_to(ROOT)),
        "output_file": str(output.relative_to(ROOT)),
        "row_count": len(all_rows),
        "release_reports": release_reports,
    }
    (PROCESSED_DIR / QUALITY_NAME).write_text(json.dumps(quality, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {output.relative_to(ROOT)} ({len(all_rows)} rows)")
    print(f"Wrote {(PROCESSED_DIR / QUALITY_NAME).relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (OSError, ValueError, KeyError) as exc:
        print(f"Ingestion failed: {exc}", file=sys.stderr)
        raise SystemExit(1) from exc
