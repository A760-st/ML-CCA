# Baseline versus route optimization experiment

## Reproducible run

Executed against the existing local product locations and warehouse obstacle map on 2026-12-07. The experiment used seed **42**, **12** sampled scenarios, the same selected product locations and static obstacles across all strategies, and two simulated robots under FIFO assignment. No orders or inventory were changed.

| Strategy | Completed scenarios | Mean distance (cells) | Mean estimated fulfilment time (s) | Estimated robot idle time (s) | Mean turns | Mean obstacle detours |
|---|---:|---:|---:|---:|---:|---:|
| Sequential A* | 12/12 | 39.5 | 41.75 | 59.5 | 6.83 | 1.42 |
| Nearest neighbour + A* | 12/12 | 36.0 | 38.25 | 41.5 | 7.25 | 1.08 |
| Exact A* stop-order search | 12/12 | 35.0 | 37.25 | 29.5 | 7.00 | 1.00 |

Compared with the sequential order, the tested nearest-neighbour strategy reduced mean route distance by **8.86%**. Exact stop-order search reduced it by **11.39%**. The exact search enumerates stop permutations only when there are at most six locations; for larger orders the application uses a heuristic and does not claim global optimality.

## Meaning and limits

Estimated time is route cells at one cell per simulated second plus 0.75 seconds per pick location. Idle time is produced by the simple deterministic two-robot FIFO workload model. “Obstacle detours” counts static obstacles in a deterministic direct x-then-y corridor, not physical collision incidents. This is a small deterministic prototype experiment on the project map; it is not a measurement of a real warehouse, Amazon facility, or AWS system. Repeat it from Performance Analytics using seed 42 and 12 scenarios to reproduce the run.
