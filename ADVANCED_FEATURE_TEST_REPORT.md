# Advanced feature test report

## Baseline and final suite

The pre-increment coordinated-route baseline was **38 passed**. After this increment, the full suite reports **49 passed**.

## New focused coverage

- Space-time safe waiting and reverse-edge reservation checks.
- Battery-ineligible preview assignments.
- Distinct coordinated route allocation, route correctness, cell conflicts, swaps, obstacles, unreachable locations, and legacy single-robot route compatibility.
- Read-only batch grouping by urgency with unchanged stock, task count, and order statuses.
- Chronological forecast holdout, zero-demand MAPE handling, and insufficient history.
- Charger exclusivity when all charging stations are reserved.
- Congestion features report zero labelled outcomes and no trained model.
- Bounded reservation deadlock handling, destination occupancy reservations, and reproducible coordinated-route experiment metrics.

## Additional verification

Compilation completed for `app.py`, `ai`, `backend`, `robotics`, `tests`, and `scripts`. SQLite integrity and foreign-key checks are recorded after the final run. Streamlit AppTest checks existing navigation and the new preview controls. No database migration is part of this increment.
