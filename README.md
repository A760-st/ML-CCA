# SmartFulfill AI

A local academic warehouse automation simulation using Streamlit, SQLite, A* pathfinding, and optional YOLOv8n CPU inference. This is an independent prototype, not an Amazon product, and it does not control real robots.

**Live app:** [Open SmartFulfill AI on Streamlit](https://ml-cca-mxhriosdrzud3ekgxaha3x.streamlit.app/)

**Interactive 3D frontend:** [Open SmartFulfill AI 3D on Render](https://smartfulfill-ai-vypu.onrender.com/)

## Features

- Warehouse dashboard backed by local persistent SQLite data.
- Product inventory CRUD, search, category filters, location assignment, stock validation, and low-stock alerts.
- Customer order creation, stock validation, pending cancellation, fulfillment status, and transaction-safe one-time deductions.
- Two simulated mobile robots, obstacle-aware A* paths, nearest-neighbour route sequencing, and virtual picking/packing.
- Opt-in autonomous warehouse digital twin with animated movement, pause/resume/reset, multi-robot assignment, battery charging, dynamic obstacles, and persistent event log.
- Same-stop route comparisons and fixed-seed local experiments (sequential, nearest-neighbour, and exact stop-order search for up to six stops).
- Upload or camera capture for real YOLOv8n COCO object detection. Failures are shown; demo mode never fabricates detections.
- On-page SKU-110K evaluation using a bounded 64-image, original validation-split sample, IoU-based precision/recall/F1/mAP, and measured CPU inference time.
- Optional YOLO warehouse detector training/validation/export workflow using user-supplied labelled detection data.
- Detection history, route metrics, order analytics, conservative demand forecasts, and measured class-agnostic SKU-110K evaluation.
- Pytest suite and academic project documentation.

## Windows 10/11 setup

Install Python 3.10 or 3.11 (64-bit). From this project folder run:

```powershell
python -m venv .venv
.venv\Scripts\activate
python -m pip install --upgrade pip
pip install -r requirements.txt
python scripts/initialize_database.py
streamlit run app.py
```

Alternatively run `start.bat` after installing dependencies. The first YOLO model run may download `yolov8n.pt` from the network. To download explicitly, run `python scripts/download_model.py`. If download is unavailable, all database, order, routing, and simulation features remain available; detection shows a clear error. CPU-only mode is used. Do not install CUDA for this project.

SQLite data lives at `data/smartfulfill.db`. Initialization does not delete data and only loads starter products if the product table is empty. Back up that file before moving or resetting the project.

The 2.0 schema additions are additive. At startup, an interrupted RUNNING digital twin changes to PAUSED and resumes only after an explicit user action. Order creation alone never starts autonomous processing. Existing manual order fulfilment and the original eight modules remain available. See [warehouse simulation](docs/warehouse_simulation.md), [AI/ML methodology](docs/ai_ml_methodology.md), [system diagrams](reports/workflow_diagrams.md), and the [seed 42 experiment](reports/baseline_vs_optimized_experiment.md).

The **AI Product Detection** page can load a bounded sample of SKU-110K's real labeled validation split and evaluate the existing checkpoint. Dataset images remain local in `data/sku110k/` and are excluded from Git because the dataset is for academic/non-commercial use only. See [SKU-110K evaluation protocol and measured results](docs/sku110k_evaluation.md).

## Tests

```powershell
pip install -r requirements-dev.txt
python -m pytest -q
```

GitHub Actions runs the lightweight regression suite on every push and pull request. Optional training experiments from the ML-CCA review package were not made runtime dependencies: fine-tuning and learned dispatch require separate data, compute, and validation, while the existing CPU-safe detector and rule-based dispatch remain the operational defaults.

## Project layout

`backend/` contains database and application services; `ai/` contains image validation, YOLO management, recognition mapping, and evaluation helpers; `robotics/` contains the warehouse grid, A*, route sequencing, and robot state; `dashboard/` contains interface styling; `data/` has starter CSV/JSON; `tests/` has automated tests; `reports/` and `docs/` contain design and academic documentation.

## Detection scope and limitations

The default model is pretrained on COCO classes, not warehouse-specific SKUs. The AI Product Detection page can evaluate its loaded checkpoint against a bounded 64-image labelled SKU-110K validation sample. The saved results use a documented class-agnostic object-localisation protocol; they do not measure SKU identity. The downloaded dataset and model weights are local and ignored by Git. See [the evaluation protocol and measured results](docs/sku110k_evaluation.md). YOLOv8 software/model licensing should be reviewed for the intended use.

Robot routes operate on a small discrete grid. Multi-stop optimization uses a nearest-neighbour heuristic and is not globally optimal. The simulated speed/time is an illustrative model parameter, not measured warehouse performance. AWS and Amazon services are described only as context or future integration options; no cloud credentials or remote connections are used.

## Troubleshooting

- **YOLO install/download fails:** verify Python version, internet access, and disk space. The non-vision features work without the model. See `models/README.md`.
- **Windows install errors:** use 64-bit Python 3.10/3.11 and recreate `.venv` if it was made with another Python version.
- **Port in use:** run `streamlit run app.py --server.port 8502`.
- **Database lock:** close other app instances; SQLite serializes writes.
- **Reset sample database:** make a backup first, then remove `data/smartfulfill.db` and rerun initialization. This deletes local project data.

## Optional custom warehouse classifier

For labelled warehouse-specific images, arrange the source as `labelled_images/<class-name>/<image>.jpg` with at least two images per class. Run:

```powershell
python scripts/train_custom_classifier.py labelled_images --output data/custom_classifier --epochs 10
```

The script makes a seeded train/validation split and trains a separate lightweight YOLOv8n classification model on CPU. It does not replace or modify the app's pretrained COCO object detector. Training needs the Ultralytics/PyTorch dependencies and labelled images; evaluate the model on independent held-out examples before relying on it. It does not claim a classifier result until training actually completes.

## Optional warehouse object detector

For bounding-box detection (rather than image classification), provide images and YOLO labels under `data/custom_detection/images/{train,val}` and `data/custom_detection/labels/{train,val}`. Run `scripts/prepare_detection_dataset.py`, then `scripts/train_custom_detector.py` and `scripts/evaluate_custom_detector.py`. Copy reviewed best weights to `models/warehouse_detector.pt` to expose the custom-model choice in the UI. The default remains the pretrained COCO detector. See [AI/ML methodology](docs/ai_ml_methodology.md) for exact label format and commands.

## Live demo

1. Open **Robot Simulation** and press **Start Simulation**.
2. Add a random order or create a custom order in **Customer Orders**. Orders wait safely until the simulation is running.
3. Watch the robot trail, destination, battery and persisted activity events. Try adding a free-aisle obstacle to see route re-planning.
4. Pause and resume to verify state is retained. Reset clears the visual trail/tick only and never reverses completed work.
5. Use **Performance Analytics** to run the reproducible local route experiment. It does not modify live orders or stock.

More detail is in [demonstration instructions](reports/DEMONSTRATION_GUIDE.md).
