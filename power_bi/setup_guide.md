# Power BI Setup Guide

The report uses the same design as the [NHS Trust Financial Analytics](https://github.com/TeslimAdeyanju/NHS-Trust-Financial-Analytics) report: 1600 x 900 pages, NHS blue banner, NHS theme, slicers under the banner, a star schema and one `_Measures` table.

## 1. Refresh the data

```bash
python python/ingest_nhs_productivity.py   # NHS England workbooks to one clean CSV
python python/export_for_powerbi.py        # clean CSV to the star-schema CSVs in power_bi/data/
```

The report imports these CSV files. It does not need MySQL. The MySQL load is still available for SQL analysis.

| CSV and table | Rows | Grain |
|---|---:|---|
| `dim_trust` | 205 | One row per trust: name, trust type, sector, region |
| `dim_release` | 2 | One row per NHS England release |
| `dim_month` | 12 | One row per financial month, April = 1 |
| `fact_productivity` | 3,465 | One row per release, trust and year-to-date month |
| `fact_official_benchmark` | 204 | One row per release, month and official total (England, region, provider type) |

`dim_bridge` (two steps for the waterfall chart) is defined inside the model.

## 2. Open the report

1. Open `NHS Productivity vs Funding/NHS Productivity vs Funding.pbip` in Power BI Desktop on Windows.
2. If your files are somewhere else, go to **Transform data > Edit parameters** and change `DataFolder` to the full path of `power_bi/data`, ending in `\`. The default is the Parallels path to the project on this Mac.
3. Select **Refresh now**. A PBIP holds no data until it is refreshed.

## 3. Relationships

All are many to one with single direction filtering.

```text
fact_productivity[org_code]           -> dim_trust[org_code]
fact_productivity[release_id]         -> dim_release[release_id]
fact_productivity[month_number]       -> dim_month[month_number]
fact_official_benchmark[release_id]   -> dim_release[release_id]
fact_official_benchmark[month_number] -> dim_month[month_number]
```

`fact_official_benchmark` has no link to `dim_trust`. These are NHS England's own totals, so the sector, trust type and region slicers do not change them.

## 4. Pages

| Page | Purpose |
|---|---|
| Executive Summary | Official England figures against the 2% target, trusts improving, sector and region medians, year-to-date trend |
| Productivity Drivers | Bridge from activity growth to productivity growth, official totals by provider type and region, trust table |
| Resource Growth Comparison | Lower against higher resource growth groups: cards, medians, trend, sector table |
| Trust Benchmarking | Ten highest and lowest trusts, each trust against its sector median, data quality notes |
| Data Coverage and Method | Release coverage, checks, method and limits |

The Release slicer allows one choice, because a full year and a five month period must not be averaged together. Slicer choices carry across pages.

## 5. Rules used in the report

- **Official totals lead.** A simple average of trusts gives 3.9% for 2025/26, against the official England figure of 3.5%. For April to August 2026 the gap is wider: 2.9% against 1.6%.
- **Medians over averages** for sectors and regions, because a few trusts report extreme values, many of them carrying an NHS England data note.
- **Status colours:** green at 2% or more, amber from 0% to 2%, red below 0%. The 2% is the national target in the [10 Year Health Plan](https://www.gov.uk/government/publications/10-year-health-plan-for-england-fit-for-the-future/fit-for-the-future-10-year-health-plan-for-england-executive-summary), not a target set for each trust.
- **Sector, region and trust type** come from the NHS Trust Financial Analytics project, stored in `data/reference/trust_reference.csv`. North London NHS Foundation Trust was added by hand because it was formed after that list.

## 6. Changing the report

Edit `power_bi/build_pbip.py` and run `python power_bi/build_pbip.py`. It rebuilds the pages, model, `dax/_Measures.tmdl` and [`dax_measures.md`](dax_measures.md). Changes saved in Desktop are overwritten the next time it runs.
