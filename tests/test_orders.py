import sqlite3
import pytest
from backend.database import init_db,connect
from backend.inventory_service import add_product
from backend.order_service import create_order,cancel_order,get_order

def test_order_validation_and_cancel(tmp_path,monkeypatch):
 p=tmp_path/'orders.db';monkeypatch.setattr('backend.database.DB_PATH',p);monkeypatch.setattr('backend.inventory_service.DB_PATH',p,raising=False);monkeypatch.setattr('backend.order_service.DB_PATH',p,raising=False)
 # transaction/connect resolve database module globals.
 init_db(p)
 import backend.database as db
 oldconnect=db.connect
 db.connect=lambda path=None:oldconnect(path or p)
 try:
  pid=add_product('Mug','Household','MUG',2,'S',2,2);oid=create_order('Tester',{pid:1});assert get_order(oid)['status']=='PENDING';cancel_order(oid);assert get_order(oid)['status']=='CANCELLED'
  with pytest.raises(ValueError):create_order('Tester',{pid:3})
 finally:db.connect=oldconnect
