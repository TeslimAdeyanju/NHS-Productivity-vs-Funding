"""Check whether published releases support the planned panel analysis.

The currently sourced series does not yet supply a multi-year trust panel.
This script reports coverage and exits without fitting an unsupported model.
"""

from __future__ import annotations

import csv
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
INPUT = ROOT / "data" / "processed" / "nhs_productivity_estimates.csv"


def main() -> None:
    if not INPUT.exists():
        raise SystemExit("Processed data is missing; run python python/ingest_nhs_productivity.py first")
    with INPUT.open(newline="", encoding="utf-8") as stream:
        rows = list(csv.DictReader(stream))
    annual = {
        (row["release_id"], row["financial_year"])
        for row in rows
        if row["ytd_month_number"] == "12" and row["estimate_status"] == "Final Revised"
    }
    print(f"Complete-year final-revised release/year pairs available: {len(annual)}")
    for release_id, financial_year in sorted(annual):
        print(f"  {release_id}: {financial_year}")
    if len({financial_year for _, financial_year in annual}) < 3:
        print("Panel controls and multi-year persistence are deferred: fewer than three comparable annual periods are available.")
        return
    print("Coverage threshold met. Define and review the panel specification before estimating models.")


if __name__ == "__main__":
    main()
