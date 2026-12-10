"""Explainable congestion-aware grid routing based on recorded twin events.

Observed waiting/reroute cells add a soft cost to otherwise traversable cells.
This is a deterministic routing heuristic, not a learned congestion model.
"""
from __future__ import annotations

import heapq
import json
from itertools import count

from backend.database import connect
from robotics.astar import astar, path_length
from robotics.warehouse_map import COLS, ROWS


def observed_cell_congestion(window_hours=24):
    """Count actual waiting and reroute observations per grid cell."""
    with connect() as connection:
        rows = connection.execute(
            """SELECT event_type,details_json FROM activity_log
               WHERE event_type IN ('robot_waiting','route_recalculated')
                 AND created_at >= datetime('now', ?) ORDER BY id""",
            (f"-{max(1, int(window_hours))} hours",),
        ).fetchall()
    counts = {}
    for row in rows:
        try:
            details = json.loads(row["details_json"] or "{}")
        except (TypeError, json.JSONDecodeError):
            continue
        cells = []
        if row["event_type"] == "robot_waiting":
            cell = details.get("cell")
            if cell is not None:
                cells.append(cell)
        else:
            cells.extend((details.get("from"), details.get("to")))
        for cell in cells:
            if not isinstance(cell, (list, tuple)) or len(cell) != 2:
                continue
            try:
                point = (int(cell[0]), int(cell[1]))
            except (TypeError, ValueError):
                continue
            if 0 <= point[0] < COLS and 0 <= point[1] < ROWS:
                counts[point] = counts.get(point, 0) + 1
    return counts


def congestion_aware_path(start, goal, blocked=None, congestion=None, *, event_penalty=2.0):
    """Find a minimum event-weighted route, returning path and cost details.

    Each move costs one cell plus ``event_penalty * event_count`` for entering
    an observed congestion cell. Blocked cells remain impassable. Ties resolve
    deterministically by the queue insertion order.
    """
    start, goal = tuple(start), tuple(goal)
    blocked = set(blocked or ())
    congestion = {tuple(cell): max(0, int(value)) for cell, value in (congestion or {}).items()}
    if start in blocked or goal in blocked:
        return None
    if start == goal:
        return {"path": [start], "distance": 0, "route_cost": 0.0, "observed_penalty": 0.0}

    serial = count()
    queue = [(0.0, 0.0, next(serial), start)]
    cost = {start: 0.0}
    parent = {}
    while queue:
        _estimated_cost, current_cost, _order, cell = heapq.heappop(queue)
        if current_cost != cost.get(cell):
            continue
        if cell == goal:
            break
        for nxt in ((cell[0] + 1, cell[1]), (cell[0] - 1, cell[1]),
                    (cell[0], cell[1] + 1), (cell[0], cell[1] - 1)):
            if not (0 <= nxt[0] < COLS and 0 <= nxt[1] < ROWS) or nxt in blocked:
                continue
            candidate = current_cost + 1.0 + float(event_penalty) * congestion.get(nxt, 0)
            if candidate < cost.get(nxt, float("inf")):
                cost[nxt] = candidate
                parent[nxt] = cell
                heuristic = abs(nxt[0] - goal[0]) + abs(nxt[1] - goal[1])
                heapq.heappush(queue, (candidate + heuristic, candidate, next(serial), nxt))
    if goal not in cost:
        return None
    path = [goal]
    while path[-1] != start:
        path.append(parent[path[-1]])
    path.reverse()
    distance = path_length(path)
    penalty = sum(float(event_penalty) * congestion.get(cell, 0) for cell in path[1:])
    return {"path": path, "distance": distance, "route_cost": cost[goal], "observed_penalty": penalty}


def compare_congestion_routes(start, stop_order, finish, blocked=None, congestion=None,
                              *, cells_per_second=1.0, event_penalty=2.0):
    """Compare shortest and event-weighted paths over identical ordered stops."""
    start, finish = tuple(start), tuple(finish)
    stop_order = [tuple(point) for point in stop_order]
    blocked = set(blocked or ())
    congestion = congestion or {}
    results = {}
    for name in ("Shortest path", "Observed-congestion-aware"):
        current = start
        full_path = [start]
        total_cost = 0.0
        total_penalty = 0.0
        reachable = True
        for goal in [*stop_order, finish]:
            if name == "Shortest path":
                leg = astar(current, goal, blocked)
                leg_result = None if leg is None else {
                    "path": leg, "distance": path_length(leg),
                    "route_cost": float(path_length(leg)), "observed_penalty": 0.0,
                }
            else:
                leg_result = congestion_aware_path(
                    current, goal, blocked, congestion, event_penalty=event_penalty,
                )
            if not leg_result:
                reachable = False
                break
            full_path.extend(leg_result["path"][1:])
            total_cost += leg_result["route_cost"]
            total_penalty += leg_result["observed_penalty"]
            current = goal
        results[name] = {
            "path": full_path if reachable else None,
            "distance": path_length(full_path) if reachable else None,
            "estimated_seconds": path_length(full_path) / max(float(cells_per_second), 0.01) if reachable else None,
            "route_cost": total_cost if reachable else None,
            "observed_penalty": total_penalty if reachable else None,
        }
    return results
