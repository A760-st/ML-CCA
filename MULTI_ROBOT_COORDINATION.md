# Coordinated multi-robot route planning

The feature is available from the existing **Route Optimisation** page by switching **Route planning mode** to **Coordinated multi-robot**. The original single-robot route calculation and its sequential, nearest-neighbour, and exact small-tour comparisons remain available.

## Existing architecture reused

- `robotics.astar.astar` computes each grid leg against warehouse boundaries and blocked cells.
- `robotics.route_optimizer.optimise_stops` orders each robot's assigned picking stops using the existing nearest-neighbour heuristic.
- `robotics.simulation_service.robot_snapshots` supplies actual robot positions and status; `list_dynamic_obstacles` supplies current obstacles.
- The existing digital twin still owns live order assignment, persisted positions, movement, and transactional collision checks in its simulation tick. Route planning produces a read-only preview and never starts jobs or changes SQLite records.

## Allocation and reservations

The planner uses a deterministic greedy heuristic. It assigns the next distinct product location to the feasible robot with the fewest assigned locations, then the shortest A* leg (with priority, battery and IDs as stable tie-breakers). Each robot's tour order is proposed using the existing nearest-neighbour optimizer. This balances initial work across idle robots but does not guarantee a globally minimal fleet makespan or total distance.

The preview uses bounded cooperative A* over `(cell, timestep)`. It stores each cell and directed edge reservation, forbids same-cell occupancy and reverse-edge swaps, and supports a one-tick wait action. Routes are planned in priority order. A bounded set of alternate stop orders is tried; if no safe timed route is found, the robot is shown BLOCKED with a deadlock/replan-exhausted reason and kept at its current safe cell. Wait steps and replan attempts are exposed separately from travel distance. This is deterministic cooperative scheduling, not a globally optimal multi-agent solver.

At calculation time, dynamic obstacles and positions of robots not participating in the preview are treated as blocked cells. Active/busy robots are excluded from selection. The planner estimates movement energy, one picking cost per unique stop and a return-to-charger reserve; robots without enough battery are not assigned a destination. Recalculate the preview after changing obstacles or robot availability to use current state. The live digital twin continues to check current occupied cells, movement targets, and dynamic obstacles during every movement update.

## Limitations

This is a route-planning preview for selected product locations, not an order assignment or a replacement for the persisted digital twin. It does not reserve cells persistently or alter live jobs. Route alternatives are bounded by a configurable attempt count; remaining conflicts or deadlocks are explicitly reported. Routes use the existing four-neighbour A* grid and do not model physical robot dimensions, turning radius, aisle capacity, or continuous-time motion. The current database's original robot records are preserved; the UI lists all existing idle available robots rather than fabricating a third robot.
