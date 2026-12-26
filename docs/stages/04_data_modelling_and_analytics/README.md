# Stage 4 — Data Modelling and Analytics

## Purpose

Model released trust-level estimates with their publication vintage and comparison window intact.

## Implementation

`sql/01_schema.sql` creates trust, period, and release dimensions plus the estimate fact. `python/load_mysql.py` loads the canonical CSV using environment-based credentials and idempotent upserts. `sql/02_views.sql` creates `vw_trust_productivity` for analysis/reporting. The schema and scripts are ready; a MySQL service is needed to run the database stage.

`python/01_reproduce_headline.py` generates descriptive statistics for a selected release and YTD endpoint. `python/02_controls_and_persistence.py` reports whether enough comparable annual coverage exists before any panel model is attempted.

## Completion check

Trust/release/period keys are enforced in MySQL; source statuses and checksums are retained; the view returns one row per fact key. Validate the MySQL load by comparing row counts to the ingestion quality report.
