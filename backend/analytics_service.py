from backend.database import connect

def summary():
    with connect() as c:
        scalar=lambda q: c.execute(q).fetchone()[0]
        return {'products':scalar('SELECT COUNT(*) FROM products'),'units':scalar('SELECT COALESCE(SUM(quantity),0) FROM inventory'),'pending':scalar("SELECT COUNT(*) FROM orders WHERE status IN ('PENDING','PROCESSING','PICKING','PACKED')"),'completed':scalar("SELECT COUNT(*) FROM orders WHERE status='COMPLETED'"),'robots':scalar("SELECT COUNT(*) FROM robots WHERE status='AVAILABLE'"),'avg_seconds':scalar('SELECT COALESCE(AVG(elapsed_seconds),0) FROM fulfilment_metrics WHERE completed=1'),'distance':scalar('SELECT COALESCE(SUM(total_distance),0) FROM robots'),'detections':scalar('SELECT COUNT(*) FROM detection_history'),'accuracy':None}

def order_trend():
    with connect() as c:return [dict(r) for r in c.execute("SELECT date(created_at) day,COUNT(*) orders,SUM(CASE WHEN status='COMPLETED' THEN 1 ELSE 0 END) completed FROM orders GROUP BY date(created_at) ORDER BY day")]

def category_stock():
    with connect() as c:return [dict(r) for r in c.execute('SELECT category,SUM(i.quantity) units FROM products p JOIN inventory i ON i.product_id=p.id GROUP BY category ORDER BY category')]

def metrics():
    with connect() as c:return [dict(r) for r in c.execute('SELECT * FROM fulfilment_metrics ORDER BY id DESC')]

def digital_twin_metrics():
    """Return operational metrics derived only from persisted local twin data."""
    with connect() as c:
        scalar=lambda query:c.execute(query).fetchone()[0]
        robot_load=c.execute('''SELECT COALESCE(AVG(100.0*rt.busy_ticks/
            MAX(1,rt.busy_ticks+rt.idle_ticks)),0) FROM robots r
            JOIN robot_runtime rt ON rt.robot_id=r.robot_id WHERE r.status<>'OFFLINE' ''').fetchone()[0]
        return {
            'active_robots':scalar("SELECT COUNT(*) FROM robots WHERE status<>'OFFLINE'"),
            'completed_orders':scalar("SELECT COUNT(*) FROM orders WHERE status='COMPLETED'"),
            'pending_orders':scalar("SELECT COUNT(*) FROM orders WHERE status IN('PENDING','PROCESSING','PICKING','PACKED')"),
            'average_fulfilment_seconds':scalar('SELECT COALESCE(AVG(elapsed_seconds),0) FROM fulfilment_metrics WHERE completed=1'),
            'robot_utilization_pct':float(robot_load or 0),
            'average_travel_distance':scalar('SELECT COALESCE(AVG(distance),0) FROM fulfilment_metrics WHERE completed=1'),
            'blocked_route_events':scalar("SELECT COUNT(*) FROM activity_log WHERE event_type='robot_waiting'"),
            'task_reassignments':scalar("SELECT COUNT(*) FROM activity_log WHERE event_type='robot_task_reassigned'"),
        }
