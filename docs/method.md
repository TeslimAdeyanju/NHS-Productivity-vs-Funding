# Method and Definitions

## Research question

Across NHS trusts, how is real-terms resource growth associated with cost-weighted activity growth and the productivity growth implied by those changes?

## Primary measure and source

The current pipeline uses NHS England Digital's trust-level NHS Productivity Growth Estimates. Its inputs are published YTD growth estimates for cost-weighted activity and real-terms resource use. This is an analysis of the association between published growth components and the published productivity measure; it is not an independent reconstruction from raw activity and spending records.

## Formula

For each trust and YTD comparison period, NHS England defines the productivity growth estimate as:

```text
productivity_growth = (1 + activity_growth) / (1 + real_terms_resource_growth) - 1
```

Rates are decimal fractions in the source workbook and exported CSV. For display, multiply by 100 and label as percent. The workbook rounds figures, so the pipeline's formula validation allows an absolute difference of 0.002 (0.2 percentage points) between the reported productivity rate and the rate implied by the two published components.

## Time grain and revision handling

The source publishes monthly snapshots on a year-to-date basis. April YTD compares April with the previous April; August YTD compares April–August with April–August of the previous year. These are cumulative intervals, not separate month observations.

The output preserves each publication vintage, YTD month, and estimate status. Do not treat the YTD months as independent monthly flows. Do not overwrite a provisional or revised value with another vintage without stating the rule. For the primary full-year cross-sectional comparison use the March 2026 full-year final-revised vintage. Treat the August 2026 release as a separate in-year provisional comparison, not a directly comparable second annual observation.

## Comparison design

For a chosen release and YTD month, compare trusts by real-terms resource growth. Report sample counts, mean, median, and interquartile range for activity and productivity growth. State the split rule and tie handling; show actual group counts. Plot the components alongside productivity so readers can see the numerator and denominator.

The current official data coverage supports a cross-sectional trust comparison for 2025/26 and a separate in-year 2026/27 snapshot. It does not yet support the proposed two-to-three-year persistence model or prior-year trust productivity controls. Do not fit or describe those models until earlier comparable trust-level vintages are available.

## Data handling rules

- Retain only `Provider` rows; exclude national and regional aggregates from trust-level analysis.
- Join productivity, activity, and resource tables by ODS code and exact YTD month within the same workbook.
- Preserve ODS code, trust name, trust type, source notes, release ID, and estimate status.
- Reject duplicate release/trust/YTD records and mismatched organisation keys across the three metric tables.
- Retain missing metrics as missing; do not convert them to zero.
- Keep rates in decimal form in the data layer; format as percentages only in reporting.

## Interpretation and limits

The NHS England series is management information and its own publication flags data-quality and methodological limitations. It uses cost-weighted activity as output and real-terms expenditure as an input proxy. It is not a measure of service quality, health outcomes, access, or causal efficiency. Trust reporting, coding, service scope, and organisational changes can affect estimates. Association between resource growth and productivity growth does not establish that one causes the other.

For source URLs, periods, statuses, and provenance, see [`docs/data_sources.md`](data_sources.md) and [`data/source_manifest.json`](../data/source_manifest.json).
