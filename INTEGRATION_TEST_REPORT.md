# Integration test report

## Baseline

Before implementation, the existing virtual environment ran **27 passed** with `python -m pytest -q`.

## Added checks

The adapted ML-CCA review tests cover simulation tick rate limiting, variability-aware safety stock, best-F1 threshold selection, and distinct safety stock for steady versus lumpy demand. Existing tests continue to cover dataset validation, IoU metrics, forecasting, inventory, orders, fulfilment, routing, collisions, and failure scenarios.

## Commands

```powershell
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m compileall -q app.py ai backend robotics scripts tests
.\.venv\Scripts\python.exe -m pip check
```

## Final verification

- `python -m pytest -q`: **31 passed**.
- `python -m compileall -q app.py ai backend robotics scripts tests`: passed.
- `python -m pip check`: no broken requirements.
- SQLite `PRAGMA integrity_check`: `ok`; foreign-key violations: `0`.
- Streamlit AppTest rendered all eight existing pages with zero exceptions.
- Running Streamlit `/_stcore/health`: HTTP 200, `ok`.
