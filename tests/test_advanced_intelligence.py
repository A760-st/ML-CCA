from datetime import date, timedelta
import pytest

import backend.database as database
from backend.congestion_intelligence import congestion_data_snapshot
from backend.forecast_evaluation import compare_forecast_methods, evaluate_moving_average
from backend.inventory_service import add_product
from backend.order_batching import preview_order_batches
from backend.order_service import create_order
from backend.warehouse_service import ensure_robots
from robotics.simulation_service import add_robot, _charging_option
from robotics.experiments import run_reproducible_experiment
from backend.inventory_service import list_products


@pytest.fixture
def intelligence_db(tmp_path, monkeypatch):
    monkeypatch.setattr(database,'DB_PATH',tmp_path/'intelligence.db')
    database.init_db();ensure_robots()
    p1=add_product('Batch item A','Packaging','BATCH-A',30,'A',4,2)
    p2=add_product('Batch item B','Packaging','BATCH-B',30,'B',5,2)
    return p1,p2


def test_order_batch_preview_uses_pending_orders_and_does_not_mutate(intelligence_db):
    p1,p2=intelligence_db
    first=create_order('Customer A',{p1:1},priority='HIGH')
    second=create_order('Customer B',{p2:2},priority='HIGH')
    normal=create_order('Customer C',{p1:1},priority='NORMAL')
    with database.connect() as c:
        before_stock=[tuple(r) for r in c.execute('SELECT product_id,quantity FROM inventory ORDER BY product_id')]
        before_tasks=c.execute('SELECT count(*) FROM picking_tasks').fetchone()[0]
    preview=preview_order_batches(max_orders=2)
    high=next(batch for batch in preview['batches'] if first in batch['order_ids'])
    assert set(high['order_ids'])=={first,second}
    assert normal not in high['order_ids']
    assert high['batch_trips']==1 and high['individual_trips']==2
    with database.connect() as c:
        assert [tuple(r) for r in c.execute('SELECT product_id,quantity FROM inventory ORDER BY product_id')]==before_stock
        assert c.execute('SELECT count(*) FROM picking_tasks').fetchone()[0]==before_tasks
        assert all(r['status']=='PENDING' for r in c.execute('SELECT status FROM orders'))


def test_forecast_backtest_is_chronological_and_handles_zero_days(intelligence_db):
    p1,_=intelligence_db
    today=date.today()
    with database.transaction() as c:
        for offset in range(14,0,-1):
            when=(today-timedelta(days=offset)).isoformat()
            quantity=0 if offset in (2,4) else 3
            if quantity:
                oid=c.execute("INSERT INTO orders(customer,status,created_at,completed_at) VALUES('history','COMPLETED',?,?)",(when,when)).lastrowid
                c.execute('INSERT INTO order_items(order_id,product_id,quantity,deducted) VALUES(?,?,?,1)',(oid,p1,quantity))
    result=evaluate_moving_average(p1,holdout_days=4,window_days=7,minimum_training_days=7)
    assert result['status']=='evaluated'
    assert result['train_days']>=7 and result['holdout_days']==4
    assert result['zero_demand_holdout_days']>=1
    assert result['mape_nonzero_days']+result['zero_demand_holdout_days']==4
    compared=compare_forecast_methods(p1,holdout_days=4,window_days=7,minimum_training_days=7)
    assert set(compared['methods'])=={'moving_average','exponential_smoothing','seasonal_naive'}
    assert compared['methods']['moving_average']['mae']==result['mae']


def test_forecast_backtest_reports_insufficient_history(intelligence_db):
    p1,_=intelligence_db
    assert evaluate_moving_average(p1)['status']=='insufficient_history'


def test_all_charging_stations_are_reserved_by_other_robots(intelligence_db):
    add_robot()  # R-03
    with database.transaction() as c:
        for rid,station in (('R-01',(1,0)),('R-02',(1,13))):
            c.execute('UPDATE robots SET x=?,y=? WHERE robot_id=?',(*station,rid))
            c.execute("UPDATE robot_runtime SET state='CHARGING',destination_x=?,destination_y=? WHERE robot_id=?",(*station,rid))
        option=_charging_option(c,'R-03',(3,12),set(),set())
    assert option is None


def test_congestion_features_do_not_claim_unvalidated_prediction(intelligence_db):
    snapshot=congestion_data_snapshot()
    assert snapshot['model_trained'] is False
    assert snapshot['labeled_outcomes']==0
    assert 'cannot be claimed' in snapshot['message']


def test_experiment_includes_repeatable_coordinated_fleet_metrics(intelligence_db):
    a=run_reproducible_experiment(seed=17,scenario_count=2,products=list_products())
    b=run_reproducible_experiment(seed=17,scenario_count=2,products=list_products())
    summary=a['summary']['Coordinated multi-robot preview']
    assert summary['requested_destinations']>=summary['completed_destinations']
    assert summary['total_conflicts']==0
    assert a['summary']==b['summary']
