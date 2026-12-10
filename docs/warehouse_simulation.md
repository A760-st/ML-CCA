# Warehouse digital twin

The digital twin extends the existing Streamlit and SQLite application. The original eight navigation modules and synchronous order fulfilment remain available. Autonomous order work is **opt in**: a pending order is not assigned or picked unless the user starts the simulation.

The existing eight-page Streamlit shell uses a shared responsive navy interface with cyan/violet accents, clear active navigation, consistent metric and table styling, and dark Plotly warehouse views. It does not add or replace pages. The isolated Three.js experiment remains a separate static demo and does not provide access to these live application screens or SQLite state.

An optional Three.js custom component can be enabled in the existing Warehouse Overview with `WAREHOUSE_3D_ENABLED=true`. It receives current product quantities/locations, open order lifecycle/priority, robot state/battery/position/remaining waypoints, and static/dynamic obstacles via a JSON snapshot. It is read-only; Python remains authoritative for routing and simulation. The flag defaults off, and the 2D map remains present below the component as a fallback. Product image assets are not currently part of the product schema, so the twin shows stock-aware category markers rather than invented logos or photographs. Disable with `WAREHOUSE_3D_ENABLED=false` to restore the unchanged default view.

## Controls and run behavior

Open **Robot Simulation** and choose Start. The page animates every 250 ms while status is RUNNING. Pause leaves robot cells, in-flight edges, routes, orders, and deductions persisted. Resume continues from that state. Reset pauses and clears the visual timeline/trails only; it does not rewind inventory or orders. Speed changes movement rate (0.5×, 1×, 2×, 4×). A restart converts a previously RUNNING simulation to PAUSED once, to prevent background work after restart.

Random orders use currently unreserved stock. `robotics.task_allocator` assigns one active job per idle robot and processes URGENT, HIGH, NORMAL, then LOW work. It filters for a feasible A* route, sufficient return-and-pick battery reserve, and a 20 product-unit simulated carrying limit. Among eligible robots, recorded busy-tick utilization and route distance are used as balancing tie-breakers; these are simulator values, not physical robot characteristics. Each accepted order becomes a picking task and persisted simulation job. Robots wait at storage locations, deduct each line once inside the tick transaction, visit packing and dispatch, then return toward a charger. Dynamic obstacles trigger route recalculation. Robot occupancy and in-flight targets are treated as blocked cells; a robot waits when no route is currently available.

Before the first pick, **Take robot offline and reassign** can atomically move an active job, its picking task, and its order to an idle replacement with enough capacity, route reachability, and battery reserve. If the job has already picked stock or there is no safe replacement, the transaction rejects the operation without changing the assignment. The former robot is marked offline only after a replacement is secured.

Battery drains per simulated movement and recharges at a charging station. The warehouse view shows shelves/storage, stations, blocked cells, each robot's active route and trail, destination, battery, and a state-specific color for idle, moving, picking, delivering/returning, charging, and unavailable. Per-robot cards include position, distance, task/order, ETA, and utilization. The existing manual **Fulfil selected order** action continues to run the original synchronous workflow.

Route Optimisation also compares shortest paths with an event-weighted route over the same start, stop order, destination, and blocked cells. Actual waiting and reroute locations from the last 24 hours receive a soft cost. Travel time uses the simulator's 1-cell/second estimate; no learned predictor or measured real-world gain is claimed. Performance Analytics reports actual persisted order, robot, fulfilment, waiting, and reassignment counts. Average distance is per completed order record; utilization is busy ticks divided by busy plus idle ticks.

## Controls API and persistence

`robotics/simulation_service.py` owns simulation controls, order creation, task assignment, motion, obstacles, battery handling, reassignment, and snapshots. `robotics/task_allocator.py` contains the side-effect-free task matching logic; `robotics.congestion_routing.py` contains weighted path search and observed event counts. Each animation pulse and reassignment uses a short `BEGIN IMMEDIATE` transaction. `robot_runtime` persists interpolation and routes; `simulation_jobs` persists phase and pick flags; `activity_log` captures actual events. The extension requires no schema migration and does not rebuild existing business tables.

## State flow

```mermaid
stateDiagram-v2
    [*] --> STOPPED
    STOPPED --> RUNNING: Start
    PAUSED --> RUNNING: Resume
    RUNNING --> PAUSED: Pause / application restart
    RUNNING --> PICKING: validate, queue, assign
    PICKING --> PACKING: all requested lines deducted once
    PACKING --> DISPATCHED: dispatch zone reached
    DISPATCHED --> COMPLETED: robot returns to base
    RUNNING --> CHARGING: battery below threshold
    CHARGING --> RUNNING: charge target reached
```

Order lifecycle updates are persisted separately from the legacy order status column. The status column retains its established accepted values and purpose.
