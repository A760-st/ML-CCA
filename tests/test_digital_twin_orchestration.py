import json

import pytest

import backend.database as database
from backend.analytics_service import digital_twin_metrics
from backend.inventory_service import add_product
from backend.order_service import create_order
from backend.warehouse_service import ensure_robots
from robotics.congestion_routing import compare_congestion_routes, congestion_aware_path
from robotics.simulation_service import (
    reassign_unstarted_job, robot_snapshots, set_simulation_speed,
    start_simulation, tick_simulation,
)
from robotics.task_allocator import allocate_tasks


@pytest.fixture
def twin_db(tmp_path, monkeypatch):
    monkeypatch.setattr(database, 'DB_PATH', tmp_path / 'orchestration.db')
    database.init_db()
    ensure_robots()
    return add_product('Orchestration carton', 'Packaging', 'ORCH-1', 20, 'A-1', 3, 3)


def test_allocator_balances_workload_respects_priority_and_prevents_double_assignment():
    robots = [
        {'robot_id': 'R-01', 'status': 'AVAILABLE', 'state': 'IDLE', 'position': (1, 1),
         'battery_pct': 90, 'workload': 0.8},
        {'robot_id': 'R-02', 'status': 'AVAILABLE', 'state': 'IDLE', 'position': (1, 12),
         'battery_pct': 90, 'workload': 0.1},
    ]
    tasks = [
        {'task_id': 'normal', 'priority': 'NORMAL', 'load_units': 2},
        {'task_id': 'urgent', 'priority': 'URGENT', 'load_units': 2},
    ]
    candidates = {
        ('R-01', 'normal'): {'distance': 2, 'required_battery': 30, 'route': 'r1n'},
        ('R-02', 'normal'): {'distance': 9, 'required_battery': 30, 'route': 'r2n'},
        ('R-01', 'urgent'): {'distance': 4, 'required_battery': 30, 'route': 'r1u'},
        ('R-02', 'urgent'): {'distance': 8, 'required_battery': 30, 'route': 'r2u'},
    }
    result = allocate_tasks(robots, tasks, candidates)
    assigned = {item['task_id']: item['robot_id'] for item in result['assignments']}
    assert assigned['urgent'] == 'R-02'  # Less-loaded eligible robot takes highest priority.
    assert len(set(assigned.values())) == len(assigned)
    assert len(assigned) == 2


def test_allocator_rejects_unavailable_low_battery_and_over_capacity_tasks():
    robots = [
        {'robot_id': 'R-offline', 'status': 'OFFLINE', 'position': (1, 1), 'battery_pct': 100},
        {'robot_id': 'R-low', 'status': 'AVAILABLE', 'state': 'IDLE', 'position': (1, 1), 'battery_pct': 12},
        {'robot_id': 'R-ok', 'status': 'AVAILABLE', 'state': 'IDLE', 'position': (2, 1), 'battery_pct': 80},
    ]
    tasks = [{'task_id': 'heavy', 'load_units': 21}, {'task_id': 'far', 'load_units': 2}]
    candidates = {
        ('R-low', 'heavy'): {'distance': 1, 'required_battery': 5},
        ('R-ok', 'heavy'): {'distance': 1, 'required_battery': 5},
        ('R-low', 'far'): {'distance': 1, 'required_battery': 25},
        ('R-ok', 'far'): {'distance': 1, 'required_battery': 90},
    }
    result = allocate_tasks(robots, tasks, candidates, capacity_units=20)
    assert result['assignments'] == []
    reasons = {item['task_id']: item['reason'] for item in result['unassigned']}
    assert 'carrying capacity' in reasons['heavy']
    assert 'battery' in reasons['far']
    assert result['excluded_robots'][0]['robot_id'] == 'R-offline'


def test_congestion_router_avoids_observed_hotspot_and_reports_same_route_comparison():
    congestion = {(2, 1): 5}
    route = congestion_aware_path((1, 1), (3, 1), congestion=congestion, event_penalty=2)
    assert route['path'][0] == (1, 1) and route['path'][-1] == (3, 1)
    assert (2, 1) not in route['path']
    comparison = compare_congestion_routes((1, 1), [], (3, 1), congestion=congestion)
    assert comparison['Shortest path']['distance'] == 2
    assert comparison['Observed-congestion-aware']['distance'] > 2
    assert comparison['Observed-congestion-aware']['observed_penalty'] == 0


