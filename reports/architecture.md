# System architecture

## Components

`app.py` is the Streamlit composition layer. It calls backend services and renders interactive data tables, forms, Plotly charts, and a grid visualization. `backend/database.py` owns SQLite schema creation, foreign-key enforcement, and transaction context management. Inventory, order, warehouse, analytics, and fulfilment modules encapsulate operational behavior. `ai/` validates images, loads YOLO lazily, performs CPU inference, maps a constrained set of COCO classes, and records actual model results. `robotics/` contains the grid, A*, multi-stop heuristic, and robot state machine.

## Data flow

A customer order is validated against current inventory when submitted. A pending order may be cancelled without changing stock. Fulfilment reserves an available robot record, computes a path from its last persisted position through requested product coordinates to packing, validates the full set of stock requirements again, then updates inventory, order status, robot totals, and metrics in a transaction. A stock shortfall raises an error and does not commit deductions. Detection accepts an image in memory, validates its size and content, performs actual model prediction, renders boxes, and saves detection metadata only after successful inference.

## Database

SQLite tables represent products, inventory locations, orders, order items, robots, picking tasks, simulation runs, detection history, and fulfilment metrics. Foreign keys and checks constrain quantities and lifecycle values. Indexes cover order status, item lookup, and product category. `scripts/initialize_database.py` creates missing schema and starter content without deleting existing records.

## Reliability and scope

Database access is local, with transaction boundaries for multi-row changes. There are no remote APIs, cloud dependencies, credentials, or physical robot controls. The nearest-neighbour stop planner is a lightweight heuristic; A* computes shortest individual grid legs under unit movement costs. This is an academic simulation, not a production warehouse controller.
