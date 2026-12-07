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
