# SmartFulfill AI 2.0 demonstration guide

## Launch

From the project directory:

```powershell
.\.venv\Scripts\python.exe -m streamlit run app.py --server.address 127.0.0.1 --server.port 8501
```

## Recommended 5-minute walkthrough

1. **Warehouse Overview** — show current persisted inventory, open/completed orders, robots and recent order activity.
2. **Customer Orders** — submit a small multi-product order at HIGH priority. It is reserved and stays pending until the simulation is started. Existing synchronous **Fulfil selected order** remains available for the original workflow.
3. **Robot Simulation** — press Start, observe interpolated robot motion, identity, battery, destination, trail, live order board and timestamped activity. Use speed controls, pause, and resume. Add a random order while running if stock allows.
4. **Dynamic obstacle** — add a free aisle location that is ahead of a robot. The simulator avoids occupied cells and recalculates around the new obstacle; remove it after the route event appears.
5. **Inventory Management** — confirm stock changes once at the picking event. Review Demand Forecast & Replenishment; forecast advice stays unavailable when completed-order history is sparse. Do not test duplicate deduction by retrying an already completed order.
6. **Route Optimisation** — select 2–4 products and calculate. Compare same-location strategies; exact stop ordering is exhaustive only through six locations.
7. **Performance Analytics** — run seed 42 with 12 scenarios. Compare reproducible simulation estimates, not real-world warehouse data. Optionally save the result to the local experiment history.
8. **AI Product Detection** — upload an image or use the camera, run the selected actual YOLO model, inspect labels/confidence and the annotation, then explicitly confirm any inventory entry. In Dataset & Model Evaluation, load the bounded SKU-110K sample and run CPU evaluation; the results measure class-agnostic object localisation, not SKU identity. Without `models/warehouse_detector.pt`, the app identifies the COCO model.
9. **Failure scenarios** — in Robot Simulation, take an idle robot offline and restore it, set an available robot's battery low to exercise charging, or simulate an unavailable product before the first pick. The last scenario fails the active order while preserving inventory.

## Safe reset and persistence

Simulation Reset pauses and clears the visualization timeline/trails at current robot cells. It does not reset business records, undo deductions, or cancel jobs. Stop and restart Streamlit while RUNNING to verify that startup pauses the simulation and retains its database state. A pre-change SQLite backup is retained at `reports/smartfulfill_pre_master_prompt_2026-12-07.db` for local recovery; it contains local project records and is not intended for publication.

## Scope

All robots and times are simulated. AI results are real model inference when the model is available. No physical robot, Amazon service, AWS account, or paid external API is used.
