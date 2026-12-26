# Stage 3 — Data Cleaning and Transformation

## Purpose

Convert the three source tables into aligned provider/YTD records while preserving source values and release state.

## Implementation

- Keep only organisation rows marked `Provider`.
- Parse YTD month headers and their `Revised`, `Provisional`, or `Final Revised` status.
- Join Tables 1a, 1b, and 1c on ODS code and YTD endpoint within each release.
- Preserve ODS code, provider name/type, workbook notes, and release identifiers.
- Recompute implied productivity and compare it with the published figure.

## Output

`data/processed/nhs_productivity_estimates.csv` at release × trust × YTD month grain, plus a quality report.

## Completion check

No duplicate release/trust/month keys; the three tables have matching provider/month keys; no formula difference exceeds 0.002; missing cells are not converted to zero.
