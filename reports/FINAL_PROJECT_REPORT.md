# SmartFulfill AI 2.0 — Project Report

## Summary

SmartFulfill AI 2.0 extends the existing eight-page Streamlit warehouse prototype with an opt-in, persistent, animated digital twin. The existing inventory CRUD, manual order fulfilment, A* routing, YOLO inference, analytics, and SQLite records remain available. Autonomous work starts only after the user presses Start Simulation.

## Delivered capabilities

- Animated Plotly warehouse map with storage locations, static and user-added obstacles, picking, packing, dispatch, charging, entry cells, robot position interpolation, movement trail, state, destination, and battery.
- Persisted controls, route state, robot runtime, tasks, order lifecycle, activity events, and experiment runs using additive SQLite tables.
- Multi-robot order assignment by priority, route finding and re-planning, collision avoidance, low-battery charging, virtual pickup, one-time transactional stock deduction, packing/dispatch, and return path.
- Preserved manual fulfilment, order cancellation, stock reservation, product edits, and the same eight navigation labels.
- Route strategy comparison and fixed-seed experiment; exact stop-order enumeration is limited to six stops.
- Explicit COCO/custom detector selection and user-data detection training, evaluation, and export scripts. The custom model is only selectable after actual weights are installed.
- Documentation, workflow diagrams, demo guide, and test coverage for the new controls and services.

## Architecture and data safety

Streamlit calls separated order, inventory, YOLO, routing, analytics, and simulation services. Existing SQLite business tables are not dropped or rebuilt. New `simulation_state`, `robot_runtime`, `simulation_jobs`, `dynamic_obstacles`, `activity_log`, `order_runtime`, and `experiment_results` tables are created additively. A pre-change SQLite copy and source manifest are in `reports/`; see `baseline_before_smartfulfill_2_0.md`.

The simulation is local and deterministic per tick. It is not an industrial-grade multi-agent planner; robot moves are resolved on a discrete grid and waiting/replanning is used where paths conflict.

## Experiment

Seed 42, 12 scenarios sampled from actual local product locations: sequential A* mean 39.5 cells, nearest-neighbour plus A* 36.0 cells (8.86% reduction), and exhaustive A* stop-order search 35.0 cells (11.39% reduction). Estimated time and idle values are simulated. Method, assumptions, and results are in `baseline_vs_optimized_experiment.md`.

## AI/ML and cloud scope

The default detector remains a pretrained YOLOv8n COCO model, not an SKU detector. The existing AI Product Detection page evaluates it against a bounded, labelled SKU-110K validation sample using class-agnostic IoU matching. Measured localisation metrics and the protocol are documented in [SKU-110K evaluation](../docs/sku110k_evaluation.md); they do not represent SKU recognition. The inventory page also provides a conservative forecast from completed local orders, and the robot simulator supports explicit failure scenarios. Robots, route times, and fulfillment remain simulated. Amazon/AWS references are conceptual future integrations only; this project uses no AWS credentials, cloud endpoints, or paid APIs.

## Verification

See `FINAL_EXECUTION_AND_VERIFICATION_REPORT.md` for environment, legacy and new test results, live Streamlit checks, database integrity and screenshot status. This report is updated after the final verification pass.
