# Analysis Guide

## Current analysis

The source supports a descriptive cross-sectional comparison. It does not yet support the original multi-year persistence or prior-performance hypotheses.

Run the full-year comparison after ingestion:

```bash
python python/01_reproduce_headline.py --release-id 2025_26_march_final_revised --ytd-month Mar-2026
```

To inspect the in-year August snapshot, run:

```bash
python python/01_reproduce_headline.py --release-id 2026_27_august_provisional --ytd-month Aug-2026
```

The summary is written to `analysis/outputs/`. It compares activity, resource, and productivity growth by lower/higher resource-growth groups and reports count, mean, median, and interquartile range. Groups are equal-count ranks; ODS code breaks ties at the boundary. This tie-break rule should be shown in any published result.

## Interpretation

Productivity growth is calculated from activity and resource growth, so the productivity/resource relationship is partly mathematical. Treat the group comparison as descriptive and discuss the activity component alongside it. The 2025/26 final full-year comparison and 2026/27 August YTD provisional snapshot have different windows and must not be pooled or compared as equivalent periods.

NHS England describes these estimates as management information and flags methodological and source-data quality concerns. Preserve the source vintage and provider notes. Association does not establish causation.

## Deferred work

Add comparable earlier annual releases before estimating persistence, prior-performance, or panel models. If those data become available, specify trust-level dependence, year effects, missingness, sample size, and confidence intervals before fitting models.
