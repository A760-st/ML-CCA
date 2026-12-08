"""Conservative demand estimates from completed local warehouse orders.

All order records in this project are user-entered or simulated prototype data,
not an external sales feed. Forecast values stay unavailable until enough
distinct demand days have been observed.
"""
from __future__ import annotations

from math import ceil, sqrt

from backend.database import connect

HISTORY_DAYS = 28
MIN_ORDER_DAYS = 5
FORECAST_DAYS = 7
LEAD_TIME_DAYS = 7
TARGET_COVERAGE_DAYS = 14
SERVICE_LEVEL_Z = 1.65

def _daily_std(units_by_day, history_days):
    """Sample standard deviation of daily demand, including missing days as zero."""
    series=list(units_by_day)+[0]*max(0,history_days-len(units_by_day))
    if len(series)<2:return 0.0
    mean=sum(series)/len(series)
    return sqrt(sum((v-mean)**2 for v in series)/(len(series)-1))


def demand_forecasts(*, history_days=HISTORY_DAYS, min_order_days=MIN_ORDER_DAYS,
                     lead_time_days=LEAD_TIME_DAYS,
                     target_coverage_days=TARGET_COVERAGE_DAYS):
    """Return a per-product moving-average forecast and cautious reorder advice.

    Missing calendar days count as zero demand. Only completed order lines whose
    stock was actually deducted are counted. If fewer than ``min_order_days``
    distinct demand days occur inside the window, projected metrics and reorder
    advice are ``None`` so sparse data is not presented as reliable.
    """
    history_days = max(1, int(history_days))
    min_order_days = max(1, int(min_order_days))
    lead_time_days = max(1, int(lead_time_days))
    target_coverage_days = max(1, int(target_coverage_days))
    with connect() as conn:
        products = [dict(row) for row in conn.execute("""
            SELECT p.id AS product_id,p.name,p.sku,p.low_stock_threshold,
                   i.quantity AS current_stock
            FROM products p JOIN inventory i ON i.product_id=p.id
            ORDER BY p.name
        """)]
        rows = conn.execute("""
            SELECT oi.product_id,date(COALESCE(o.completed_at,o.created_at)) AS demand_day,
                   SUM(oi.quantity) AS units
            FROM order_items oi JOIN orders o ON o.id=oi.order_id
            WHERE o.status='COMPLETED' AND oi.deducted=1
              AND date(COALESCE(o.completed_at,o.created_at)) >= date('now', ?)
            GROUP BY oi.product_id,date(COALESCE(o.completed_at,o.created_at))
        """, (f'-{history_days - 1} days',)).fetchall()
    by_product = {}
    for row in rows:
        by_product.setdefault(row['product_id'], []).append((row['demand_day'], int(row['units'])))

    forecasts = []
    for product in products:
        days = by_product.get(product['product_id'], [])
        total = sum(units for _, units in days)
        observed_days = len(days)
        enough = observed_days >= min_order_days
        daily_average = total / history_days if enough else None
        daily_std = _daily_std([units for _,units in days], history_days) if enough else None
        if enough:
            forecast = round(daily_average * FORECAST_DAYS, 2)
            safety_stock = ceil(SERVICE_LEVEL_Z * daily_std * sqrt(lead_time_days))
            reorder_point = ceil(daily_average * lead_time_days + safety_stock)
            target_stock = ceil(daily_average * (lead_time_days + target_coverage_days) + safety_stock)
            reorder_quantity = max(0, target_stock - int(product['current_stock']))
            if product['current_stock'] <= forecast:
                risk = 'High'
            elif product['current_stock'] <= reorder_point:
                risk = 'Elevated'
            else:
                risk = 'Low'
        else:
            forecast = safety_stock = reorder_point = reorder_quantity = None
            risk = 'Insufficient history'
        forecasts.append({
            **product,
            'history_days': history_days,
            'observed_order_days': observed_days,
            'recorded_demand_units': total,
            'daily_average': round(daily_average, 3) if daily_average is not None else None,
            'daily_std': round(daily_std, 3) if daily_std is not None else None,
            'forecast_7_day_units': forecast,
            'safety_stock_units': safety_stock,
            'reorder_point_units': reorder_point,
            'suggested_reorder_quantity': reorder_quantity,
            'stockout_risk': risk,
            'forecast_reliable': enough,
        })
    return forecasts
