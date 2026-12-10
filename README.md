# SmartFulfill AI

A local academic warehouse automation simulation using Streamlit, SQLite, A* pathfinding, and optional YOLOv8n CPU inference. This is an independent prototype, not an Amazon product, and it does not control real robots.

**Live app:** [Open SmartFulfill AI on Streamlit](https://ml-cca-mxhriosdrzud3ekgxaha3x.streamlit.app/)

**Interactive 3D frontend:** [Open SmartFulfill AI 3D on Render](https://smartfulfill-ai-vypu.onrender.com/)

## Features

- Warehouse dashboard backed by local persistent SQLite data.
- Product inventory CRUD, search, category filters, location assignment, stock validation, and low-stock alerts.
- Customer order creation, stock validation, pending cancellation, fulfillment status, and transaction-safe one-time deductions.
- Two simulated mobile robots, obstacle-aware A* paths, nearest-neighbour route sequencing, and virtual picking/packing.
- Opt-in warehouse digital twin with live shelf, robot, route, obstacle, order and task visualization; robots show idle, moving, picking, delivering, charging, and unavailable states.
- Priority-first multi-robot task allocation checks route reachability, battery reserve, an explicit 20 product-unit simulated carrying limit, and recorded busy-tick utilization when balancing eligible assignments. An unstarted task can be reassigned atomically before the first stock pick.
- Dynamic obstacle and occupancy checks replan blocked robot routes. Route Optimisation compares shortest paths with an event-weighted heuristic using actual waiting and reroute cells recorded in the last 24 hours.
- Operational analytics report active robots, completed and pending orders, average fulfilment time, robot utilization, average travel per completed order, blocked-route waits, and task reassignments from SQLite records.
- Consistent dark navy, cyan, and violet command interface across the same eight Streamlit screens, with responsive layouts, clearer active navigation, status indicators, and dark warehouse plots.
- Optional, read-only Three.js warehouse visualization on the existing Warehouse Overview, disabled by default via `WAREHOUSE_3D_ENABLED=false`; it reads current inventory, open orders, obstacles, robot positions, and planned routes through existing services, with the 2D map kept as fallback.
- Same-stop route comparisons and fixed-seed local experiments (sequential, nearest-neighbour, and exact stop-order search for up to six stops).
- Upload or camera capture for real YOLOv8n COCO object detection. Failures are shown; demo mode never fabricates detections.
- On-page SKU-110K evaluation using a bounded 64-image, original validation-split sample, IoU-based precision/recall/F1/mAP, and measured CPU inference time.
- Optional YOLO warehouse detector training/validation/export workflow using user-supplied labelled detection data.
- Detection history, route metrics, order analytics, conservative demand forecasts, and measured class-agnostic SKU-110K evaluation.
- Reproducible orchestration tests cover allocation eligibility, capacity and battery limits, task reassignment, congestion-aware routes, metrics, and persisted restart recovery.
- Pytest suite and academic project documentation.

## Screenshots

Screenshots below were captured from the running Streamlit application using the local sample database copy. The YOLO result is real CPU inference on a labeled SKU-110K validation image; its dense-scene labels overlap. Coordinated routes are a read-only preview.

![SmartFulfill AI dashboard](docs/screenshots/dashboard.png)

![Inventory management](docs/screenshots/inventory-management.png)

![Customer order workflow](docs/screenshots/order-fulfilment.png)

![Real YOLOv8n inference](docs/screenshots/yolo-object-detection-detail.png)

![AI Product Detection page](docs/screenshots/ai-product-detection-page.png)

![Coordinated multi-robot route preview](docs/screenshots/multi-robot-coordination.png)

![Live warehouse digital twin map](docs/screenshots/robot-twin-live-map.png)

More screenshots: [product form](docs/screenshots/product-management.png), [dataset evaluation](docs/screenshots/ai-dataset-evaluation.png), [single-robot route](docs/screenshots/robot-route-optimisation.png), [robot simulation](docs/screenshots/robot-simulation.png), [analytics](docs/screenshots/analytics-dashboard.png), and [about](docs/screenshots/about-project.png). The isolated frontend's [overview](docs/screenshots/smartfulfill-3d-overview.png), [interactive warehouse](docs/screenshots/smartfulfill-3d-warehouse.png), [sample operations](docs/screenshots/smartfulfill-3d-operations.png), and [links to existing screens](docs/screenshots/smartfulfill-3d-existing-screens.png) are also available. The 3D experiment is a separate illustrative frontend and is not the redesigned Streamlit application.

## Documentation package

- [Project overview](docs/PROJECT_OVERVIEW.md) · [architecture](docs/ARCHITECTURE.md) · [engineering decisions](docs/ENGINEERING_DECISIONS.md) · [AI/ML implementation](docs/AI_ML_IMPLEMENTATION.md) · [testing and verification](docs/TESTING_AND_VERIFICATION.md)
- [Eight source code snippets](docs/code-snippets/README.md)
- [Documentation package index](documentation-package/DOCUMENTATION_INDEX.md)
- [Download complete documentation package](documentation-package/SmartFulfillAI_Documentation.zip)

The package documents genuine local inference and UI captures. The 3D frontend linked above is a separate illustrative demo and does not connect to the Streamlit backend. The optional Streamlit component is built from its isolated frontend workspace and uses application snapshots rather than demo data.

## Windows 10/11 setup

Install Python 3.10 or 3.11 (64-bit). From this project folder run:

```powershell
python -m venv .venv
.venv\Scripts\activate
python -m pip install --upgrade pip
python scripts/install_requirements.py
python scripts/initialize_database.py
streamlit run app.py
```

Alternatively run `start.bat` after installing dependencies. The first YOLO model run may download `yolov8n.pt` from the network. To download explicitly, run `python scripts/download_model.py`. If download is unavailable, all database, order, routing, and simulation features remain available; detection shows a clear error. CPU-only mode is used. Do not install CUDA for this project.

SQLite data lives at `data/smartfulfill.db`. Initialization does not delete data and only loads starter products if the product table is empty. Back up that file before moving or resetting the project.

The runtime installer uses `opencv-python-headless`, replacing Ultralytics' transitive GUI-enabled OpenCV package. SmartFulfill uses no OpenCV GUI APIs. Run the installer in the active environment when updating dependencies. `pip check` may still report Ultralytics' upstream `opencv-python` metadata requirement; the headless wheel supplies the same `cv2` module, and this project installer verifies exactly one OpenCV distribution is installed.

The 2.0 schema additions are additive. At startup, an interrupted RUNNING digital twin changes to PAUSED and resumes only after an explicit user action. Order creation alone never starts autonomous processing. Existing manual order fulfilment and the original eight modules remain available. See [warehouse simulation](docs/warehouse_simulation.md), [AI/ML methodology](docs/ai_ml_methodology.md), [system diagrams](reports/workflow_diagrams.md), and the [seed 42 experiment](reports/baseline_vs_optimized_experiment.md).

The **AI Product Detection** page can load a bounded sample of SKU-110K's real labeled validation split and evaluate the existing checkpoint. Dataset images remain local in `data/sku110k/` and are excluded from Git because the dataset is for academic/non-commercial use only. See [SKU-110K evaluation protocol and measured results](docs/sku110k_evaluation.md).

To opt in to the bundled 3D view locally, set `WAREHOUSE_3D_ENABLED=true` in the environment. The component is optional and defaults off until deployment verification. Its sources are in `experiments/smartfulfill-3d/streamlit_component/`; build them with `npm ci` and `npm run build:streamlit-component` from `experiments/smartfulfill-3d/`. The generated bundle is included under `components/warehouse_3d/frontend/build`, so Python deployment does not require Node. Disable it with `WAREHOUSE_3D_ENABLED=false` to return to the existing overview. Product records have no image/logo field, so the 3D view uses stock-aware category markers instead of fabricated product imagery.

## Optional AWS integrations

Local mode remains the default: SQLite, local files, CPU inference, and the simulated robot twin work without AWS credentials. Optional settings are shown in the credential-free .env.example; cloud SDK dependencies are isolated in requirements-cloud.txt. The AI Product Detection page can explicitly store an image or import a labeled dataset from configured object storage. Optional SageMaker inference and a confirmed training-job workflow are available when configured. IoT MQTT utilities validate and publish simulated telemetry only when explicitly connected.

AWS integrations have not been verified against live AWS resources. No resources are provisioned on startup, and this change was not deployed to EC2. See [AWS architecture](AWS_ARCHITECTURE.md), [EC2 deployment guide](AWS_DEPLOYMENT_GUIDE.md), [S3 integration](AWS_S3_INTEGRATION.md), [RDS migration](AWS_RDS_MIGRATION.md), [SageMaker guide](AWS_SAGEMAKER_GUIDE.md), [IoT Core guide](AWS_IOT_CORE_GUIDE.md), [security guide](AWS_SECURITY_GUIDE.md), [cost guide](AWS_COST_AND_DEPLOYMENT_GUIDE.md), and [AWS test report](AWS_TEST_REPORT.md).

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

Robot routes operate on a small discrete grid. Multi-stop optimization uses a nearest-neighbour heuristic and is not globally optimal. The congestion route uses observed waiting/reroute events as soft costs; it is not a trained congestion predictor. The 20 product-unit robot capacity and simulated speed/time are explicit model assumptions, not physical specifications or measured warehouse performance. The optional IoT adapter supports schema-validated messages but does not claim physical robot connectivity.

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
