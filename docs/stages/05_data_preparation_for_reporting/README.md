# Stage 5 — Data Preparation for Reporting

## Purpose

Provide stable source-aware records for analysis and Power BI.

## Implementation

The canonical CSV and `vw_trust_productivity` expose release ID/status, publication date, financial year, YTD endpoint, ODS code, trust type, activity growth, resource growth, productivity growth, formula check, and source notes. `agent_docs/data_dictionary.md` defines the fields. `python/export_for_powerbi.py` then writes the star-schema CSVs in `power_bi/data/`, adding sector, region, trust type and NHS England's official totals.

## Completion check

Reconcile SQL row counts and representative values to the canonical CSV. Keep release vintage and YTD endpoint visible in report filters and labels. Do not aggregate overlapping YTD snapshots as monthly activity.
