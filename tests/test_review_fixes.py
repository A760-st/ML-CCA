"""Regression checks adapted from the ML-CCA review package."""
import pytest

import backend.database as database
import robotics.simulation_service as sim
from ai.evaluation import best_f1_operating_point
from backend.demand_forecasting import _daily_std, demand_forecasts
from backend.inventory_service import add_product
from backend.order_service import create_order
from backend.warehouse_service import ensure_robots


@pytest.fixture
def review_db(tmp_path, monkeypatch):
    monkeypatch.setattr(database, 'DB_PATH', tmp_path / 'review.db')
    database.init_db(); ensure_robots()
    return add_product('Review carton', 'Packaging', 'REV-1', 10, 'R-1', 4, 2)


def test_tick_rate_limit_ignores_extra_pollers(review_db, monkeypatch):
    sim.start_simulation()
    monkeypatch.setattr(sim, '_last_tick_at', 0.0)
    sim.tick_simulation(min_interval=60)
    sim.tick_simulation(min_interval=60)
    assert sim.simulation_state()['tick'] == 1


def test_safety_stock_uses_demand_variability():
    assert _daily_std([5, 5, 5, 5], 4) == 0.0
    assert _daily_std([10], 4) == pytest.approx(5.0)


def test_best_f1_point_finds_lower_threshold():
    records=[{'image_id':'a','ground_truth':[[0,0,10,10],[20,20,30,30]],
              'predictions':[[0,0,10,10],[20,20,30,30]],'scores':[0.9,0.1]}]
    best=best_f1_operating_point(records)
    assert best['recall']==1.0 and best['confidence_threshold']<=0.1


def test_forecast_safety_stock_differs_for_lumpy_demand(review_db):
    lumpy=add_product('Lumpy carton','Packaging','REV-LUMPY',10,'R-3',12,2)
    with database.transaction() as c:
        for day in range(6):
            for pid,qty in ((review_db,[2,2,2,2,2,2][day]),(lumpy,[7,1,1,1,1,1][day])):
                oid=c.execute("INSERT INTO orders(customer,status,created_at,completed_at) VALUES('x','COMPLETED',date('now',?),date('now',?))",(f'-{day} days',f'-{day} days')).lastrowid
                c.execute('INSERT INTO order_items(order_id,product_id,quantity,deducted) VALUES(?,?,?,1)',(oid,pid,qty))
    rows={row['sku']:row for row in demand_forecasts()}
    assert rows['REV-1']['daily_average']==rows['REV-LUMPY']['daily_average']
    assert rows['REV-1']['safety_stock_units']<rows['REV-LUMPY']['safety_stock_units']
