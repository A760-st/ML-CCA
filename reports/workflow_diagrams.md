# System diagrams

## Architecture

```mermaid
flowchart LR
  UI[Streamlit: existing 8 modules] --> O[Order service]
  UI --> I[Inventory service]
  UI --> D[YOLO detector]
  UI --> S[Opt-in simulation service]
  O --> DB[(SQLite: legacy + additive tables)]
  I --> DB
  D --> DB
  S --> R[Robot runtime + A*]
  R --> DB
  S --> A[Persisted activity log]
  A --> DB
  UI --> X[Route comparison and experiments]
```

## Order and robot workflow

```mermaid
flowchart TD
  A[Order submitted; inventory reserved] --> B{Simulation RUNNING?}
  B -- no --> C[Remain pending; manual fulfilment remains available]
  B -- yes --> D[Validate available stock and priority queue]
  D --> E[Assign one idle robot; persist picking task]
  E --> F[A* navigate to product locations]
  F --> G{Blocked or occupied?}
  G -- yes --> H[Wait or recalculate around obstacle]
  H --> F
  G -- no --> I[Animate movement; drain battery]
  I --> J[Pick once in transaction; update inventory]
  J --> K[Pack and dispatch]
  K --> L[Return to charger/base; complete order]
```

## Robot navigation flow

```mermaid
flowchart TD
  T[Simulation tick] --> Q[Queue pending orders by priority]
  Q --> A[Assign available robot if route and battery allow]
  A --> M[Advance interpolated motion]
  M --> C{Next cell blocked, occupied, or reserved?}
  C -- yes --> P[Replan with A* or wait]
  C -- no --> N[Move; append trail; update battery/distance]
  P --> M
  N --> Z{At pick, pack, dispatch, or charger?}
  Z -->|Pick| W[Wait and deduct each order line once]
  Z -->|Pack| X[Set PACKING lifecycle]
  Z -->|Dispatch| Y[Set DISPATCHED and store metrics]
  Z -->|Charger| B[Recharge]
  Z -->|No| E[Persist and await next pulse]
  W --> E
  X --> E
  Y --> E
  B --> E
```

## Additive database design

```mermaid
erDiagram
  ORDERS ||--o{ ORDER_ITEMS : contains
  ORDERS ||--|| ORDER_RUNTIME : lifecycle
  ORDERS ||--o| SIMULATION_JOBS : executed_as
  ROBOTS ||--|| ROBOT_RUNTIME : runtime
  ROBOTS ||--o{ PICKING_TASKS : assigned
  PICKING_TASKS ||--o| SIMULATION_JOBS : tracked_by
  ORDERS ||--o{ ACTIVITY_LOG : events
  ROBOTS ||--o{ ACTIVITY_LOG : emits
  SIMULATION_STATE ||--o{ ROBOT_RUNTIME : controls
  EXPERIMENT_RESULTS }o--|| SIMULATION_STATE : independent_of_live_run
```

Legacy products, inventory, orders, order items, robots, tasks, simulation runs, detection history and fulfilment metrics remain in place. New state is stored in `simulation_state`, `robot_runtime`, `simulation_jobs`, `dynamic_obstacles`, `activity_log`, `order_runtime`, and `experiment_results`.
