# SmartFulfill AI 2.0 — Project Report

**Project type:** Local CPU-based warehouse and fulfilment simulation
**Application:** Existing eight-page Streamlit project
**Scope:** Educational prototype; no physical robots, Amazon services, or AWS resources are connected.

## Abstract

SmartFulfill AI combines inventory and order management, an opt-in animated warehouse digital twin, multi-robot task allocation, A* route planning, simulated picking and packing, and CPU-based object detection. A bounded sample of labelled SKU-110K validation images supports a genuine class-agnostic box-localization evaluation of the existing YOLOv8n checkpoint. Inventory projections use only completed local prototype orders and are withheld when the history is sparse. All business data remains in SQLite, and the existing eight navigation pages and manual workflows are retained.

## 1. Introduction and problem statement

The project demonstrates how vision, inventory records, order state, route planning, and robot coordination can be connected in one inspectable workflow. It addresses the instructional problem of showing how a requested product maps to a shelf, how a robot can route around obstacles, and how an order affects inventory. It is inspired by public fulfilment-centre concepts; it does not reproduce proprietary industrial control systems.

### Objectives

- Preserve the established application, database, and eight-page navigation.
- Demonstrate CPU object detection without fabricating predictions or claiming SKU recognition.
- Simulate multi-robot navigation, picking, charging, and order dispatch with persistent state.
- Compare route strategies under repeatable local simulation conditions.
- Expose conservative, data-qualified inventory replenishment guidance.
- Verify order and inventory integrity through tests and database checks.

## 2. Case-study context

Amazon publicly describes mobile drive units, robotic arms, computer vision, and systems that bring inventory toward workstations. Those ideas provide context for the prototype’s grid navigation and fulfilment flow [1]. The comparison is conceptual: SmartFulfill has no Amazon affiliation, integration, facility data, or measured Amazon operating results. AWS services including S3, EC2, RDS, SageMaker, and IoT Core are documented only as possible future extensions; the application does not connect to them.

## 3. Existing system and architecture

The app retains its **Warehouse Overview**, **AI Product Detection**, **Inventory Management**, **Customer Orders**, **Robot Simulation**, **Route Optimisation**, **Performance Analytics**, and **About the Project** pages. Streamlit UI code calls separate `backend/`, `ai/`, and `robotics/` modules. SQLite transaction services own products, stock, orders, order lines, robots, tasks, simulation jobs, event logs, and metrics.

The warehouse is a 20 × 14 discrete grid. Four-neighbour A* uses unit edge cost and Manhattan distance; multi-stop optimization compares input order, nearest-neighbour sequencing, and exhaustive stop ordering for up to six stops. Larger tours use the documented heuristic. Robot positions interpolate between cells for display, while route state and order actions are committed in short transactions. Simulation starts only after user action. Reset clears the visual trail/tick and pauses; it does not undo business work.

## 4. Deep learning and labelled dataset

Image upload and browser-camera capture remain on the existing detection page. YOLOv8n runs on CPU and returns actual model labels, confidences, bounding boxes, inference time, and annotated output. A COCO checkpoint is not a warehouse SKU recognizer; only narrow category mappings are used, and unknown labels remain unknown.

SKU-110K is a dense retail-shelf detection benchmark with one generic `object` class. The loader retrieves 64 labelled images individually from the original validation split, verifies image/annotation pairs, and avoids downloading the full archive. The source is restricted to academic, non-commercial use with attribution [2]. The local sample remains git-ignored.

### Evaluation protocol

Because the checkpoint uses COCO labels while the benchmark has one generic class, evaluation is explicitly class-agnostic: predicted categories are ignored and every predicted box is treated as `object`. Predictions are greedily matched one-to-one to ground-truth boxes by IoU. Precision, recall, and F1 use confidence ≥0.25 and IoU ≥0.50. AP sorts predictions globally by confidence and uses 101-point interpolation; mAP@0.5:0.95 averages IoU thresholds 0.50 through 0.95. Inference time averages CPU `model.predict` duration per image, excluding metric computation. This evaluates localization, not individual SKU recognition.

The saved local run evaluated 64 validation images and 9,593 labelled boxes with `models/yolov8n.pt` on CPU:

| Metric | Measured result |
|---|---:|
| Precision | 86.76% |
| Recall | 3.83% |
| F1-score | 7.33% |
| mAP@0.5 | 28.02% |
| mAP@0.5:0.95 | 12.28% |
| Average inference | 494.7 ms/image |

These figures belong to that checkpoint, sample, and protocol. The low recall is reported without adjustment. See the [evaluation details](sku110k_evaluation.md).

## 5. Digital twin and multi-robot coordination

Warehouse Overview and Robot Simulation share the same persisted digital twin. The Plotly grid marks storage locations, stations, static and user-added obstacles, robot trails, state, battery, and route destinations. The overview refreshes operational status periodically; the simulation page exposes start, pause, resume, reset, and speed controls. Two robots are created initially; the user can add further robots where free spawn cells exist.

Pending work is ordered by priority. Available robots receive feasible routes, collisions and occupied cells are avoided, and a blocked route can be recalculated. Battery is consumed by simulated motion; robots below the reserve threshold are sent to a charging station before accepting new work. Assignment events record priority, battery, route distance, and the selection rationale. Users can inject idle-robot unavailability and low-battery scenarios. The product-unavailable fault is limited to before the first pick, so it fails the order without deducting stock.

