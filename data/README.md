# Data Folder

`source_manifest.json` is tracked and records the official download URLs and release metadata. Raw workbooks live in `raw/` and are ignored by Git. Run `python python/ingest_nhs_productivity.py` from the project root to download missing workbooks and regenerate processed outputs under `processed/`.

See [`docs/data_sources.md`](../docs/data_sources.md) for source details and limitations. Do not edit downloaded workbooks. To refresh a release, replace the local workbook with the official file and rerun ingestion.
