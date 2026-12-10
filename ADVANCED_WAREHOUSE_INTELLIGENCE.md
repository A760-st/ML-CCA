# Advanced warehouse intelligence

This document describes the additions layered into the existing eight-page Streamlit application. The project remains a local warehouse simulation, not a physical Amazon system.

## Implemented in this increment

- Coordinated Route Optimisation uses space-time A*, cell and edge reservations, safe waits, bounded alternate stop orders, priority ordering, battery reserve screening, and current obstacles/robot occupancy.
- Customer Orders contains a read-only batch preview grouped by urgency and nearby/shared pick cells. It compares separate-trip and combined-tour estimates using real pending order contents.
- Inventory Management can run a chronological moving-average holdout evaluation using completed orders with stock deductions.
- Performance Analytics shows real wait/reroute/obstacle event counts and regional fleet density. Congestion prediction is explicitly withheld because no labelled future congestion outcomes exist.
- The reproducible route experiment now records coordinated fleet preview metrics alongside the existing route strategies without claiming incomparable percentage improvements.
- The existing digital twin already simulates shelf arrival, timed picking, transactional stock deduction, packing, dispatch and return. This increment reuses that workflow.

## Existing functionality reused

The same app entry point, eight navigation pages, SQLite business schema, A* implementation, nearest-neighbour optimizer, route comparison, robot runtime, task lifecycle, and order fulfilment services remain in use. No new database migration or runtime package is required.

## Data limits

All order history is local prototype or simulated data. Forecast metrics are shown only when enough chronological observations exist. The activity log contains traffic events and live state but no verified outcome labels for future congestion; therefore there is feature/readiness reporting only, with no trained model, confidence score, or prediction claim.

## Run and test

```powershell
.\.venv\Scripts\python.exe -m streamlit run app.py
.\.venv\Scripts\python.exe -m pytest -q
```

See [battery scheduling](BATTERY_AWARE_SCHEDULING.md), [batch preview](INTELLIGENT_ORDER_BATCHING.md), [warehouse ML readiness](WAREHOUSE_ML_DOCUMENTATION.md), and [digital-twin experiments](DIGITAL_TWIN_EXPERIMENTS.md).
