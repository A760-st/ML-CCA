from backend.database import connect
from robotics.warehouse_map import STARTS

def ensure_robots():
    with connect() as c:
        for rid,(x,y) in STARTS.items():
            c.execute("INSERT OR IGNORE INTO robots(robot_id,x,y,status) VALUES(?,?,?,'AVAILABLE')",(rid,x,y))
            c.execute("INSERT OR IGNORE INTO robot_runtime(robot_id,state,battery_pct,trail_json) VALUES(?,'IDLE',100,?)",(rid,f'[[{x},{y}]]'))

def list_robots():
    ensure_robots()
    with connect() as c:return [dict(r) for r in c.execute('SELECT * FROM robots ORDER BY robot_id')]
