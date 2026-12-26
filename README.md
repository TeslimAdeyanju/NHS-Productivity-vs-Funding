# NHS Productivity vs Funding

An evidence-led analysis of whether changes in NHS trust resources are associated with changes in the volume of care delivered. The project is designed to connect published NHS data, a reproducible Python and MySQL pipeline, statistical analysis, and a Power BI report.

> **Project status: data pipeline and Power BI project implemented.** The official 2025/26 Final Revised and 2026/27 August YTD workbooks are ingested, reconciled, and exported as a star schema. A source-controlled five page Power BI report in `power_bi/` uses the same design as the companion NHS Trust Financial Analytics report.

## Research question

> **Across NHS trusts, how is real-terms resource growth associated with cost-weighted activity growth and the productivity growth implied by those changes?**

The project uses the published NHS England trust-level productivity estimates as its primary source. Those estimates directly publish activity growth, real-terms resource growth, and productivity growth. Resource growth is not the same as allocated funding. The project will compare components and check the published productivity formula; it will not claim to reconstruct the NHS England metric from raw PFR and activity records.

## Scope and hypotheses

| Code | Question to test | Planned evidence |
|---|---|---|
| H1 | How is real-resource growth associated with productivity growth across trusts? | Trust-level descriptive comparison by resource-growth group |
| H2 | Does the relationship differ between full-year and in-year estimates? | Separate comparisons by publication vintage and YTD window |
| H3 | How do activity and resource growth combine into productivity growth? | Formula reconciliation and component-level comparison |
| H4 | Does prior trust performance explain current productivity change? | Deferred until a longer comparable trust-level series is published |

The study is observational. Results will describe associations and measurement limits, not establish that funding causes productivity changes.

## Analytical framework

The project follows the six-stage analytics lifecycle used in the companion [NHS Trust Financial Analytics](https://github.com/TeslimAdeyanju/NHS-Trust-Financial-Analytics) project:

1. **Data sourcing:** use the official NHS Productivity Growth Estimates series and preserve its methodology/version metadata.
2. **Data ingestion:** download the two listed workbooks and retain local source files with provenance.
3. **Cleaning and transformation:** extract provider rows and align three metrics by ODS code and YTD month.
4. **Data modelling and analytics:** create conformed trust and period dimensions, fact tables, Gold views, and statistical outputs.
5. **Preparation for reporting:** publish documented, stable trust/YTD/vintage datasets and measures.
6. **Visualisation and insights:** use the release-separated Power BI report and write findings with caveats.

The intended data flow is:

```text
Published NHS sources → data/raw (Bronze) → cleaned/conformed tables (Silver)
                      → analytical views and model outputs (Gold)
                      → Python findings and Power BI report
```

See [Project Documentation](project_documentation.md) and the [stage guides](docs/stages/) for implementation details and completion criteria.

Initial release-specific summary statistics and group comparisons are in [Initial Findings](reports/initial_findings.md). They are descriptive and should not be interpreted as causal effects.

## Current repository

```text
.
├── README.md
├── project_documentation.md
├── agent_docs/                  # data dictionary and measure definitions
├── docs/
│   ├── data_sources.md
│   ├── method.md
│   └── stages/                  # six lifecycle stage guides
├── sql/                         # MySQL schema and analytical view
├── python/                      # official workbook ingestion and analysis scripts
├── analysis/                    # planned analysis outputs and findings
├── reports/                     # planned report narrative and exports
├── power_bi/                    # PBIP report, model, star-schema CSVs, DAX measures, setup guide
└── data/                        # local source data; not committed
```

## Productivity definition

The source publishes activity growth and real-terms resource growth. Its productivity calculation is:

```text
productivity_growth_t = (1 + activity_growth_t) / (1 + resource_growth_t) - 1
```

The source describes the metric as management information and notes data-quality and interpretation limits. The pipeline checks this formula using the rounded published components. Read [Method and Definitions](docs/method.md) for the period and revision rules.

## Reproducibility

The intended workflow is:

1. Install dependencies with `python -m pip install -r requirements.txt`.
2. Run `python python/ingest_nhs_productivity.py` to download, parse, join, and validate source workbooks.
3. Review `data/processed/ingestion_quality_report.json` and the canonical CSV.
4. Run `python python/export_for_powerbi.py` to write the star-schema CSVs the report imports. The MySQL load (`python/setup_mysql.py`, `python/load_mysql.py`) is optional and supports SQL analysis.
5. Run descriptive analysis and save tables/figures under `analysis/` or `reports/`.
6. Open `power_bi/NHS Productivity vs Funding/NHS Productivity vs Funding.pbip` in Power BI Desktop, check the `DataFolder` parameter, and refresh.

Raw downloads and generated outputs are ignored by Git; the source manifest and code are tracked.

## Documentation

| Document | Purpose |
|---|---|
| [Project Documentation](project_documentation.md) | Business question, method, architecture, workflow, limitations, and completion criteria |
| [Data Sources](docs/data_sources.md) | Source inventory, grain, coverage, provenance, and availability checks |
| [Method and Definitions](docs/method.md) | Productivity formula, comparison design, controls, and limitations |
| [Data Dictionary](agent_docs/data_dictionary.md) | Table and field definitions with source grain |
| [Measure Definitions](agent_docs/kpi_definitions.md) | Analytical measures and interpretation rules |
| [Analysis Guide](analysis/README.md) | Planned analysis sequence and output conventions |
| [Initial Findings](reports/initial_findings.md) | Latest-snapshot comparisons and interpretation limits |
| [Power BI Guide](power_bi/setup_guide.md) | Data refresh, model, report pages, and rules |
| [DAX Measures](power_bi/dax_measures.md) | Every measure with its purpose |
| [Six lifecycle stages](docs/stages/) | Stage-specific inputs, outputs, and completion checks |

## Current limitations

- The available official series currently supports a 2025/26 full-year final-revised comparison and a separate 2026/27 August YTD provisional comparison, not a multi-year panel.
- Trust mergers, service recording changes, and source restatements can affect comparisons; preserve publication vintage and provider notes.
- Weighted activity is a proxy for volume and may not represent quality, outcomes, or all care delivered.
- A ratio can fall when resources rise faster than activity, even where capacity or patient outcomes improve.
- Public data may not reproduce the newspaper's short-period measure.

## Author

Teslim Adeyanju — independent analysis of public data; not an NHS position.
