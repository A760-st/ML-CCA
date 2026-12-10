# Battery-aware scheduling

The existing digital twin already tracks robot battery and routes low-battery robots toward charging stations. This increment adds charger exclusivity and applies a simple estimated energy budget to coordinated route previews.

## Configurable assumptions

Current simulation assumptions are constants in `robotics/simulation_service.py`: movement costs 0.7 battery percentage points per grid cell under the current tick model, a completed unique picking stop costs 0.3 points, a task must retain a 10 point safety reserve, and charging increases battery by 6 points per simulation tick up to the 85 point target. These values are prototype parameters, not physical battery specifications.

Before autonomous assignment, the twin estimates travel through the order's stops, onward travel to packing, a charger return leg, per-stop picking cost, and reserve. The route preview uses the same documented estimate pattern and excludes low-charge robots from destinations they cannot safely cover. Actual consumption is applied in the simulator.

Charging stations are treated as single-capacity cells. Their current occupants and robots already routed to them are considered reserved; a robot waits and retries when no charger is available. Once charging completes, it returns to the idle pool and can receive queued work on a later tick.

The model does not include product mass or physical battery telemetry because the simulation has no calibrated relationship between unit weight and energy. The existing movement and task model remains authoritative.
