# Testing and verification record

Verification record updated on 2026-12-10. The project database was not used for the temporary application run: a copy was placed under the OS temporary directory and selected via a temporary Python `sitecustomize.py` override. No project business records were changed. The local SKU-110K validation image and local YOLO checkpoint were read for inference.

## Automated regression suite

- **Command:** `.venv\Scripts\python.exe -m pytest -q`
- **Result:** **84 passed in 6.79 seconds**. This includes the existing regression suite plus the new task allocation, coordinated routing, reassignment, analytics, and restart tests.
- The default `python` on this host resolves to Python 3.15.2 and did not have pytest; the project virtual environment is Python 3.11.9 and was used instead.
- `.venv\Scripts\python.exe -m compileall -q app.py ai backend robotics scripts tests`: passed.
- `python -m pip check`: reported that Ultralytics 8.3.185 declares `opencv-python`, which is intentionally absent because this project uses `opencv-python-headless`. The installed `cv2` module imported and real inference succeeded. This is an upstream package metadata warning, not a failed inference check.
- `git diff --check`: passed; Git emitted line-ending normalization notices for existing Windows working-copy files.
- Documentation package builder: passed; ZIP has 40 files, 18 screenshots, and CRC check `OK`.

## Application and feature checks

| Check | Result | Evidence/qualification |
|---|---|---|
| Streamlit application startup | Passed | Launched on localhost port 8556; `/_stcore/health` returned `ok`. |
| Warehouse Overview | Passed | Real application UI captured. |
| Inventory Management | Passed | Screen and add-product form opened; no product was submitted. |
| Customer Orders | Passed | Screen opened; no new order was submitted. |
| Robot Simulation | Passed | Screen rendered with the copied database's paused simulation state. |
| Single robot route | Passed | Selected Water Bottle and calculated the existing A* nearest-neighbour route and comparison. |
| Coordinated multi-robot route | Passed in prior browser smoke | Selected Water Bottle and Wireless Mouse, calculated two separate routes for R-01/R-02; UI showed per-robot assignments and plot. This is a non-mutating preview. The browser-control surface was unavailable for a fresh screenshot in this verification pass. |
| Performance Analytics | Passed | Screen rendered from copied local records; chart values are not warehouse performance claims. |
| YOLO model load/inference | Passed | Existing local YOLOv8n checkpoint loaded and ran actual CPU inference on a real SKU-110K validation image; UI reported 23 detections. One image only; not a benchmark. |
| SKU-110K evaluation | Recorded historical run | Existing report records 64 validation images, 9,593 annotations, and metrics; this full evaluation was not rerun during documentation generation. See [`sku110k_evaluation.md`](sku110k_evaluation.md). |
| Inventory mutation, order creation/fulfilment | Not exercised in the UI run | Regression suite passed; screenshot run did not submit forms or alter sample business records. |
| External AWS/cloud connectivity | Not tested | Credentials/resources are not configured; project AWS report also states live integration was not verified. |
| Streamlit deployed app | Not tested here | Verification used the local app against a temporary DB copy. |

## Screenshots

Existing screenshots were captured from the actual running local Streamlit application using the existing UI and a temporary database copy. The current pass could not capture replacement screenshots because the browser-control surface was unavailable. The redesign screenshots therefore evidence earlier page renders in this work session; do not treat them as a fresh eight-screen navigation audit. `yolo-object-detection.png`, `yolo-object-detection-detail.png`, and `ai-product-detection-page.png` show actual inference on `data/sku110k/images/validation/sku110k_val_000000.jpg`; some box labels overlap on this dense scene. No app features were fabricated for screenshots.

Four additional screenshots capture the separately running Vite 3D experiment at `http://127.0.0.1:5174/`: overview, rendered Three.js warehouse, demo operations, and the cards linking to the eight real Streamlit screens. These are illustrative frontend content; the experiment does not load the Streamlit database or perform YOLO inference. The Vite root page returned HTTP 200 during verification.

## Environment observations

- `.venv`: Python 3.11.9, Streamlit 1.68.0, Ultralytics 8.3.185, OpenCV 4.14.0, pytest 8.4.2.
- The temporary server was stopped after captures. Its copied DB is in the OS temporary folder; the repository `data/smartfulfill.db` was not opened by the app run.
