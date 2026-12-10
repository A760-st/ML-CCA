"""Chronological moving-average backtest over completed local orders."""
from __future__ import annotations

from math import sqrt

from backend.database import connect


def evaluate_moving_average(product_id, *, holdout_days=7, window_days=28,
                            minimum_training_days=7,method='moving_average',alpha=0.3):
    """Return honest chronological holdout metrics for a lightweight baseline.

    Daily quantities come only from completed orders whose lines were deducted.
    Calendar gaps are zero-filled between first and last observed order dates.
    MAPE is computed on non-zero actual days only and reports its denominator.
    """
    method=str(method).lower()
    if method not in {'moving_average','exponential_smoothing','seasonal_naive'}:raise ValueError('Unsupported forecast method.')
    if not 0<float(alpha)<=1:raise ValueError('Smoothing alpha must be in (0, 1].')
    holdout_days=max(1,int(holdout_days));window_days=max(1,int(window_days))
    minimum_training_days=max(2,int(minimum_training_days));product_id=int(product_id)
    with connect() as c:
        rows=c.execute("""SELECT date(COALESCE(o.completed_at,o.created_at)) day,SUM(oi.quantity) units
            FROM order_items oi JOIN orders o ON o.id=oi.order_id
            WHERE oi.product_id=? AND oi.deducted=1 AND o.status='COMPLETED'
            GROUP BY date(COALESCE(o.completed_at,o.created_at)) ORDER BY day""",(product_id,)).fetchall()
    if len(rows)<minimum_training_days+holdout_days:
        return {'status':'insufficient_history','product_id':product_id,'observed_order_days':len(rows),
                'minimum_required_order_days':minimum_training_days+holdout_days,
                'message':'Not enough completed, stock-deducted order days for chronological holdout evaluation.'}
    from datetime import date,timedelta
    series={date.fromisoformat(r['day']):int(r['units']) for r in rows}
    first,last=min(series),max(series);daily=[];day=first
    while day<=last:
        daily.append(series.get(day,0));day+=timedelta(days=1)
    if len(daily)<=holdout_days or len(daily)-holdout_days<minimum_training_days:
        return {'status':'insufficient_history','product_id':product_id,'observed_order_days':len(rows),
                'minimum_required_order_days':minimum_training_days+holdout_days,
                'message':'The available calendar history is too short for the requested chronological split.'}
    train=daily[:-holdout_days];actual=daily[-holdout_days:]
    baseline=train[-window_days:]
    if method=='moving_average':
        forecast=sum(baseline)/len(baseline);predictions=[forecast]*len(actual)
    elif method=='exponential_smoothing':
        forecast=float(train[0])
        for value in train[1:]:forecast=float(alpha)*value+(1-float(alpha))*forecast
        predictions=[forecast]*len(actual)
    elif len(train)>=14:
        predictions=[]
        available=list(train)
        for offset in range(len(actual)):
            predictions.append(float(available[-7]));available.append(actual[offset])
        forecast=predictions[0]
    else:
        return {'status':'insufficient_history','product_id':product_id,'observed_order_days':len(rows),
                'minimum_required_calendar_days':minimum_training_days+holdout_days+7,
                'message':'Seasonal-naive evaluation needs at least 14 training calendar days.'}
    errors=[p-a for p,a in zip(predictions,actual)]
    nonzero=[(p,a) for p,a in zip(predictions,actual) if a>0]
    return {'status':'evaluated','product_id':product_id,'method':method,'train_days':len(train),
            'holdout_days':len(actual),'moving_average_window_days':len(baseline) if method=='moving_average' else None,
            'mae':sum(abs(e) for e in errors)/len(errors),
            'rmse':sqrt(sum(e*e for e in errors)/len(errors)),
            'mape_pct':sum(abs(p-a)/a for p,a in nonzero)/len(nonzero)*100 if nonzero else None,
            'mape_nonzero_days':len(nonzero),'zero_demand_holdout_days':len(actual)-len(nonzero),
            'bias_units_per_day':sum(errors)/len(errors),'mean_forecast_units_per_day':forecast,
            'holdout_actual_units':actual,'holdout_forecast_units':predictions,
            'source':'completed local orders with deducted inventory; chronological holdout'}


def compare_forecast_methods(product_id,**kwargs):
    """Evaluate compatible methods on the same chronological product holdout."""
    results={method:evaluate_moving_average(product_id,method=method,**kwargs)
             for method in ('moving_average','exponential_smoothing','seasonal_naive')}
    return {'product_id':int(product_id),'methods':results,
            'split':'same chronological train/holdout window for each method'}
