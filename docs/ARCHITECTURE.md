# SmartFulfill AI architecture

## Implemented application architecture

The running application is a single Streamlit entry point. `app.py` selects one of eight screens and calls Python modules directly; it is not a separate React frontend. Service modules own business operations. `backend/database.py` creates additive SQLite tables, enforces foreign keys, and provides connection/transaction contexts. The UI renders Streamlit forms/tables and Plotly charts.

```mermaid
flowchart LR
  User[User] --> UI[Streamlit app.py<br/>8 existing screens]
  UI --> INV[Inventory service]
  UI --> ORD[Order service]
  UI --> FUL[Fulfilment engine]
  UI --> CV[Image processor + YOLO detector]
  UI --> ROUTE[A* + coordinated preview + congestion routing]
  SIM --> ALLOC[Capacity/battery/workload-aware task allocator]
  UI --> SIM[Opt-in digital twin simulation service]
  UI --> AN[Analytics and forecast services]
  INV --> DB[(SQLite database)]
  ORD --> DB
  FUL --> DB
  CV --> MODEL[YOLOv8n COCO checkpoint<br/>CPU inference]
  CV --> DB
  ROUTE --> GRID[Warehouse grid + A*]
  SIM --> GRID
  SIM --> DB
  ALLOC --> GRID
  AN --> DB
```

The source-supported modules are `app.py`, `backend/{database,inventory_service,order_service,fulfilment_engine,analytics_service}.py`, `ai/{image_processor,model_manager,detector,evaluation}.py`, and `robotics/{warehouse_map,astar,route_optimizer,coordinated_routes,congestion_routing,task_allocator,simulation_service}.py`.

`dashboard/styles.py` supplies the shared dark visual system for all eight existing pages. `.streamlit/config.toml` sets the app-wide dark theme and Plotly palette; `app.py` applies a common page kicker, active sidebar styling, data cards, and consistent dark warehouse charts. This is a presentation layer only: page selection, service calls, and persistence continue through the existing Streamlit entry point.

The optional Three.js scene is a Streamlit custom component in `components/warehouse_3d/`. It is guarded by `WAREHOUSE_3D_ENABLED` (default `false`) and consumes a sanitized, read-only snapshot assembled in the existing Warehouse Overview from inventory, orders, robot snapshots, obstacles, and warehouse layout services. The frontend can select product and robot markers for details, but does not write state or calculate routes. The existing Plotly map is always rendered as a fallback. Its frontend is built in the isolated `experiments/smartfulfill-3d/` npm workspace into static assets served by Streamlit; Node is not a Python runtime dependency.

## UI and request/data flow

Streamlit dispatches the selected sidebar page in `app.py`. Form submissions call service functions within the same Python process. There is no separate HTTP backend or REST API in this architecture. The 3D frontend under `experiments/smartfulfill-3d/` is separately deployable static content with illustrative local constants; it does not call the Streamlit backend.

## Database architecture

SQLite stores product metadata and inventory separately, with order lines referencing products. `transaction()` provides transaction boundaries for multi-table changes. Initialization uses `CREATE TABLE IF NOT EXISTS` and additive migration helpers; it does not rebuild legacy business tables. Tables include products, inventory, orders, order items, robots, picking tasks, simulation runs, detection history, fulfilment metrics, simulation state/runtime/jobs, obstacles, activity events, order runtime, and experiment results. Runtime DB files and data are not included in this documentation package.

## Computer vision flow

Image upload/camera bytes enter `ai.image_processor.read_image`, which caps size and decodes to RGB. `ai.model_manager.get_model` lazily loads and caches the chosen YOLO weights while identifying OpenCV, Ultralytics, and checkpoint errors separately. `ai.detector._detect_local` calls `model.predict` with `device='cpu'`, extracts class/confidence/`xyxy` boxes, asks Ultralytics to annotate the result, and records detections after inference. The default checkpoint is COCO pretrained; labels are not SKU identities. SKU-110K evaluation treats all predicted and annotated boxes as a generic class and is documented separately.

## Inventory and orders

Product creation validates required fields, non-negative quantity, and a legal grid cell before writing product, stock/location, and event rows in one transaction. Stock edits cannot go below quantities reserved by open orders. Order creation validates priority and stock available after existing reservations, then inserts the pending order and lines transactionally. The manual fulfilment engine selects a robot, calculates an A* route over pick stops, validates stock again, and applies deductions/metrics within database transactions. Autonomous simulation is opt-in.

## Robot routes and coordination

`robotics.astar.astar` searches a four-neighbour grid using Manhattan distance. `route_optimizer.optimise_stops` selects the nearest reachable next stop and compares distance with the input-sequence baseline; it is a heuristic. `robotics.coordinated_routes.plan_coordinated_routes` greedily distributes product destinations among available robots, accounts for battery reserve, plans over cell-time reservations with cooperative A*, and reports shared-cell, head-on, unreachable, or bounded-replan failures. This remains a read-only preview. The live order allocator in `robotics.task_allocator` selects at most one active order per idle robot and filters candidate routes by priority, remaining battery, an explicit 20 product-unit simulation capacity, and observed busy-tick utilization. It uses routes prepared against current robot occupancy; the existing transactional twin performs movement collision checks and replanning.

`robotics.congestion_routing` compares ordinary A* paths with weighted paths that use actual waiting and route-recalculation cells recorded within the last 24 hours. Every move adds the observed-event penalty to its base cell cost. This explainable heuristic is not trained or presented as a prediction model. A pre-pick reassignment operation moves the existing job, picking task and order to a safe idle robot in one transaction; it refuses reassignment after any pick or stock deduction and leaves the original task untouched if no safe replacement is available.

## Analytics and measured scope

Analytics queries persisted local simulation/order data. Average travel is reported per completed fulfilment record; utilization is busy ticks divided by recorded busy and idle ticks; blocked-route events count actual waiting episodes; reassignments count persisted reassignment events. Moving-average demand forecasts require enough observed demand days and do not automatically change inventory. Route scenario comparisons use modelled grid distances/time estimates, not real warehouse measurements. The package's real inference check and the bounded SKU-110K evaluation results are separated in [verification](TESTING_AND_VERIFICATION.md) and [AI/ML implementation](AI_ML_IMPLEMENTATION.md).

## Proposed or optional integrations

AWS storage/database/SageMaker/IoT adapters and Terraform are optional code paths, not verified live cloud services. The repository's integration docs state live AWS resources were not verified. No architecture diagram here implies an active cloud connection or physical robot link.
