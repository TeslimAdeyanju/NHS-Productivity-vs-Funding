# Data Sources and Provenance

## Primary source

The primary analysis input is NHS England Digital's trust-level **NHS Productivity Growth Estimates** workbook. The publication series provides monthly year-to-date (YTD) estimates for NHS trusts, including cost-weighted activity growth, real-terms resource-use growth, and productivity growth. This directly matches the project question and avoids constructing a substitute productivity index from incompatible standalone data sources. NHS England describes this as management information and warns that estimates may be affected by provider reporting changes and data-quality limitations. Values are revised between provisional and final releases.

| Release | Publication page | Direct workbook | Publication date | Period | Status |
|---|---|---|---|---|---|
| March 2026 | [NHS England Digital: March 2026 Final Revised](https://digital.nhs.uk/data-and-information/publications/statistical/mi-nhs-productivity-growth-estimates/march-2026-final-revised) | [XLSX](https://files.digital.nhs.uk/D6/66252B/NHS%20Productivity%20Growth%20Estimates%20from%20April%202025%20to%20March%202026%20Final%20Revised%20for%20NHS%20Trusts.xlsx) | 13 August 2026 | Apr 2025–Mar 2026 YTD | Final Revised |
| August 2026 | [NHS England Digital: August 2026](https://digital.nhs.uk/data-and-information/publications/statistical/mi-nhs-productivity-growth-estimates/august-2026) | [XLSX](https://files.digital.nhs.uk/40/0EFA54/NHS%20Productivity%20Growth%20Estimates%20from%20April%202026%20to%20August%202026%20for%20NHS%20Trusts.xlsx) | 10 December 2026 | Apr–Aug 2026 YTD | Provisional |

Exact URLs, local file names, periods, publication dates, and statuses are also recorded in [`data/source_manifest.json`](../data/source_manifest.json). The pipeline records file SHA-256 hashes in its quality report. Access date for the checked/downloaded workbooks: **26 December 2026**.

## Source grain and fields

Each workbook contains `Table 1a` (productivity growth), `Table 1b` (cost-weighted activity growth), and `Table 1c` (real-terms resource-use growth). These tables contain national and regional summary rows alongside provider rows. The ingestion script keeps only rows whose organisation type is `Provider` and joins the three measures on ODS code and YTD month.

The canonical output grain is one row per **release vintage × provider ODS code × YTD month**. A YTD month is a cumulative period (for example, April–August), not a standalone monthly flow. A newer release can restate an earlier estimate, so `release_id` is retained and vintages must not be collapsed without an explicit revision rule.

The workbooks report rates as decimal fractions (for example, `0.016` means 1.6%). They also include provider notes and estimate status in the month-column headers. These are retained in the processed output.

## Methodology reference

The workbook's metric metadata and accompanying methodology describe cost-weighted activity as output, based on activity from several national datasets and costs from the National Cost Collection. Resource growth is based on Provider Finance Returns, adjusted for items that do not represent underlying service delivery and for inflation. The project imports the published trust-level growth components; it does not have the underlying patient activity or detailed PFR input data needed to reproduce the NHS England calculation from first principles.

The [2025/26 NHS productivity methodology](https://www.england.nhs.uk/long-read/nhs-productivity-growth-estimate-2025-26-methodology/) explains the YTD comparisons, revisions, and limits. The [National Cost Collection 2023/24 publication](https://www.england.nhs.uk/publication/2023-24-national-cost-collection-data-publication/) is a referenced methodological input, not a separate input to this current pipeline.

## Additional candidate sources

| Need | Source | Use in this project |
|---|---|---|
| Organisation attributes and history | [NHS Organisation Data Service](https://digital.nhs.uk/services/organisation-data-service) | Future enrichment / lineage validation; the released workbook already supplies ODS code, name, and type |
| NHS provider account context | [Consolidated NHS provider accounts 2023 to 2024](https://www.gov.uk/government/publications/consolidated-nhs-provider-accounts-2023-to-2024) | Context or future financial reconciliation; not substituted for monthly PFR resource growth |
| GDP deflator series | [HM Treasury GDP deflators](https://www.gov.uk/government/collections/gdp-deflators-at-market-prices-and-money-gdp) | Not applied in this pipeline because the primary source already publishes real-terms resource growth |

## Provenance and storage

The downloaded files are stored locally under `data/raw/` and ignored by Git. The checked-in manifest provides the retrieval instructions. Run the ingestion script to regenerate `data/processed/nhs_productivity_estimates.csv` and `data/processed/ingestion_quality_report.json`; those generated outputs are ignored as well. Keep credentials out of the repository.

## Important coverage limits

- The available official series begins with 2025/26 YTD estimates; it does not provide a multi-year trust panel suitable for the original two-to-three-year persistence hypotheses.
- 2025/26 March is a complete-year final-revised estimate; the current 2026/27 source ends at August YTD and is provisional. They are not like-for-like periods.
- The workbook values are rounded and reflect NHS England's methodology. The pipeline checks the published ratio against published rounded activity and resource growth with a tolerance; it does not claim a full reconstruction of raw input calculations.
- NHS England's published figures can be revised as source records are updated. Always preserve publication vintage and status in analysis.
