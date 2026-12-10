# 8. Cooperative multi-robot movement conflict checks

**Source:** [`robotics/coordinated_routes.py`](../../robotics/coordinated_routes.py), functions `_movement_conflicts` and `detect_route_conflicts` (lines 24–47).

```python
def _movement_conflicts(path_a, path_b):
    """Return timestep conflicts for two paths, extending arrival by waiting."""
    conflicts=[]
    horizon=max(len(path_a),len(path_b))
    for tick in range(1,horizon):
        prev_a=path_a[min(tick-1,len(path_a)-1)];next_a=path_a[min(tick,len(path_a)-1)]
        prev_b=path_b[min(tick-1,len(path_b)-1)];next_b=path_b[min(tick,len(path_b)-1)]
        if next_a==next_b:
            conflicts.append({'type':'shared_cell_reservation','tick':tick,'cell':next_a})
        if prev_a==next_b and prev_b==next_a and prev_a!=prev_b:
            conflicts.append({'type':'head_on_swap','tick':tick,'cells':[prev_a,prev_b]})
    return conflicts


def detect_route_conflicts(routes):
    """Compare all route pairs for timestep cell conflicts and head-on swaps."""
    conflicts=[]
    for index,left in enumerate(routes):
        if not left.get('path'):continue
        for right in routes[index+1:]:
            if not right.get('path'):continue
            conflicts.extend({**c,'robot_ids':[left['robot_id'],right['robot_id']]}
                             for c in _movement_conflicts(left['path'],right['path']))
    return conflicts
```

**Role:** Compare predicted paths timestep by timestep, treating robots as waiting on their destination after arrival. It reports same-cell reservations and head-on edge swaps. The UI's planner is a non-mutating route preview; live simulation movement has separate persisted occupancy and collision checks.
