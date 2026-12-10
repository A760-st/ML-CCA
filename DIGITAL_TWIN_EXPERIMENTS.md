# Digital-twin experiment comparison

The existing Performance Analytics experiment samples identical product locations from the same warehouse map and obstacles with a reproducible random seed. Existing strategies remain Sequential A*, nearest-neighbour A*, and exact stop-order enumeration for small tours. The increment adds a coordinated multi-robot route preview for each same sampled destination set.

The coordinated summary reports requested and feasible destinations, robot count used, total grid distance, a simple simulated makespan estimate, safe wait steps, reroute attempts, detected conflicts, and unreachable destinations. This is computed from the route planner and is not a replay of persisted order execution. The result intentionally does not calculate a multi-robot percentage improvement against the single-robot route distance because those totals represent different workloads and scheduling assumptions.

The experiment is deterministic and does not change orders or inventory. Existing persistence through the experiment history remains explicit and user-triggered.
