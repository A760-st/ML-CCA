"""Deterministic, side-effect-free allocation for digital-twin order tasks.

The live simulator currently permits one active order per robot. Allocation
therefore selects at most one task for each available robot in a tick. The
capacity value is a documented simulated product-unit limit, not a physical
robot specification.
"""
from __future__ import annotations

PRIORITY_RANK = {"URGENT": 0, "HIGH": 1, "NORMAL": 2, "LOW": 3}
DEFAULT_CAPACITY_UNITS = 20


def allocate_tasks(robots, tasks, candidates, *, capacity_units=DEFAULT_CAPACITY_UNITS):
    """Allocate feasible tasks using priority, load, travel, utilization, battery.

    ``candidates`` maps ``(robot_id, task_id)`` to a route dictionary containing
    ``distance``, ``required_battery`` and optional route fields. Workload is an
    observed busy-tick ratio supplied by the simulator, used as a balancing
    tie-breaker. Each robot and task can appear at most once in the result.
    """
    eligible = {}
    excluded = []
    for source in robots:
        robot = dict(source)
        rid = str(robot["robot_id"])
        available = robot.get("available", robot.get("status", "AVAILABLE") == "AVAILABLE")
        idle = robot.get("state", "IDLE") == "IDLE" and robot.get("current_job_id") is None
        if not available or not idle:
            excluded.append({"robot_id": rid, "reason": "Robot is unavailable or already assigned."})
            continue
        robot["robot_id"] = rid
        robot["capacity_units"] = float(robot.get("capacity_units", capacity_units))
        robot["battery_pct"] = float(robot.get("battery_pct", 100))
        robot["workload"] = max(0.0, float(robot.get("workload", 0)))
        eligible[rid] = robot

    ordered_tasks = [dict(task) for task in tasks]
    task_by_id = {task["task_id"]: task for task in ordered_tasks}
    duplicate_ids = {task["task_id"] for task in ordered_tasks
                     if sum(other["task_id"] == task["task_id"] for other in ordered_tasks) > 1}
    pending_ids = {task_id for task_id in task_by_id if task_id not in duplicate_ids}
    assignments = []
    unassigned = [{"task_id": task_id, "reason": "Duplicate task identifier."}
                  for task_id in sorted(duplicate_ids, key=str)]

    # Each idle robot takes its highest-priority feasible task. Within that
    # priority, route distance selects the closer pickup. Robots themselves are
    # visited by observed utilization first, then stable ID, preserving fair,
    # deterministic dispatch while spreading this tick's jobs.
    for rid, robot in sorted(eligible.items(), key=lambda item: (item[1]["workload"], item[0])):
        options = []
        rejection_reasons = {}
        for task_id in pending_ids:
            task = task_by_id[task_id]
            load = max(0.0, float(task.get("load_units", 0)))
            if load > robot["capacity_units"]:
                rejection_reasons.setdefault(task_id, set()).add("Task exceeds the robot carrying capacity.")
                continue
            candidate = candidates.get((rid, task_id))
            if not candidate:
                rejection_reasons.setdefault(task_id, set()).add("No collision-free route is available.")
                continue
            if float(candidate.get("required_battery", 0)) > robot["battery_pct"]:
                rejection_reasons.setdefault(task_id, set()).add("Insufficient battery reserve for the route.")
                continue
            options.append((
                PRIORITY_RANK.get(str(task.get("priority", "NORMAL")).upper(), 2),
                float(candidate["distance"]), str(task_id), task_id, candidate, load,
            ))
        if not options:
            continue
        _priority, _distance, _stable_id, task_id, candidate, load = min(options)
        task = task_by_id[task_id]
        assignments.append({
            "robot_id": rid, "task_id": task_id, "priority": task.get("priority", "NORMAL"),
            "load_units": load, "capacity_units": robot["capacity_units"],
            "workload_before": robot["workload"], **candidate,
        })
        pending_ids.remove(task_id)

    for task_id in sorted(pending_ids, key=str):
        task=task_by_id[task_id]
        load=max(0.0,float(task.get("load_units",0)))
        reasons=set()
        feasible_robot=False
        for rid,robot in eligible.items():
            if load>robot["capacity_units"]:
                reasons.add("Task exceeds the robot carrying capacity.")
                continue
            candidate=candidates.get((rid,task_id))
            if not candidate:
                reasons.add("No collision-free route is available.")
                continue
            feasible_robot=True
            if float(candidate.get("required_battery",0))>robot["battery_pct"]:
                reasons.add("Insufficient battery reserve for the route.")
        if not feasible_robot and not reasons:
            reasons.add("No eligible robot is available.")
        unassigned.append({"task_id":task_id,"reason":"; ".join(sorted(reasons)) or "No eligible robot is available."})

    return {"assignments": assignments, "unassigned": unassigned, "excluded_robots": excluded}
