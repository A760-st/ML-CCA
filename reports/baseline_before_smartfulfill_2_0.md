# SmartFulfill AI 2.0 Baseline

Captured before implementation on 2026-12-07.

- Existing application: 8 Streamlit pages, running at `http://127.0.0.1:8501` (health and root HTTP 200).
- Existing test suite: `python -m pytest tests/ -v` — 10 passed, 0 failed.
- Existing persistent database: 18 products, 18 inventory rows, 1 completed order, 2 order lines, 2 robots, 1 picking task, 1 simulation run, 1 fulfilment metric.
- SQLite integrity: `ok`; foreign-key violations: 0.
- Existing robot state: R-01 at packing `(18,12)`, R-02 at `(1,12)`.
- Database backup: `reports/smartfulfill_pre_2_0_2026-12-07.db` (73,728 bytes).
- Backup SHA-256: `1b6fe8709899d1136acefbba3510fc86a66d82e5985e73026a064e390a6c25ab`.
- Source/document/dependency baseline hashes: `reports/baseline_manifest_pre_2_0.json`.

No Git metadata is present in this project folder. The SQLite backup and hash manifest provide the rollback/reference baseline. Existing database records will remain in place; schema changes are additive only.