def test_reassignment_moves_pre_pick_job_once_and_fulfilment_still_completes(twin_db):
    order_id = create_order('Reassignment customer', {twin_db: 2}, priority='HIGH')
    set_simulation_speed(4)
    start_simulation()
    tick_simulation()
    before = robot_snapshots()
    old_robot = next(robot for robot in before if robot['current_job_id'] is not None)
    result = reassign_unstarted_job(old_robot['robot_id'])
    assert result['order_id'] == order_id
    assert result['previous_robot_id'] == old_robot['robot_id']
    assert result['robot_id'] != old_robot['robot_id']
    with database.connect() as connection:
        assert connection.execute('SELECT robot_id FROM orders WHERE id=?', (order_id,)).fetchone()[0] == result['robot_id']
        assert connection.execute('SELECT COUNT(*) FROM picking_tasks WHERE order_id=?', (order_id,)).fetchone()[0] == 1
        assert connection.execute('SELECT quantity FROM inventory WHERE product_id=?', (twin_db,)).fetchone()[0] == 20
        assert connection.execute("SELECT status FROM robots WHERE robot_id=?", (old_robot['robot_id'],)).fetchone()[0] == 'OFFLINE'
    for _ in range(260):
        tick_simulation()
        with database.connect() as connection:
            state = connection.execute('SELECT status FROM orders WHERE id=?', (order_id,)).fetchone()[0]
        if state == 'COMPLETED':
            break
    assert state == 'COMPLETED'
    with database.connect() as connection:
        assert connection.execute('SELECT quantity FROM inventory WHERE product_id=?', (twin_db,)).fetchone()[0] == 18
        assert connection.execute('SELECT COUNT(*) FROM activity_log WHERE event_type=?', ('robot_task_reassigned',)).fetchone()[0] == 1
    assert digital_twin_metrics()['task_reassignments'] == 1


def test_reassignment_without_safe_replacement_has_no_partial_state_change(twin_db):
    order_id = create_order('No replacement customer', {twin_db: 1})
    start_simulation()
    tick_simulation()
    robot = next(item for item in robot_snapshots() if item['current_job_id'] is not None)
    # Explicitly take every possible replacement offline.
    with database.transaction() as connection:
        connection.execute("UPDATE robots SET status='OFFLINE' WHERE robot_id<>?", (robot['robot_id'],))
        connection.execute("UPDATE robot_runtime SET state='OFFLINE' WHERE robot_id<>?", (robot['robot_id'],))
    with pytest.raises(ValueError, match='No idle robot'):
        reassign_unstarted_job(robot['robot_id'])
    with database.connect() as connection:
        assert connection.execute('SELECT status FROM orders WHERE id=?', (order_id,)).fetchone()[0] == 'PROCESSING'
        assert connection.execute('SELECT robot_id FROM orders WHERE id=?', (order_id,)).fetchone()[0] == robot['robot_id']
        assert connection.execute("SELECT status FROM robots WHERE robot_id=?", (robot['robot_id'],)).fetchone()[0] == 'BUSY'


def test_reassignment_is_rejected_after_pick_operation_starts(twin_db):
    order_id = create_order('Pick guard customer', {twin_db: 1})
    start_simulation()
    tick_simulation()
    robot = next(item for item in robot_snapshots() if item['current_job_id'] is not None)
    with database.transaction() as connection:
        connection.execute('UPDATE simulation_jobs SET pick_wait_ticks=1 WHERE order_id=?', (order_id,))
    with pytest.raises(ValueError, match='pick operation has started'):
        reassign_unstarted_job(robot['robot_id'])
    with database.connect() as connection:
        assert connection.execute('SELECT robot_id FROM orders WHERE id=?', (order_id,)).fetchone()[0] == robot['robot_id']
        assert connection.execute('SELECT COUNT(*) FROM activity_log WHERE event_type=?', ('robot_task_reassigned',)).fetchone()[0] == 0


def test_analytics_use_real_persisted_twin_event_counts(twin_db):
    with database.transaction() as connection:
        connection.execute("INSERT INTO activity_log(event_type,message,details_json) VALUES('robot_waiting','test wait','{}')")
        connection.execute("INSERT INTO activity_log(event_type,message,details_json) VALUES('robot_task_reassigned','test move','{}')")
    metrics = digital_twin_metrics()
    assert metrics['active_robots'] == 2
    assert metrics['blocked_route_events'] == 1
    assert metrics['task_reassignments'] == 1
    assert metrics['completed_orders'] == 0
    assert metrics['pending_orders'] == 0


def test_runtime_routes_remain_serializable_in_robot_snapshots(twin_db):
    snapshots = robot_snapshots()
    assert snapshots and all(isinstance(robot['planned_path'], list) for robot in snapshots)
    json.dumps(snapshots)


def test_restart_recovery_pauses_twin_without_losing_assigned_route(twin_db, monkeypatch):
    order_id = create_order('Restart recovery customer', {twin_db: 1})
    start_simulation()
    tick_simulation()
    with database.connect() as connection:
        before = dict(connection.execute('SELECT id,route_json,route_index FROM simulation_jobs WHERE order_id=?', (order_id,)).fetchone())
    assert before['route_json']
    monkeypatch.setattr(database, '_startup_recovered', False)
    database.recover_simulation_after_restart()
    with database.connect() as connection:
        state = connection.execute('SELECT status FROM simulation_state WHERE id=1').fetchone()[0]
        after = dict(connection.execute('SELECT id,route_json,route_index FROM simulation_jobs WHERE order_id=?', (order_id,)).fetchone())
    assert state == 'PAUSED'
    assert after == before
