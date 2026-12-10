# Advanced feature changelog

## 2026-12-08

- Replaced static route conflict avoidance with bounded cooperative space-time A* using cell and edge reservations and safe waiting.
- Added priority-ordered route planning, battery reserve checks, wait-step reporting, reroute attempts, and deadlock status.
- Added single-capacity charger selection and a retrying wait state in the existing digital twin; included configurable picking energy.
- Added a read-only order batch preview using pending order data and current idle robot positions.
- Added chronological demand forecast evaluation from completed stock-deducted order history.
- Added congestion feature/readiness reporting from real simulation state and events; no predictor is claimed without labels.
- Added coordinated route metrics to the reproducible digital-twin experiment without an incomparable improvement percentage.
- No new database tables, runtime dependencies, navigation pages, or remote Git operations.
