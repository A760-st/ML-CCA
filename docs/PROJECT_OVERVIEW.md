# SmartFulfill AI — Project overview

SmartFulfill AI is a local academic warehouse automation prototype. It combines a Streamlit interface, Python service modules, SQLite persistence, CPU-based YOLO object detection, and a grid-based mobile-robot simulation. It is an independent project and is not an Amazon system or a controller for physical robots.

## Problem and scope

Warehouse workflows require inventory records, order state, detection inputs, and robot movement to agree. This application demonstrates those relationships locally: products have stock and grid locations, orders reserve units, fulfilment routes to pick locations, and a digital twin records simulated activity. The prototype is not a production warehouse management system.

## Existing application screens

1. Warehouse Overview
2. AI Product Detection
3. Inventory Management
4. Customer Orders
5. Robot Simulation
6. Route Optimisation
7. Performance Analytics
8. About the Project

Navigation is an in-app Streamlit sidebar radio; these screens do not expose independent routes.

## Technology

- Python 3.10/3.11 documented; this verification used Python 3.11.9.
- Streamlit UI; Pandas and Plotly for data tables and charts.
- SQLite via Python's `sqlite3`; schema initialization is additive.
- Ultralytics YOLOv8n, PyTorch and OpenCV headless for optional CPU vision.
- A* grid pathfinding, nearest-neighbour multi-stop ordering, and a separate cooperative space-time multi-robot route preview.
- pytest regression suite; 75 passed in the verification performed for this package.

## Data and boundaries

The application database and SKU-110K sample are local under `data/`. Model weights are local under `models/`. They are not committed in this documentation package. SKU-110K has academic/non-commercial restrictions; follow its attribution and licensing terms. The separately deployed 3D frontend is a visual experiment with hard-coded illustrative data and is not connected to this Streamlit app or its database.

## Getting started

Follow the root README's Windows setup using Python 3.10/3.11 and `scripts/install_requirements.py`, initialize if needed, and launch `streamlit run app.py`. See [architecture](ARCHITECTURE.md), [AI/ML](AI_ML_IMPLEMENTATION.md), [engineering decisions](ENGINEERING_DECISIONS.md), [verification](TESTING_AND_VERIFICATION.md), and [the existing README](../README.md).
