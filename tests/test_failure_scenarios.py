import json

import pytest

import backend.database as database
from backend.inventory_service import add_product
from backend.order_service import create_order
from backend.warehouse_service import ensure_robots
from robotics.simulation_service import (
    add_robot,
    robot_snapshots,
    set_robot_availability,
    set_robot_battery,
    simulate_product_unavailable,
    start_simulation,
    tick_simulation,
)


@pytest.fixture
def scenario_product(tmp_path, monkeypatch):
    monkeypatch.setattr(database, 'DB_PATH', tmp_path / 'failure.db')
    database.init_db()
    ensure_robots()
    return add_product('Failure test carton', 'Packaging', 'FAIL-BOX', 20, 'F-1', 3, 3)


def test_idle_robot_can_be_taken_offline_and_restored(scenario_product):
    assert set_robot_availability('R-01', False) == 'OFFLINE'
    assert next(r for r in robot_snapshots() if r['robot_id'] == 'R-01')['state'] == 'OFFLINE'
    assert set_robot_availability('R-01', True) == 'AVAILABLE'


def test_low_battery_idle_robot_routes_to_charge_before_new_work(scenario_product):
    set_robot_battery('R-01', 5)
    order_id = create_order('Battery scenario', {scenario_product: 1})
    start_simulation()
    tick_simulation()
    with database.connect() as conn:
        state = conn.execute("SELECT state FROM robot_runtime WHERE robot_id='R-01'").fetchone()['state']
        order = conn.execute('SELECT status,robot_id FROM orders WHERE id=?', (order_id,)).fetchone()
        status = order['status']
        event = conn.execute("SELECT COUNT(*) FROM activity_log WHERE event_type='robot_battery_low'").fetchone()[0]
    assert state in ('RETURNING', 'CHARGING')
    assert status == 'PROCESSING' and order['robot_id'] == 'R-02'
    assert event >= 1


def test_product_unavailable_failure_preserves_unpicked_stock(scenario_product):
    order_id = create_order('Unavailable product scenario', {scenario_product: 2})
    start_simulation()
    tick_simulation()
    result = simulate_product_unavailable(order_id)
    assert result == {'order_id': order_id, 'robot_id': 'R-01', 'status': 'FAILED', 'stock_deducted': False}
    with database.connect() as conn:
        assert conn.execute('SELECT status FROM orders WHERE id=?', (order_id,)).fetchone()['status'] == 'FAILED'
        assert conn.execute('SELECT quantity FROM inventory WHERE product_id=?', (scenario_product,)).fetchone()['quantity'] == 20
        assert conn.execute('SELECT deducted FROM order_items WHERE order_id=?', (order_id,)).fetchone()['deducted'] == 0
        assert conn.execute('SELECT status FROM picking_tasks WHERE order_id=?', (order_id,)).fetchone()['status'] == 'FAILED'


def test_product_unavailable_fault_is_only_allowed_before_first_pick(scenario_product):
    order_id = create_order('Failure guard scenario', {scenario_product: 1})
    start_simulation()
    tick_simulation()
    simulate_product_unavailable(order_id)
    with pytest.raises(ValueError, match='active order'):
        simulate_product_unavailable(order_id)


def test_priority_queue_assigns_distinct_orders_across_three_robots(scenario_product):
    add_robot()
    urgent = create_order('Urgent', {scenario_product: 1}, priority='URGENT')
    high = create_order('High', {scenario_product: 1}, priority='HIGH')
    normal = create_order('Normal', {scenario_product: 1}, priority='NORMAL')
    start_simulation()
    tick_simulation()
    with database.connect() as conn:
        assignments = {row['order_id']: row['robot_id'] for row in conn.execute("""
            SELECT j.order_id,j.robot_id FROM simulation_jobs j
            JOIN order_runtime rt ON rt.order_id=j.order_id
        """)}
        decisions = [json.loads(row['details_json']) for row in conn.execute(
            "SELECT details_json FROM activity_log WHERE event_type='robot_assigned'")]
    assert assignments == {urgent:'R-01',high:'R-02',normal:'R-03'}
    assert {d['priority'] for d in decisions} >= {'URGENT','HIGH','NORMAL'}
    assert all('route_distance' in d and 'battery_pct' in d and 'decision' in d for d in decisions)
