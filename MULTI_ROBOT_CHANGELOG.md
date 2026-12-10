# Multi-robot coordination changelog

## 2026-12-08

- Added a read-only coordinated route preview in the existing Route Optimisation page.
- Added deterministic workload-balanced, shortest-feasible-leg assignment across selected idle robots.
- Added per-robot destination, route, route distance, and status, plus a colour-coded combined route map.
- Added timestep reservation checks for same-cell conflicts and head-on swaps, with one route replan around earlier route reservations.
- Included current dynamic obstacles and non-participating robot positions in route planning.
- Preserved the single-robot workflow and all existing route strategy comparisons.
- Added isolated tests for allocation, route correctness, reservation conflict reporting, head-on swaps, dynamic obstacles, unreachable goals, and the legacy route API.
- No schema, dependency, or business-data changes.
