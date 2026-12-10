# 6. Order creation with reserved-stock validation

**Source:** [`backend/order_service.py`](../../backend/order_service.py), function `create_order` (lines 4–21).

```python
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
```

**Role:** Validate customer, requested quantities, priority, and stock not already reserved by another open order. It inserts the pending order, its item lines, lifecycle record, and event in one transaction. Stock deduction is deferred until fulfilment.