### Picking and order lifecycle

The virtual picking path assigns an order, navigates to stored coordinates, enters a simulated pick state, confirms the pick event, updates the order line once transactionally, and routes through packing and dispatch. A virtual gripper status is shown for active tasks. No real gripper, camera feedback loop, or physical manipulation exists. Manual order fulfilment remains available. Stock reservations are checked at order creation; deductions occur only at the successful pick/fulfilment boundary. Duplicate work is rejected or protected by the line deduction flag.

## 6. Predictive inventory intelligence

The existing Inventory Management page now includes a 28-day demand view derived only from completed order lines with an actual stock deduction. It computes a daily moving average, seven-day estimate, safety stock, reorder point, suggested quantity, and a risk band. Forecasts remain blank until there are at least five distinct demand days. Local orders may be entered by a user or generated by the simulation; they are not an external sales feed or proof of future demand. Recommendations do not modify stock. The user must continue to approve stock changes through the existing controls.

## 7. Logistics optimization and analytics

Route Optimisation compares identical starts, stops, destinations, and obstacles; it reports distance and turn information where the selected strategy can be computed. Nearest-neighbour sequencing is labelled a heuristic, not a global optimum. Performance Analytics uses persisted order/fulfilment records, route experiments, detection history, and per-robot busy/idle simulator ticks. Fixed-seed experiments are reproducible local simulations, not real-world productivity evidence. Forecast history and charts are labelled as prototype data.

## 8. Failure recovery and integrity

The app supports controlled aisle blockage and rerouting, low battery and charging, idle robot unavailability/restoration, and a pre-pick unavailable-product failure. The latter marks the order/task/job failed, frees the robot, logs the event, and leaves stock unchanged. Active work cannot be taken offline through the idle-robot control. The simulation records events rather than inventing a live activity feed.

Before this enhancement, the live SQLite database was copied to `reports/smartfulfill_pre_master_prompt_2026-12-07.db`. The snapshot had `integrity_check=ok`, zero foreign-key errors, and contained 18 products, 18 inventory rows, one order, two order items, and two robots. The enhancement uses no schema migration and did not change those live counts. SQLite and inventory tests use isolated temporary databases.

## Visual evidence

The current Warehouse Overview was visually checked against the running application. The screenshot shows the warehouse map, robot/order summary, stock alert, and event activity from the local database.

![Warehouse Overview screenshot](../reports/screenshots/warehouse-overview.png)

The SKU-110K evaluation chart is generated from the saved CPU evaluation results.

![Measured SKU-110K evaluation metrics](../reports/charts/sku110k-evaluation.svg)

## 9. Verification and measured results

The current automated suite reports **27 passed**. `compileall`, `pip check`, and `git diff --check` completed successfully. Streamlit AppTest rendered all eight pages without exceptions; it found one image upload control and one camera control on AI Product Detection, the forecast section on Inventory Management, and the utilization chart on Performance Analytics. A real YOLOv8n CPU smoke test on a sample image returned 23 detections (about 5.6 seconds for that first local inference); this is a functionality check, not a detector benchmark. The running app health endpoint returned HTTP 200. The live SQLite database still reports `integrity_check=ok` and zero foreign-key errors.

The suite covers database and order transactions, duplicate stock deduction prevention, route planning, simulation pause/resume, obstacles/collisions, deterministic experiments, dataset parsing, evaluation metrics, sparse forecast handling, three-robot priority assignment, low-battery reassignment, and pre-pick failure recovery. UI automation does not constitute a full physical-robot or concurrent-user validation.

## 10. Limitations and future work

The default detector is a COCO model; class-agnostic SKU-110K evaluation measures generic localization only. The validation sample is small, and its performance must not be generalized to warehouses. Forecasts use sparse local order history and a simple moving average; they are not a trained demand model. Robot motion, pick durations, order generation, and route experiments are simulations. The single-process SQLite design is for local educational use, not concurrent production workloads. Future work could add a separately reviewed warehouse detector, richer demand history with uncertainty analysis, more sophisticated fleet scheduling, sensor-in-the-loop picking, and an explicitly configured external persistence layer.

## Conclusion

SmartFulfill AI extends its existing app into a more complete warehouse teaching prototype while preserving established workflows and data. It integrates genuine model inference and a labelled benchmark evaluation, makes simulations observable and testable, and reports uncertainty where evidence is limited. The project remains a local educational simulation and makes no claim of industrial deployment or measured Amazon performance.

## References

1. [Amazon Robotics: robots inside fulfilment centres](https://www.aboutamazon.com/news/operations/amazon-robotics-robots-fulfillment-center).
2. [SKU-110K authors’ repository and academic/non-commercial terms](https://github.com/eg4000/SKU110K_CVPR19).
3. [Goldman et al., “Precise Detection in Densely Packed Scenes,” CVPR 2019](https://openaccess.thecvf.com/content_CVPR_2019/html/Goldman_Precise_Detection_in_Densely_Packed_Scenes_CVPR_2019_paper.html).
4. [Ultralytics YOLOv8 documentation](https://docs.ultralytics.com/models/yolov8/).
5. Hart, Nilsson, and Raphael, [“A Formal Basis for the Heuristic Determination of Minimum Cost Paths”](https://doi.org/10.1109/TSSC.1968.300136), 1968.
6. [AWS product documentation](https://docs.aws.amazon.com/); AWS technologies are future-scope references only in this project.
