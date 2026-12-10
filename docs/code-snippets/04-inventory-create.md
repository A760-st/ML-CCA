# 4. Atomic product and inventory creation

**Source:** [`backend/inventory_service.py`](../../backend/inventory_service.py), function `add_product` (lines 12–22).

```python
def add_product(name,category,sku,quantity,shelf,x,y,unit_weight=0.5,low_stock_threshold=5):
    name=str(name).strip(); sku=str(sku).strip().upper()
    if not name or not category or not sku: raise ValueError('Name, category, and SKU are required.')
    x=int(x); y=int(y)
    if int(quantity)<0: raise ValueError('Quantity must be non-negative.')
    if not valid((x,y)): raise ValueError('Storage location is outside the warehouse or blocked by an obstacle.')
    with transaction() as c:
        cur=c.execute('INSERT INTO products(name,category,sku,unit_weight,low_stock_threshold) VALUES(?,?,?,?,?)',(name,category,sku,float(unit_weight),int(low_stock_threshold)))
        c.execute('INSERT INTO inventory(product_id,quantity,shelf,x,y) VALUES(?,?,?,?,?)',(cur.lastrowid,int(quantity),str(shelf),int(x),int(y)))
        record_event(c,'inventory_product_added',f'Product {sku} added with {int(quantity)} units.')
        return cur.lastrowid
```

**Role:** Validate an inventory item and its grid position, then insert product metadata, initial stock/location, and an activity event in one SQLite transaction. A failure rolls back the multi-table change.
