from backend.database import init_db
from backend.inventory_service import add_product,update_stock
from backend.order_service import create_order,get_order
from backend.fulfilment_engine import execute_order

def test_fulfilment_deducts_once(tmp_path,monkeypatch):
    import backend.database as db
    monkeypatch.setattr(db,'DB_PATH',tmp_path/'fulfil.db');init_db()
    import backend.warehouse_service as wh
    monkeypatch.setattr(wh,'connect',lambda path=None: db.connect())
    from backend.database import connect
    pid=add_product('Bottle','Bottles','B-01',5,'S1',4,2)
    oid=create_order('Test',{pid:2});result=execute_order(oid)
    assert get_order(oid)['status']=='COMPLETED'
    assert next(p['quantity'] for p in __import__('backend.inventory_service',fromlist=['list_products']).list_products() if p['id']==pid)==3
    assert result['picks']==2
    try:execute_order(oid)
    except ValueError:pass
    else:raise AssertionError('Completed orders must not be fulfilled twice')
    with connect() as c:assert c.execute('SELECT COUNT(*) FROM fulfilment_metrics WHERE order_id=?',(oid,)).fetchone()[0]==1
