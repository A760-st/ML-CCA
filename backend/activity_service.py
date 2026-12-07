import json
from backend.database import connect,transaction

def record_event(con,event_type,message,order_id=None,robot_id=None,details=None):
    con.execute('INSERT INTO activity_log(event_type,message,order_id,robot_id,details_json) VALUES(?,?,?,?,?)',
        (str(event_type),str(message),order_id,robot_id,json.dumps(details or {},sort_keys=True)))

def recent_activity(limit=50):
    with connect() as con:
        return [dict(r) for r in con.execute('SELECT * FROM activity_log ORDER BY id DESC LIMIT ?',(max(1,min(int(limit),500)),))]

def order_lifecycle(order_id):
    with connect() as con:
        row=con.execute('SELECT priority,lifecycle FROM order_runtime WHERE order_id=?',(order_id,)).fetchone()
        return dict(row) if row else None
