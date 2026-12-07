from backend.database import connect, transaction
from backend.activity_service import record_event

def create_order(customer,items,priority='NORMAL'):
    customer=str(customer).strip()
    if not customer or not items: raise ValueError('Customer and at least one item are required.')
    priority=str(priority).upper()
    if priority not in {'LOW','NORMAL','HIGH','URGENT'}:raise ValueError('Priority must be LOW, NORMAL, HIGH, or URGENT.')
    clean={int(k):int(v) for k,v in items.items()}
    if any(v<=0 for v in clean.values()): raise ValueError('Order quantities must be positive.')
    with transaction() as c:
        for pid,qty in clean.items():
            row=c.execute("SELECT quantity,(SELECT COALESCE(SUM(oi.quantity),0) FROM order_items oi JOIN orders o ON o.id=oi.order_id WHERE oi.product_id=i.product_id AND oi.deducted=0 AND o.status IN ('PENDING','PROCESSING','PICKING','PACKED')) reserved FROM inventory i WHERE product_id=?",(pid,)).fetchone()
            if not row: raise ValueError(f'Product {pid} not found.')
            available=row['quantity']-row['reserved']
            if available<qty: raise ValueError(f'Insufficient unreserved stock for product {pid}: available {available}.')
        oid=c.execute("INSERT INTO orders(customer,status) VALUES(?,'PENDING')",(customer,)).lastrowid
        c.executemany('INSERT INTO order_items(order_id,product_id,quantity) VALUES(?,?,?)',[(oid,p,q) for p,q in clean.items()])
        c.execute("INSERT INTO order_runtime(order_id,priority,lifecycle) VALUES(?,?,'PLACED')",(oid,priority))
        record_event(c,'order_received',f'Order #{oid} received with {len(clean)} product line(s).',order_id=oid,details={'priority':priority,'items':clean})
        return oid

def get_order(order_id):
    with connect() as c:
        o=c.execute('SELECT * FROM orders WHERE id=?',(order_id,)).fetchone()
        if not o:return None
        d=dict(o);runtime=c.execute('SELECT priority,lifecycle FROM order_runtime WHERE order_id=?',(order_id,)).fetchone();d.update(dict(runtime) if runtime else {'priority':'NORMAL','lifecycle':d['status']});d['items']=[dict(r) for r in c.execute('SELECT oi.*,p.name,p.sku,i.shelf,i.x,i.y FROM order_items oi JOIN products p ON p.id=oi.product_id JOIN inventory i ON i.product_id=p.id WHERE oi.order_id=?',(order_id,))];return d

def list_orders():
    with connect() as c:return [dict(r) for r in c.execute("SELECT o.*,COALESCE(rt.priority,'NORMAL') priority,COALESCE(rt.lifecycle,o.status) lifecycle,COUNT(oi.id) item_count FROM orders o LEFT JOIN order_items oi ON oi.order_id=o.id LEFT JOIN order_runtime rt ON rt.order_id=o.id GROUP BY o.id ORDER BY o.id DESC")]

def cancel_order(order_id):
    with transaction() as c:
        r=c.execute('SELECT status FROM orders WHERE id=?',(order_id,)).fetchone()
        if not r:raise ValueError('Order not found.')
        if r['status']!='PENDING':raise ValueError('Only pending orders can be cancelled.')
        c.execute("UPDATE orders SET status='CANCELLED',updated_at=CURRENT_TIMESTAMP WHERE id=?",(order_id,))
        c.execute("UPDATE order_runtime SET lifecycle='CANCELLED' WHERE order_id=?",(order_id,))
        record_event(c,'order_cancelled',f'Order #{order_id} cancelled while pending.',order_id=order_id)
