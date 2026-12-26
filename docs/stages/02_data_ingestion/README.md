# Stage 2 — Data Ingestion

## Purpose

Download and retain versioned source workbooks, then extract a canonical table without losing release provenance.

## Implementation

Run `python python/ingest_nhs_productivity.py`. The script downloads any missing manifest-listed XLSX files into ignored `data/raw/`. It extracts Tables 1a–1c and writes `data/processed/nhs_productivity_estimates.csv` and `data/processed/ingestion_quality_report.json`.

The loader uses the release manifest and preserves source file, hash, release status, and YTD endpoint for each observation. Existing raw files are cached; replace a file manually to refresh it.

## Completion check

Both current releases load successfully; provider metrics join on ODS code and YTD month; duplicates and formula discrepancies over 0.002 cause failure; the report logs source hashes, counts, statuses, and formula errors.
