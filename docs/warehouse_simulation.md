# Warehouse digital twin

The digital twin extends the existing Streamlit and SQLite application. The original eight navigation modules and synchronous order fulfilment remain available. Autonomous order work is **opt in**: a pending order is not assigned or picked unless the user starts the simulation.

## Controls and run behavior

Open **Robot Simulation** and choose Start. The page animates every 250 ms while status is RUNNING. Pause leaves robot cells, in-flight edges, routes, orders, and deductions persisted. Resume continues from that state. Reset pauses and clears the visual timeline/trails only; it does not rewind inventory or orders. Speed changes movement rate (0.5×, 1×, 2×, 4×). A restart converts a previously RUNNING simulation to PAUSED once, to prevent background work after restart.

Random orders use currently unreserved stock. Orders are assigned in priority order to idle, charged robots. Each order becomes a picking task and persisted simulation job. Robots travel using A* legs and the existing multi-stop route optimizer, wait at storage locations, deduct each line once inside the tick transaction, visit packing and dispatch, then return toward a charger. Dynamic obstacles trigger route recalculation. Robot occupancy and in-flight targets are treated as blocked cells; a robot waits when no route is currently available.

Battery drains per simulated movement and recharges at a charging station. Per-robot cards include state, battery, position, distance, task/order, destination, ETA and utilization estimate. Plotly renders interpolated in-flight position and recent trail. The existing manual **Fulfil selected order** action continues to run the original synchronous workflow.

## Controls API and persistence

`robotics/simulation_service.py` owns simulation controls, order creation, task assignment, motion, obstacles, battery handling and snapshots. Each animation pulse uses a short `BEGIN IMMEDIATE` transaction. `robot_runtime` persists interpolation and routes; `simulation_jobs` persists phase and pick flags; `activity_log` captures actual events. Database additions use `CREATE TABLE IF NOT EXISTS` and `INSERT OR IGNORE`; no old tables are rebuilt.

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
