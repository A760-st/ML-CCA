# 5. Stock update with open-order reservation protection

**Source:** [`backend/inventory_service.py`](../../backend/inventory_service.py), function `update_stock` (lines 24–34).

```python
def update_stock(product_id,delta=None,quantity=None):
    with transaction() as c:
        row=c.execute('SELECT quantity FROM inventory WHERE product_id=?',(product_id,)).fetchone()
        if not row: raise ValueError('Product does not exist.')
        new=int(quantity) if quantity is not None else row['quantity']+int(delta or 0)
        if new<0: raise ValueError('Stock cannot become negative.')
        reserved=c.execute("SELECT COALESCE(SUM(oi.quantity),0) FROM order_items oi JOIN orders o ON o.id=oi.order_id WHERE oi.product_id=? AND oi.deducted=0 AND o.status IN ('PENDING','PROCESSING','PICKING','PACKED')",(product_id,)).fetchone()[0]
        if new<reserved: raise ValueError(f'Stock cannot be reduced below {reserved} units reserved for open orders.')
        c.execute("UPDATE inventory SET quantity=?,updated_at=CURRENT_TIMESTAMP WHERE product_id=?",(new,product_id))
        record_event(c,'inventory_stock_updated',f'Product #{product_id} stock set to {new}.',details={'product_id':product_id,'quantity':new})
        return new
```

**Role:** Prevent non-negative stock changes from reducing physical quantity below units allocated to open orders. The database transaction makes validation and update one operation.
