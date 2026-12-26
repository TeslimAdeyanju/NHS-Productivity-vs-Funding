# Measure Definitions and Rules

Rates are stored as decimal fractions in the CSV and MySQL tables (`0.016` = 1.6%). Convert to percentages only in presentation.

## Cost-weighted activity growth

Source field: `activity_growth` in NHS England Digital workbook Table 1b. This is the percentage change in cost-weighted output over the YTD period compared with the same months in the previous year. NHS England weights activity using national average costs and applies methodological adjustments described in its release documentation.

## Real-terms resource growth

Source field: `resource_growth` in Table 1c. This is the change in NHS England's adjusted, inflation-adjusted resource-use measure over the same YTD periods. It is not a direct measure of allocated funding. Use the label “real-terms resource growth” in project text and visuals.

## Published productivity growth

Source field: `productivity_growth` in Table 1a.

```text
productivity_growth = (1 + activity_growth) / (1 + resource_growth) - 1
```

The source values are rounded. `implied_productivity_growth` is recomputed from the rounded published components; `productivity_formula_error` is the absolute difference from the published value. The ingestion gate allows up to 0.002 (0.2 percentage points).

## Group comparison

The descriptive script sorts providers by `resource_growth`, then ODS code, and splits the sorted rows into two near-equal groups. ODS code deterministically resolves ties at the boundary. Report each group's actual count; do not describe it as a median split with exact halves.

## Release and period rules

- Retain `release_id` and `estimate_status`; do not overwrite earlier vintages.
- YTD months are cumulative windows, not independent monthly flows.
- Do not pool the March 2026 full-year estimate with the August 2026 partial-year estimate as if they had equal periods.
- Do not infer multi-year persistence until a comparable trust-level annual series is available.

## Interpretation rules

- Show activity and resource growth alongside productivity growth.
- State the publication vintage, YTD endpoint, provider count, and estimate status.
- Treat the output as management information with source and methodological limits.
- Describe associations; do not claim causal effects.
