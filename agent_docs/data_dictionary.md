# Data Dictionary

## Canonical CSV: `nhs_productivity_estimates.csv`

Grain: one row per NHS England release vintage × provider ODS code × YTD month. Rates are decimal fractions (`0.016` = 1.6%). The source workbooks round published rates.

| Field | Type | Meaning |
|---|---|---|
| `release_id` | Text | Stable identifier from `data/source_manifest.json` |
| `publication_date` | Date | Publication date for the workbook vintage |
| `release_status` | Category | Status of the source release (for example `Final Revised` or `Provisional`) |
| `period_start`, `period_end` | Date | YTD comparison window covered by the workbook |
| `financial_year` | Text | Financial year of the YTD endpoint, e.g. `2025/26` |
| `ytd_month` | Text | YTD endpoint, e.g. `Mar-2026` |
| `ytd_month_number` | Integer | Financial month number: April=1 through March=12 |
| `estimate_status` | Category | Status shown in that month column (e.g. `Final Revised`) |
| `ods_code` | Text | NHS Organisation Data Service code |
| `trust_name` | Text | Provider name as published in the workbook |
| `trust_type` | Text | Provider row type; currently `Provider` |
| `productivity_growth` | Decimal | Published productivity growth rate |
| `activity_growth` | Decimal | Published cost-weighted activity growth rate |
| `resource_growth` | Decimal | Published real-terms resource growth rate |
| `implied_productivity_growth` | Decimal | Recomputed formula using the rounded published components |
| `productivity_formula_error` | Decimal | Absolute difference between published and recomputed productivity |
| `resource_growth_rank` | Integer | Provider's ascending resource growth rank within release and YTD snapshot, with ODS code as tie-breaker |
| `resource_growth_group` | Category | Equal-count lower/higher resource growth comparison group within release and YTD snapshot |
| `notes` | Text | Provider note from the workbook, if present |
| `source_file` | Text | Raw workbook name used to generate the row |

## MySQL tables

| Table | Grain / key | Description |
|---|---|---|
| `dim_trust` | ODS code | Provider name and type |
| `dim_period` | Calendar month key (`YYYY-MM`) | Financial year and YTD endpoint/month number |
| `dim_release` | Release ID | Publication metadata, source URLs, status, and source checksum |
| `fact_productivity_estimate` | Release ID × ODS code × period key | Published and recomputed growth measures plus snapshot-specific resource-growth rank/group |
| `vw_trust_productivity` | Same as fact grain | Joined reporting view with trust, release, period, and resource-growth group descriptions |

## Power BI star schema: `power_bi/data/`

| Table | Grain | Fields worth noting |
|---|---|---|
| `dim_trust` | ODS code | `sector`, `region` and `trust_type` come from `data/reference/trust_reference.csv` |
| `dim_release` | Release ID | `release_label` is the slicer text; `latest_month_number` is the release's last month |
| `dim_month` | Financial month | April = 1 |
| `fact_productivity` | Release, trust, year-to-date month | `is_latest` marks the release's last month; `is_flagged` marks NHS England data note (4) |
| `fact_official_benchmark` | Release, month, official total | England, region and provider type totals from Tables 1a to 1c and 2a to 2c |

## Quality report

`ingestion_quality_report.json` records generation time, source hashes, provider count, YTD snapshot count, total row count, estimate status values, and formula reconciliation error by release.
