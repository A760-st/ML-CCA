"""Read-only order batch previews using real pending orders and warehouse cells."""
from __future__ import annotations

from backend.database import connect
from robotics.route_optimizer import optimise_stops
from robotics.warehouse_map import OBSTACLES, PACKING

PRIORITY_RANK={'URGENT':0,'HIGH':1,'NORMAL':2,'LOW':3}


def _route_cost(start, stops, blocked):
    route=optimise_stops(start,stops,PACKING,blocked)
    return route['distance'] if route['path'] else None


def preview_order_batches(*,max_orders=3,order_ids=None,blocked=None):
    """Group actual pending orders by urgency and shared/proximate pick cells.

    The output is advisory only. It creates no tasks or assignments, reserves no
    stock, and never deducts inventory. Individual travel assumes a separate
    trip from the same start position for each order; batch travel is one route
    through the union of its product locations to packing.
    """
    capacity=max(1,min(int(max_orders),8))
    with connect() as c:
        if blocked is None:
            blocked=set(OBSTACLES)|{tuple(r) for r in c.execute('SELECT x,y FROM dynamic_obstacles')}
        else:blocked=set(blocked)
        robots=[dict(r) for r in c.execute("""SELECT r.robot_id,r.x,r.y,r.status,rt.state,rt.battery_pct,rt.current_job_id
            FROM robots r JOIN robot_runtime rt ON rt.robot_id=r.robot_id
            WHERE r.status='AVAILABLE' AND rt.state='IDLE' AND rt.current_job_id IS NULL ORDER BY r.robot_id""")]
        params=[];clause="o.status='PENDING'"
        if order_ids:
            ids=[int(v) for v in order_ids]
            if not ids:return {'batches':[],'unbatched_orders':[],'note':'No orders selected.'}
            clause+=' AND o.id IN ('+','.join('?' for _ in ids)+')';params.extend(ids)
        orders=[dict(row) for row in c.execute(f"""SELECT o.id,o.customer,COALESCE(rt.priority,'NORMAL') priority,o.created_at
            FROM orders o LEFT JOIN order_runtime rt ON rt.order_id=o.id WHERE {clause}
            ORDER BY CASE COALESCE(rt.priority,'NORMAL') WHEN 'URGENT' THEN 0 WHEN 'HIGH' THEN 1 WHEN 'NORMAL' THEN 2 ELSE 3 END,o.created_at,o.id""",params)]
        for order in orders:
            order['items']=[dict(row) for row in c.execute("""SELECT oi.product_id,oi.quantity,p.name,p.sku,i.x,i.y
                FROM order_items oi JOIN products p ON p.id=oi.product_id JOIN inventory i ON i.product_id=p.id
                WHERE oi.order_id=? AND oi.deducted=0""",(order['id'],))]
    remaining=list(orders);batches=[]
    while remaining:
        seed=remaining.pop(0);batch=[seed]
        seed_cells={(i['x'],i['y']) for i in seed['items']}
        while remaining and len(batch)<capacity:
            compatible=[o for o in remaining if o['priority']==seed['priority']]
            if not compatible:break
            def proximity(order):
                cells={(i['x'],i['y']) for i in order['items']}
                shared=len(seed_cells&cells)
                distance=min((abs(a[0]-b[0])+abs(a[1]-b[1]) for a in seed_cells or {(0,0)} for b in cells),default=10**6)
                return (-shared,distance,int(order['id']))
            chosen=min(compatible,key=proximity);remaining.remove(chosen);batch.append(chosen)
            seed_cells.update((i['x'],i['y']) for i in chosen['items'])
        cells=list(dict.fromkeys((i['x'],i['y']) for order in batch for i in order['items']))
        individual=[]
        for order in batch:
            stops=[(i['x'],i['y']) for i in order['items'] for _ in range(i['quantity'])]
            costs=[_route_cost((r['x'],r['y']),stops,blocked) for r in robots]
            valid=[value for value in costs if value is not None]
            individual.append(min(valid) if valid else None)
        batch_options=[(_route_cost((r['x'],r['y']),cells,blocked),r['robot_id']) for r in robots]
        valid_batch=[(distance,rid) for distance,rid in batch_options if distance is not None]
        batch_distance=min(valid_batch,default=(None,None))[0]
        individual_distance=sum(individual) if individual and all(v is not None for v in individual) else None
        batches.append({'order_ids':[o['id'] for o in batch],
            'orders':[{'id':o['id'],'customer':o['customer'],'priority':o['priority']} for o in batch],
            'priority':seed['priority'],'pick_cells':cells,'batch_robot':min(valid_batch,key=lambda v:(v[0],v[1]))[1] if valid_batch else None,
            'individual_trips':len(batch),'batch_trips':1,'individual_distance':individual_distance,
            'batch_distance':batch_distance,
            'individual_estimated_seconds':individual_distance+len(cells)*0.75 if individual_distance is not None else None,
            'batch_estimated_seconds':batch_distance+len(cells)*0.75 if batch_distance is not None else None,
            'distance_delta':individual_distance-batch_distance if individual_distance is not None and batch_distance is not None else None})
    return {'batches':batches,'unbatched_orders':[],'note':'Read-only route estimates from pending local orders; no stock, status, task, or robot assignment changed.'}
