import pytest
from backend.database import init_db,connect
from backend.inventory_service import add_product,update_stock,list_products
from backend.order_service import create_order,cancel_order,get_order
from backend.fulfilment_engine import execute_order
from robotics.astar import astar,path_length
from robotics.robot import Robot

def setup_db(tmp_path,monkeypatch):
    path=tmp_path/'test.db';monkeypatch.setattr('backend.database.DB_PATH',path);monkeypatch.setattr('backend.inventory_service.transaction.__globals__' if False else 'backend.database.DB_PATH',path);init_db(path);return path

def test_database_and_inventory(tmp_path,monkeypatch):
    import backend.database as db
    p=tmp_path/'d.db';monkeypatch.setattr(db,'DB_PATH',p);init_db()
    pid=add_product('Widget','Household','W-1',3,'A',1,2)
    assert list_products()[0]['quantity']==3
    assert update_stock(pid,delta=2)==5
    with pytest.raises(ValueError):update_stock(pid,delta=-9)

def test_astar_path_obstacles_and_unreachable():
    p=astar((0,0),(3,0),{(1,0),(1,1)},rows=4,cols=4);assert p and p[0]==(0,0) and p[-1]==(3,0) and path_length(p)>=5
    assert astar((0,0),(2,2),{(1,0),(0,1)},rows=3,cols=3) is None

def test_robot_step():
    r=Robot('R1',(0,0));r.assign([(0,1),(1,1)]);assert r.step() and r.position==(0,1);r.step();assert r.status=='AVAILABLE' and r.distance==2

def test_classifier_and_unmeasured_metrics():
    from ai.product_classifier import map_category
    from ai.evaluation import detection_metrics
    assert map_category('bottle')=='Bottles' and map_category('zebra')=='Unknown'
    assert detection_metrics([],[])['precision'] is None
