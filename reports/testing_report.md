# Testing report

## Automated tests executed

Command: `python -m pytest -q`  
Latest result: **27 passed**. Coverage includes the original inventory, order, database, routing, fulfilment and detection tests, plus SKU-110K annotation/evaluation, empty and corrupt dataset handling, conservative forecasting, and robot failure scenarios.

## Application and model verification

- All eight existing Streamlit pages rendered via AppTest without exceptions. The AI Product Detection page retains its upload and camera controls and includes the dataset evaluation section in that same page.
- Streamlit `/_stcore/health` returned HTTP 200 (`ok`); the root page returned HTTP 200.
- CPU inference completed with the existing YOLOv8n checkpoint. The genuine saved SKU-110K validation run contains 64 images and 9,593 annotations. Metrics and protocol are in [the evaluation report](../docs/sku110k_evaluation.md).
- SQLite integrity and foreign-key checks passed, and business table counts matched the pre-run state.
- `compileall`, `pip check`, and `git diff --check` passed.

The run is a bounded validation sample and class-agnostic object-localisation evaluation. It does not measure recognition of individual SKUs or imply warehouse performance. See [the execution report](FINAL_EXECUTION_AND_VERIFICATION_REPORT.md) for measured metrics and limits.
