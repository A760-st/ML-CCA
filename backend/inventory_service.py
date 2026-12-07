from backend.database import connect, transaction
from backend.activity_service import record_event
from robotics.warehouse_map import valid

def list_products(search='',category='All'):
    sql='SELECT p.*,i.quantity,i.shelf,i.x,i.y,i.updated_at,CASE WHEN i.quantity<=p.low_stock_threshold THEN 1 ELSE 0 END low_stock FROM products p JOIN inventory i ON i.product_id=p.id WHERE 1=1'; args=[]
    if search: sql+=' AND (p.name LIKE ? OR p.sku LIKE ?)'; args += [f'%{search}%',f'%{search}%']
    if category!='All': sql+=' AND p.category=?'; args.append(category)
    sql+=' ORDER BY p.name'
    with connect() as c: return [dict(r) for r in c.execute(sql,args)]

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

def edit_product(product_id,**fields):
    allowed={'name','category','sku','unit_weight','low_stock_threshold'}
    with transaction() as c:
        p=c.execute('SELECT p.id,i.x,i.y FROM products p JOIN inventory i ON i.product_id=p.id WHERE p.id=?',(product_id,)).fetchone()
        if not p: raise ValueError('Product not found.')
        changes={k:v for k,v in fields.items() if k in allowed}
        if changes: c.execute('UPDATE products SET '+','.join(k+'=?' for k in changes)+' WHERE id=?',(*changes.values(),product_id))
        inv={k:v for k,v in fields.items() if k in {'shelf','x','y'}}
        if inv:
            x=int(inv.get('x',p['x'])); y=int(inv.get('y',p['y']))
            if not valid((x,y)): raise ValueError('Storage location is outside the warehouse or blocked by an obstacle.')
            inv.update({k:int(v) for k,v in list(inv.items()) if k in {'x','y'}})
            c.execute('UPDATE inventory SET '+','.join(k+'=?' for k in inv)+' WHERE product_id=?',(*inv.values(),product_id))
        if changes or inv:record_event(c,'inventory_product_edited',f'Product #{product_id} updated.')

def delete_product(product_id):
    with transaction() as c:
        c.execute('DELETE FROM products WHERE id=?',(product_id,))
        record_event(c,'inventory_product_deleted',f'Product #{product_id} deleted.')

def get_product(product_id):
    with connect() as c:
        r=c.execute('SELECT p.*,i.quantity,i.shelf,i.x,i.y FROM products p JOIN inventory i ON i.product_id=p.id WHERE p.id=?',(product_id,)).fetchone(); return dict(r) if r else None
