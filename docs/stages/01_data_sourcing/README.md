# Stage 1 — Data Sourcing

## Purpose

Use an authoritative source with trust-level resource, activity, and productivity growth measures.

## Implementation

The source register is [`docs/data_sources.md`](../../data_sources.md), with exact release URLs and metadata in [`data/source_manifest.json`](../../../data/source_manifest.json). The selected source is NHS England Digital's monthly NHS Productivity Growth Estimates. It publishes three aligned tables at provider and YTD-month level.

Two releases are registered: 2025/26 March Final Revised and 2026/27 August (April–July Revised, August Provisional). Rates and period/status metadata come from each workbook. The source methodology is linked from the source register.

## Completion status

Source identification, direct downloads, publication periods, release statuses, data grain, use in project, and limitations have been recorded. Access date for the downloaded releases is 26 December 2026. Additional raw NHS datasets are not required for this first reproducible pipeline because the official estimate already publishes the measure components; the project does not claim to reconstruct those underlying calculations.
