"""Summarize published trust-level estimates for a selected source vintage."""

from __future__ import annotations

import argparse
import csv
import statistics
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
INPUT = ROOT / "data" / "processed" / "nhs_productivity_estimates.csv"
OUTPUT_DIR = ROOT / "analysis" / "outputs"


def percentile(values: list[float], fraction: float) -> float:
    ordered = sorted(values)
    position = (len(ordered) - 1) * fraction
    lower = int(position)
    upper = min(lower + 1, len(ordered) - 1)
    weight = position - lower
    return ordered[lower] * (1 - weight) + ordered[upper] * weight


def summary(values: list[float]) -> tuple[float, float, float, float]:
    return (
        statistics.mean(values),
        statistics.median(values),
        percentile(values, 0.25),
        percentile(values, 0.75),
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--release-id", default="2025_26_march_final_revised")
    parser.add_argument("--ytd-month", default="Mar-2026", help="Month label, for example Mar-2026 or Aug-2026")
    args = parser.parse_args()
    if not INPUT.exists():
        raise SystemExit("Processed data is missing; run python python/ingest_nhs_productivity.py first")

    with INPUT.open(newline="", encoding="utf-8") as stream:
        rows = [
            row for row in csv.DictReader(stream)
            if row["release_id"] == args.release_id and row["ytd_month"] == args.ytd_month
        ]
    if not rows:
        raise SystemExit(f"No observations for release={args.release_id!r}, YTD month={args.ytd_month!r}")

    rows.sort(key=lambda row: (float(row["resource_growth"]), row["ods_code"]))
    split = len(rows) // 2
    groups = [("Lower resource growth", rows[:split]), ("Higher resource growth", rows[split:])]
    output: list[dict[str, object]] = []
    for group_name, group_rows in groups:
        for metric in ("activity_growth", "resource_growth", "productivity_growth"):
            values = [float(row[metric]) for row in group_rows if row[metric] != ""]
            mean, median, q1, q3 = summary(values)
            output.append({
                "release_id": args.release_id,
                "ytd_month": args.ytd_month,
                "group": group_name,
                "metric": metric,
                "count": len(values),
                "mean": mean,
                "median": median,
                "q1": q1,
                "q3": q3,
            })

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    output_path = OUTPUT_DIR / f"headline_{args.release_id}_{args.ytd_month.lower().replace('-', '_')}.csv"
    with output_path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(output[0]))
        writer.writeheader()
        writer.writerows(output)

    print(f"Source vintage: {args.release_id}; comparison window ends {args.ytd_month}")
    print(f"Provider rows: {len(rows)} (lower={len(groups[0][1])}, higher={len(groups[1][1])})")
    print("Groups are equal-count ranks, with ties at the boundary broken by ODS code.")
    print(f"Wrote {output_path.relative_to(ROOT)}")
    for item in output:
        print(
            f"{item['group']:<23} {item['metric']:<22} n={item['count']:>3} "
            f"mean={item['mean']:.4f} median={item['median']:.4f} "
            f"IQR=[{item['q1']:.4f}, {item['q3']:.4f}]"
        )


if __name__ == "__main__":
    main()
