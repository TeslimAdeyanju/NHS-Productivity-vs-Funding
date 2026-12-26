# Power BI Setup Guide

## Project and connection

The source-controlled Power BI project is `NHS Productivity vs Funding/NHS Productivity vs Funding.pbip`. Its TMDL model imports `vw_trust_productivity` from the local `nhs_productivity` MySQL database. The two release pages include KPI cards, a monthly YTD line chart for activity/resources/productivity, and a provider-group productivity comparison. The coverage page shows the provider counts. PBIP definitions are ready to open; this Mac does not have Power BI Desktop installed, so a Desktop refresh is still needed to validate the rendered visuals and connector compatibility.

Set up MySQL on this machine and load the rows (admin and application passwords are read from private files; they are never put in the repository):

```bash
python -m pip install -r requirements.txt
python python/setup_mysql.py \
  --admin-password-file /path/to/private/mysql-admin-password \
  --app-password-file /path/to/private/nhs-productivity-password
MYSQL_USER=nhs_productivity_app \
MYSQL_DATABASE=nhs_productivity \
MYSQL_PASSWORD_FILE=/path/to/private/nhs-productivity-password \
python python/load_mysql.py
```

The setup script creates `nhs_productivity`, the schema and reporting view, plus `nhs_productivity_app` with `SELECT`, `INSERT`, and `UPDATE` rights on this database. Power BI uses that same account. The model source is set to `127.0.0.1:3306`, so Power BI and MySQL must run on the same host. If you open the project on Windows while MySQL remains on this Mac, make MySQL reachable from Windows and change the `MySQLServer` expression in `NHS Productivity vs Funding.SemanticModel/definition/expressions.tmdl` to the Mac's reachable address first. Enter the account password in Power BI's credential prompt; it is not embedded in the PBIP/TMDL files. If Power BI asks for a MySQL connector, install the Oracle MySQL Connector/NET supported by the Power BI Desktop version in use, then reopen the PBIP.

## Pages and measures

1. **2025/26 Final Revised:** provider count and mean activity, resource, and productivity growth, plus a lower-vs-higher resource-growth productivity gap for the March 2026 full-year snapshot. The line chart shows all 12 YTD snapshots in this release.
2. **2026/27 August YTD provisional:** the same KPIs for the August 2026 April–August YTD snapshot. The line chart shows the five YTD snapshots in this release.
3. **Data coverage:** provider counts by release, with release scope and provisional/revised labels in the page names.

All growth measures are ratios shown as percentages. “Lower” and “Higher” resource groups split the providers at each release/YTD snapshot around the median resource-growth rank; these are descriptive groups, not treatment/control groups. A positive gap means average productivity growth is higher in the lower-resource-growth group. Each release’s measures explicitly filter its own `release_id` and final available YTD month so monthly snapshots are not averaged together and the two different time windows are not pooled.

The source grain is publication vintage × provider × YTD month. The two periods overlap neither as a comparable full-year series nor as a common sample; interpret each page separately. The source's productivity metric is calculated from activity and resource growth, so the group gap is descriptive and partly algebraically dependent on those components. This data does not establish causality or measure patient outcomes.

## Validation before publication

- Confirm the MySQL connector can refresh `vw_trust_productivity` in Power BI Desktop and both chart types render.
- Reconcile displayed counts and values to the CSV and MySQL aggregate queries.
- Check each release-specific measure and visible label after refresh.
- Label rate units, financial years, group split, and trust population.
- Distinguish association from causal effect and productivity proxy from patient outcomes.
- Add a screenshot or published report link to the root README only after the report is available.
