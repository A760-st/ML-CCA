import backend.database as database
from backend.demand_forecasting import demand_forecasts
from backend.inventory_service import add_product
from backend.warehouse_service import ensure_robots


def setup_forecast_db(tmp_path, monkeypatch):
    monkeypatch.setattr(database, 'DB_PATH', tmp_path / 'forecast.db')
    database.init_db()
    ensure_robots()
    product_id = add_product('Forecast carton', 'Packaging', 'FC-001', 20, 'F-2', 4, 4)
    return product_id


def test_forecast_marks_sparse_order_history_as_insufficient(tmp_path, monkeypatch):
    setup_forecast_db(tmp_path, monkeypatch)
    forecast = demand_forecasts()[0]
    assert forecast['observed_order_days'] == 0
    assert forecast['daily_average'] is None
    assert forecast['suggested_reorder_quantity'] is None
    assert forecast['stockout_risk'] == 'Insufficient history'


def test_moving_average_and_reorder_advice_use_only_completed_deducted_orders(tmp_path, monkeypatch):
    product_id = setup_forecast_db(tmp_path, monkeypatch)
    with database.transaction() as conn:
        for day, quantity in zip(range(4, -1, -1), range(1, 6)):
            order_id = conn.execute("""INSERT INTO orders(customer,status,created_at,completed_at)
                VALUES(?,'COMPLETED',date('now',?),date('now',?))""",
                (f'Simulated order day {day}', f'-{day} days', f'-{day} days')).lastrowid
            conn.execute('INSERT INTO order_items(order_id,product_id,quantity,deducted) VALUES(?,?,?,1)',
                         (order_id, product_id, quantity))
        pending_id = conn.execute("INSERT INTO orders(customer,status) VALUES('Not completed','PENDING')").lastrowid
        conn.execute('INSERT INTO order_items(order_id,product_id,quantity) VALUES(?,?,100)', (pending_id, product_id))
    forecast = demand_forecasts()[0]
    assert forecast['observed_order_days'] == 5
    assert forecast['recorded_demand_units'] == 15
    assert forecast['daily_average'] == round(15 / 28, 3)
    assert forecast['forecast_7_day_units'] == round((15 / 28) * 7, 2)
    assert forecast['reorder_point_units'] is not None
    assert forecast['suggested_reorder_quantity'] is not None
