# NHS Productivity vs Funding — Project Documentation

**Research-led analytics | NHS trust-level productivity growth | 2025/26 full year and 2026/27 YTD**

This document records the question, verified sources, data flow, analysis rules, and current completion status. The Python workbook ingestion now runs end to end. The MySQL model and loader are implemented but require a configured MySQL service before they can be run in this environment. No findings are published as yet.

## 1. Research context

### 1.1 Question

> Across NHS trusts, how is real-terms resource growth associated with cost-weighted activity growth and the productivity growth implied by those changes?

The project was motivated by a newspaper's short-period comparison. That article is not a source input. The primary project input is NHS England's trust-level productivity estimate, which directly publishes the growth components and formula output.

### 1.2 Objectives

- Preserve official trust-level activity, real-terms resource, and productivity estimates by release vintage.
- Check whether published productivity reconciles to the two published components.
- Compare trust-level estimates by resource-growth group for selected YTD windows.
- Explain release revisions, reporting limits, and why the available series does not yet support multi-year persistence tests.
- Provide a reproducible Python → MySQL → Power BI workflow.

### 1.3 Resource terminology

The official estimate uses real-terms expenditure/resource growth, not funding allocated to trusts. The project should call it **real-terms resource growth** in analysis and report labels. It must not imply that the source directly measures funding changes.

## 2. Verified source and coverage

The source registry is in [`docs/data_sources.md`](docs/data_sources.md), and machine-readable download metadata is in [`data/source_manifest.json`](data/source_manifest.json).

| Release | Period | Status | Provider rows | Role |
|---|---|---|---:|---|
| March 2026 | Apr 2025–Mar 2026 YTD | Final Revised | 205 | Full-year primary cross-section |
| August 2026 | Apr–Aug 2026 YTD | Revised for Apr–Jul; Provisional for Aug | 201 | Separate in-year snapshot |

Provider counts are the number of provider rows present in each source workbook. Counts can vary by release and period. The 2026/27 August estimate is not comparable to a full-year estimate without that qualification. The present source series is not a multi-year panel.

## 3. Six-stage analytics lifecycle

| Stage | Current implementation | Output |
|---|---|---|
| 1. Data sourcing | Verified official workbooks and method page | Source manifest and source register |
| 2. Data ingestion | Download + workbook parser | Raw XLSX files and canonical CSV |
| 3. Cleaning and transformation | Provider filtering, key alignment, status and formula checks | Validated trust × YTD × vintage records |
| 4. Data modelling and analytics | MySQL dimensions, fact table, view; descriptive script | SQL Gold view and group summaries |
| 5. Reporting preparation | `python/export_for_powerbi.py` star-schema CSVs; optional MySQL view | Stable reporting fields with release context |
| 6. Visualisation and insights | Five page PBIP report in the companion project's design | Power BI report and findings note |

Stage guides live in [`docs/stages/`](docs/stages/).

## 4. Data architecture and grain

The NHS workbook has three provider-level metric tables. The ingestion script joins them on ODS code and YTD month. It keeps a row at the grain of **release vintage × provider ODS code × YTD month** so that revised values are not overwritten.

The data flow is:

```text
NHS England workbook (Bronze: data/raw)
    → normalized provider/YTD rows (Silver: data/processed CSV)
    → MySQL dimensions and fact table (Gold: vw_trust_productivity)
    → descriptive outputs and Power BI
```

`dim_release` stores publication date, status, period, source URLs, and file checksum. `dim_period` stores the YTD endpoint and financial month. `dim_trust` stores ODS code, trust name, and provider type. `fact_productivity_estimate` stores the three growth measures and formula check.

## 5. Measures and analysis

### 5.1 Published productivity formula

```text
productivity_growth = (1 + activity_growth) / (1 + resource_growth) - 1
```

All source rates are decimal fractions. The source workbook rounds its components, so ingestion permits an absolute formula error up to `0.002` (0.2 percentage points). It records the computed value and error and fails if the tolerance is exceeded.

### 5.2 Descriptive comparison

`python/01_reproduce_headline.py` reads the canonical CSV and compares activity, resource, and productivity growth between equal-count lower and higher resource-growth groups. Rows are ranked by resource growth and ODS code; ODS code breaks ties at the boundary. The output includes count, mean, median, and interquartile range. This is descriptive, not causal. Because productivity is algebraically constructed from activity and resources, a relationship with resource growth is not independent evidence of a funding effect.

### 5.3 Coverage limits

The available official series includes a full-year 2025/26 cross-section and a partial 2026/27 YTD snapshot. It does not provide a comparable prior productivity level for each trust over multiple years in the sources currently loaded. Do not run a panel regression, prior-performance control, or multi-year persistence claim from these two vintages.

## 6. Run the pipeline

From the project root:

```bash
python -m pip install -r requirements.txt
python python/ingest_nhs_productivity.py
```

This downloads missing workbooks into ignored `data/raw/`, then writes:

- `data/processed/nhs_productivity_estimates.csv`
- `data/processed/ingestion_quality_report.json`

To parse the already downloaded source files without network access:

```bash
python python/ingest_nhs_productivity.py --no-download
```

To set up the project database and application user, then load the processed CSV, use `python/setup_mysql.py` and `python/load_mysql.py`. The setup script creates the tables and reporting view:

```bash
python python/setup_mysql.py \
  --admin-password-file /path/to/private/mysql-admin-password \
  --app-password-file /path/to/private/nhs-productivity-password
MYSQL_USER=nhs_productivity_app \
MYSQL_DATABASE=nhs_productivity \
MYSQL_PASSWORD_FILE=/path/to/private/nhs-productivity-password \
python python/load_mysql.py
```

The Power BI report does not need MySQL. It imports the CSVs written by `python python/export_for_powerbi.py`; see the [Power BI setup guide](power_bi/setup_guide.md).

`load_mysql.py` uses idempotent upserts keyed by release, trust, and YTD month. Keep password files outside the repository.

To generate the primary full-year comparison after ingestion:

```bash
python python/01_reproduce_headline.py --release-id 2025_26_march_final_revised --ytd-month Mar-2026
```

## 7. Quality gates and completion status

The workbook pipeline has been run against both downloaded releases. It extracted 3,465 trust/YTD rows (2,460 from the 2025/26 workbook and 1,005 from the 2026/27 August workbook); maximum formula errors were below the 0.002 tolerance. Source hashes and per-release counts are in the generated quality report.

Completed locally:

- Created the MySQL database, project account, reporting view, and loaded all 3,465 trust/YTD records.
- Rebuilt the Power BI report in the NHS Trust Financial Analytics design: star schema, one `_Measures` table, five pages, and official England totals beside trust medians.

Remaining:

- Refresh the report in Power BI Desktop and check every visual. It opens in Desktop with all five pages, but the first data refresh has not been completed.
- Review the generated group summary and prepare a cautious findings note.
- Add earlier compatible releases if NHS England publishes them, then reassess whether panel analysis is possible.

## 8. References and companion framework

The companion [NHS Trust Financial Analytics project](https://github.com/TeslimAdeyanju/NHS-Trust-Financial-Analytics) provides the lifecycle, Bronze/Silver/Gold documentation pattern, and source-controlled Power BI approach. Its TAC-specific measures and results are not used here.
