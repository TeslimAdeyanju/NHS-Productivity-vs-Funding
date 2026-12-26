"""Load the normalized estimate CSV into the project's MySQL star schema."""

from __future__ import annotations

import csv
import calendar
import json
import os
import sys
from datetime import date, datetime
from pathlib import Path

try:
    import mysql.connector
except ImportError as exc:  # pragma: no cover - exercised in user setup
    raise SystemExit("Install project dependencies first: python -m pip install -r requirements.txt") from exc


ROOT = Path(__file__).resolve().parents[1]
CSV_PATH = ROOT / "data" / "processed" / "nhs_productivity_estimates.csv"
QUALITY_PATH = ROOT / "data" / "processed" / "ingestion_quality_report.json"
MANIFEST_PATH = ROOT / "data" / "source_manifest.json"


def required_env(name: str) -> str:
    value = os.getenv(name)
    if not value:
        raise ValueError(f"Required environment variable is not set: {name}")
    return value


def mysql_password() -> str:
    password_file = os.getenv("MYSQL_PASSWORD_FILE")
    if password_file:
        return Path(password_file).read_text(encoding="utf-8").rstrip("\r\n")
    return required_env("MYSQL_PASSWORD")


def load() -> int:
    if not CSV_PATH.exists() or not QUALITY_PATH.exists():
        raise FileNotFoundError("Run python python/ingest_nhs_productivity.py before loading MySQL")
    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    source_by_id = {record["release_id"]: record for record in manifest["records"]}
    quality = json.loads(QUALITY_PATH.read_text(encoding="utf-8"))
    hashes = {report["release_id"]: report["source_sha256"] for report in quality["release_reports"]}

    connection = mysql.connector.connect(
        host=os.getenv("MYSQL_HOST", "127.0.0.1"),
        port=int(os.getenv("MYSQL_PORT", "3306")),
        user=required_env("MYSQL_USER"),
        password=mysql_password(),
        database=required_env("MYSQL_DATABASE"),
    )
    cursor = connection.cursor()
    inserted = 0
    try:
        with CSV_PATH.open(newline="", encoding="utf-8") as stream:
            rows = list(csv.DictReader(stream))

        for row in rows:
            source = source_by_id[row["release_id"]]
            cursor.execute(
                """INSERT INTO dim_trust (ods_code, trust_name, trust_type)
                   VALUES (%s, %s, %s)
                   ON DUPLICATE KEY UPDATE trust_name=VALUES(trust_name), trust_type=VALUES(trust_type)""",
                (row["ods_code"], row["trust_name"], row["trust_type"]),
            )
            ytd_date = datetime.strptime(row["ytd_month"], "%b-%Y").date()
            ytd_date = ytd_date.replace(day=calendar.monthrange(ytd_date.year, ytd_date.month)[1])
            period_key = ytd_date.strftime("%Y-%m")
            cursor.execute(
                """INSERT INTO dim_period (period_key, financial_year, ytd_month, ytd_month_number)
                   VALUES (%s, %s, %s, %s)
                   ON DUPLICATE KEY UPDATE financial_year=VALUES(financial_year),
                     ytd_month=VALUES(ytd_month), ytd_month_number=VALUES(ytd_month_number)""",
                (period_key, row["financial_year"], ytd_date, int(row["ytd_month_number"])),
            )
            if row["release_id"] not in source_by_id:
                raise ValueError(f"Release missing from manifest: {row['release_id']}")
            cursor.execute(
                """INSERT INTO dim_release
                   (release_id, publication_date, release_status, period_start, period_end,
                    source_file, source_sha256, publication_url, download_url)
                   VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
                   ON DUPLICATE KEY UPDATE publication_date=VALUES(publication_date),
                     release_status=VALUES(release_status), period_start=VALUES(period_start),
                     period_end=VALUES(period_end), source_file=VALUES(source_file),
                     source_sha256=VALUES(source_sha256), publication_url=VALUES(publication_url),
                     download_url=VALUES(download_url)""",
                (
                    row["release_id"], source["publication_date"], source["release_status"],
                    source["period_start"], source["period_end"], source["file_name"],
                    hashes[row["release_id"]], source["publication_url"], source["download_url"],
                ),
            )
            cursor.execute(
                """INSERT INTO fact_productivity_estimate
                   (release_id, ods_code, period_key, estimate_status, productivity_growth,
                    activity_growth, resource_growth, implied_productivity_growth,
                    productivity_formula_error, resource_growth_rank, resource_growth_group, notes)
                   VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                   ON DUPLICATE KEY UPDATE estimate_status=VALUES(estimate_status),
                     productivity_growth=VALUES(productivity_growth),
                     activity_growth=VALUES(activity_growth), resource_growth=VALUES(resource_growth),
                     implied_productivity_growth=VALUES(implied_productivity_growth),
                     productivity_formula_error=VALUES(productivity_formula_error),
                     resource_growth_rank=VALUES(resource_growth_rank),
                     resource_growth_group=VALUES(resource_growth_group), notes=VALUES(notes)""",
                (
                    row["release_id"], row["ods_code"], period_key, row["estimate_status"],
                    row["productivity_growth"] or None, row["activity_growth"] or None,
                    row["resource_growth"] or None, row["implied_productivity_growth"] or None,
                    row["productivity_formula_error"] or None, int(row["resource_growth_rank"]),
                    row["resource_growth_group"], row["notes"] or None,
                ),
            )
            inserted += 1
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        cursor.close()
        connection.close()
    return inserted


if __name__ == "__main__":
    try:
        count = load()
        print(f"Loaded or refreshed {count} trust/YTD estimate rows in MySQL")
    except (OSError, ValueError, KeyError, mysql.connector.Error) as exc:
        print(f"MySQL load failed: {exc}", file=sys.stderr)
        raise SystemExit(1) from exc
