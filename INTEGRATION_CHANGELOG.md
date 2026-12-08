# Integration changelog

## 2026-12-08 — ML-CCA improvements

- Added the mandatory audit and preserved the existing Streamlit entry point and eight pages.
- Batched detection-history inserts into one transaction per inference.
- Added a measured best-F1 confidence operating point while retaining the fixed 0.25 evaluation metrics.
- Added variability-aware safety stock to the existing conservative forecast without changing inventory.
- Made manual route planning respect dynamic obstacles and made mid-fulfilment stock failure release the robot and mark the task failed.
- Added simulation tick rate limiting so duplicate browser pollers cannot accelerate the digital twin.
- Added adapted regression tests and a lightweight GitHub Actions workflow.
- Did not copy `full_project/`, replace application modules wholesale, add GPU dependencies, or make learned dispatch operational.
