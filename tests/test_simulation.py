import pytest
import backend.database as database
from backend.inventory_service import add_product
from backend.order_service import create_order
from backend.warehouse_service import ensure_robots
from robotics.simulation_service import (simulation_state,start_simulation,pause_simulation,resume_simulation,reset_simulation,set_simulation_speed,tick_simulation,robot_snapshots,add_obstacle,list_dynamic_obstacles)
import json

@pytest.fixture
def twin_db(tmp_path,monkeypatch):
    monkeypatch.setattr(database,'DB_PATH',tmp_path/'twin.db')
    database.init_db();ensure_robots()
    pid=add_product('Test carton','Packaging','TEST-BOX',20,'A-1',3,3)
    return pid

def test_simulation_opt_in_pause_resume_and_order_fulfilment(twin_db):
    oid=create_order('Test customer',{twin_db:2})
    before=tick_simulation()
    assert before['status']=='STOPPED'
    assert simulation_state()['tick']==0
    set_simulation_speed(4);start_simulation();tick_simulation()
    assert simulation_state()['tick']==1
    pause_simulation();paused=simulation_state()['tick'];tick_simulation()
    assert simulation_state()['tick']==paused
    resume_simulation()
    for _ in range(400):
        tick_simulation()
        with database.connect() as c:
            if c.execute("SELECT status FROM orders WHERE id=?",(oid,)).fetchone()[0]=='COMPLETED':break
    with database.connect() as c:
        assert c.execute("SELECT status FROM orders WHERE id=?",(oid,)).fetchone()[0]=='COMPLETED'
        assert c.execute('SELECT quantity FROM inventory WHERE product_id=?',(twin_db,)).fetchone()[0]==18
        assert c.execute('SELECT deducted FROM order_items WHERE order_id=?',(oid,)).fetchone()[0]==1
        assert c.execute('SELECT COUNT(*) FROM fulfilment_metrics WHERE order_id=?',(oid,)).fetchone()[0]==1
    reset_simulation()
    assert simulation_state()['status']=='PAUSED'

def test_dynamic_obstacle_and_collision_free_grid(twin_db):
    oid=create_order('Obstacle customer',{twin_db:1});set_simulation_speed(4);start_simulation();tick_simulation()
    with database.connect() as c:
        job=c.execute('SELECT route_json,route_index FROM simulation_jobs WHERE order_id=?',(oid,)).fetchone()
        route=json.loads(job['route_json']);obstacle=tuple(route[job['route_index']+1])
    add_obstacle(*obstacle)
    assert obstacle in list_dynamic_obstacles()
    for _ in range(8):tick_simulation()
    snapshots=robot_snapshots()
    positions=[(r['x'],r['y']) for r in snapshots]
    assert len(positions)==len(set(positions))
    with database.connect() as c:
        assert c.execute('SELECT COUNT(*) FROM simulation_jobs WHERE order_id=?',(oid,)).fetchone()[0]==1
        assert c.execute("SELECT COUNT(*) FROM activity_log WHERE event_type='route_recalculated'").fetchone()[0]>=1
        assert c.execute('SELECT status FROM orders WHERE id=?',(oid,)).fetchone()[0] in ('PROCESSING','PENDING')

