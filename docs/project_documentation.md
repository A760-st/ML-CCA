# SmartFulfill AI
## Deep Learning Based Intelligent Warehouse Automation System

**Academic software project report**  
**Prepared by:** Manus AI  
**Project type:** Local CPU-based warehouse simulation

## Abstract

SmartFulfill AI is a local, interactive simulation of selected intelligent fulfilment-centre workflows. It combines SQLite-backed product inventory and orders, optional YOLOv8n COCO object detection, grid-based robot navigation, A* pathfinding, a nearest-neighbour multi-stop heuristic, and an integrated simulated order-fulfilment process. The application is designed to run without cloud accounts, paid APIs, GPUs, or physical robots. It does not include a labelled dataset; therefore no detection accuracy is reported. Robot travel and operational results are simulation outputs and must not be interpreted as real warehouse performance.

## 1. Introduction

Fulfilment operations coordinate storage, stock visibility, order composition, picking, and packing. Computer vision can provide object-level observations, while inventory systems and route planners can make task execution more structured. This project provides a small-scale educational implementation in which these concepts can be inspected and exercised locally.

## 2. Problem statement

A fragmented process can make it difficult to demonstrate how a detected item relates to its inventory location, how an order is validated, and how a mobile robot could visit requested locations without traversing obstacles. SmartFulfill addresses this instructional problem through a unified simulation and persistent local database.

## 3. Objectives

The objectives are to maintain editable inventory; validate and track customer orders; perform optional real image inference; route simulated robots around obstacles; model virtual picking and packing; calculate simulation metrics; and provide reproducible Windows setup and automated tests.

## 4. Existing and proposed systems

A conventional teaching example often demonstrates computer vision or pathfinding separately. The proposed application joins these parts through a fulfilment service and shared SQLite records. It differs from commercial warehouse systems in scale, sensing, safety controls, physical manipulation, fleet scheduling, and reliability. No claim is made that it matches industrial deployments.

## 5. Literature review and case-study background

Amazon's public materials describe mobile drive units that move inventory and robotic vision applications that identify items. These provide context for studying coordination between physical automation and inventory flows [1]. The project uses only general educational abstractions and has no Amazon integration. YOLOv8 is a family of models documented for object detection and prediction tasks [2]. A* is based on heuristic graph-search theory developed by Hart, Nilsson, and Raphael [3].

## 6. System requirements

The project targets Python 3.10/3.11 on Windows 10/11 with 8 GB RAM and CPU execution. Streamlit serves the local interface; SQLite stores operational state; pandas and Plotly support data presentation; Pillow validates image content; Ultralytics/PyTorch provide optional CPU inference. Internet access is needed only to install packages or obtain model weights.

## 7. System architecture

The Streamlit interface calls isolated backend services. The database layer owns schema and transactions. The AI layer runs inference only when explicitly requested. Robotics modules calculate grid paths and robot state. The fulfilment engine connects order contents, inventory locations, robot availability, routes, stock changes, and metrics. See `reports/architecture.md` for schema and flow details.

## 8. Methodology

### 8.1 Deep learning and object detection

Images are accepted as upload or browser camera capture and validated against allowed formats and a 10 MB size limit. The pretrained YOLOv8n model is loaded lazily and asked to infer on CPU. Results include actual model class, confidence, bounding box, inference time, and rendered annotations. If model loading or inference fails, the app reports failure. It never generates placeholder detections. COCO classes map to broad product categories only when the mapping is reasonably direct; unmatched classes remain unknown. SKU identification requires a separately labelled and trained model.

### 8.2 Inventory management

Products and inventory location/quantity are stored separately with a foreign key. Checks prohibit negative stock, and SKU uniqueness avoids duplicate catalog identifiers. Users can search, filter, add, edit, delete, adjust quantities, and assign coordinates. Starter products are imported once; repeated initialization preserves user data.

### 8.3 Order management

Orders store customer, status, timestamps, and robot metrics. Order items store requested product quantities and a deduction flag. Submission checks product availability but does not reserve/deduct stock. Fulfilment rechecks availability and deducts only during successful transactional completion. Pending orders can be cancelled.

### 8.4 Robot simulation and route optimization

The 20 by 14 grid has storage locations, obstacles, robot starts, and a packing destination. A* expands four-neighbour cells using Manhattan distance, a priority queue, parent tracking, and path reconstruction. No-path results are explicit. The nearest-neighbour heuristic sequences multiple requested locations, then A* joins each leg and the final packing route. Route distance is the number of traversed grid edges.

### 8.5 Picking simulation

The fulfilment workflow maps each requested item to its stored coordinates, schedules one available robot, calculates travel, virtually marks requested units as picked, routes to the packing point, and completes the order. The robot and gripper are simulation concepts only. There is no physical manipulation or sensor feedback.

## 9. Implementation details

The code is divided among `backend/`, `ai/`, `robotics/`, `dashboard/`, and `tests/`. Database initialization is idempotent and does not drop tables. Detection history is saved only for actual predictions. Metrics are based on completed simulated orders. The route comparison uses identical start/stops/finish for the baseline and optimized plan on the Route Optimisation page.

## 10. Experimental results

No benchmark run is embedded as a predetermined result. Running the application creates persistent metrics from the user's actual simulated orders. Route distances are computed on demand from selected locations. Values depend on order composition and warehouse state. Detection precision, recall, F1, and mAP remain unmeasured because no labelled evaluation dataset is included.

## 11. Performance comparison

The application exposes baseline sequential-stop distance and nearest-neighbour distance for the same set of stops. It also records simulated distance, elapsed time, movement count, and completion status. These values are illustrative simulator outputs. No fabricated results or Amazon statistics are included. Baseline versus smart completion rate should be assessed through controlled replays using identical starting conditions; the application does not claim a measured real-world improvement.

## 12. Screenshots

Screenshots can be captured from the running Streamlit UI on the target Windows machine. No screenshots are included in this source archive because the app was not rendered in the user's Windows browser. The warehouse grid and charts are generated dynamically.

## 13. Advantages

The prototype is local-first, modular, interactive, persistent, CPU-oriented, and dependency-transparent. Its inference errors and evaluation gaps are visible. Core warehouse functions remain usable without model weights or internet connectivity after dependencies are installed.

## 14. Limitations

COCO classes do not cover the sample SKU catalog. No custom classifier training GUI or labelled benchmark is included. A* uses a simplified unobstructed unit-cost grid, robots do not avoid one another dynamically, and route sequencing is heuristic. Picking time and throughput are synthetic parameters. This application is not a production warehouse management system and is not connected to AWS or Amazon.

## 15. Future enhancements

Potential work includes collecting a consented and labelled SKU image dataset, training a small custom classifier, implementing IoU-based evaluation and mAP reporting, collision-aware multi-robot planning, persistent pause/resume execution state, discrete-event scheduling, and optional user-configured AWS adapters.

## 16. Conclusion

SmartFulfill AI demonstrates a complete local flow from inventory and order creation to path calculation and simulated order completion. It integrates optional real pretrained detection without misrepresenting its class coverage or accuracy. Results remain limited to the implemented simulator; industrial robotics, warehouse accuracy, and commercial AWS integrations are outside scope.

## References

[1]: https://www.aboutamazon.com/news/operations/amazon-robotics-robots-fulfillment-center "Amazon robotics: Meet the robots inside fulfillment centers"
[2]: https://docs.ultralytics.com/models/yolov8 "Ultralytics YOLOv8 documentation"
[3]: https://doi.org/10.1109/TSSC.1968.300136 "A Formal Basis for the Heuristic Determination of Minimum Cost Paths"
