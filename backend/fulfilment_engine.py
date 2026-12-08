from time import perf_counter
from backend.database import connect,transaction
from backend.activity_service import record_event
from backend.order_service import get_order
from backend.warehouse_service import ensure_robots
from robotics.route_optimizer import optimise_stops
from robotics.warehouse_map import PACKING,OBSTACLES
from robotics.simulation_service import list_dynamic_obstacles

def execute_order(order_id,robot_id=None):
    order=get_order(order_id)
    if not order:raise ValueError('Order not found.')
    if order['status'] not in ('PENDING','PROCESSING','PICKING'):raise ValueError('Order cannot be fulfilled from status '+order['status'])
    ensure_robots(); started=perf_counter()
    with transaction() as c:
        current=c.execute('SELECT status FROM orders WHERE id=?',(order_id,)).fetchone()
        if not current or current['status']!='PENDING':raise ValueError('Order is no longer pending and cannot be assigned.')
        if robot_id is None:
            r=c.execute("SELECT robot_id,x,y FROM robots WHERE status='AVAILABLE' ORDER BY robot_id LIMIT 1").fetchone()
        else:r=c.execute("SELECT robot_id,x,y FROM robots WHERE robot_id=? AND status='AVAILABLE'",(robot_id,)).fetchone()
        if not r:raise ValueError('No available robot.')
        c.execute("UPDATE orders SET status='PROCESSING',robot_id=?,updated_at=CURRENT_TIMESTAMP WHERE id=?",(r['robot_id'],order_id))
        c.execute("UPDATE robots SET status='BUSY' WHERE robot_id=?",(r['robot_id'],))
        task_id=c.execute("INSERT INTO picking_tasks(order_id,robot_id,status,current_stop) VALUES(?,?,'ASSIGNED',0)",(order_id,r['robot_id'])).lastrowid
        c.execute("UPDATE order_runtime SET lifecycle='VALIDATED' WHERE order_id=?",(order_id,))
        c.execute("UPDATE robot_runtime SET state='MANUAL_FULFILLMENT',destination_x=?,destination_y=?,updated_at=CURRENT_TIMESTAMP WHERE robot_id=?",(PACKING[0],PACKING[1],r['robot_id']))
        record_event(c,'robot_assigned',f"Robot {r['robot_id']} assigned to order #{order_id}.",order_id,r['robot_id'])
        record_event(c,'robot_navigation_started',f"Robot {r['robot_id']} started the manual fulfillment route.",order_id,r['robot_id'])
    stops=[(i['x'],i['y']) for i in order['items'] for _ in range(i['quantity'])]
    route=optimise_stops((r['x'],r['y']),stops,PACKING,OBSTACLES|set(list_dynamic_obstacles()))
    if not route['path']:
        with transaction() as c:
            c.execute("UPDATE robots SET status='AVAILABLE' WHERE robot_id=?",(r['robot_id'],))
            c.execute("UPDATE orders SET status='FAILED',updated_at=CURRENT_TIMESTAMP WHERE id=?",(order_id,))
            c.execute("UPDATE picking_tasks SET status='FAILED',updated_at=CURRENT_TIMESTAMP WHERE id=?",(task_id,))
        raise ValueError('No valid warehouse route found.')
    # Atomic finalization prevents partial stock deductions.
    elapsed=max(0.01,perf_counter()-started+route['distance']*0.08+len(stops)*0.25)
    with transaction() as c:
        current=c.execute('SELECT status FROM orders WHERE id=?',(order_id,)).fetchone()
        if not current or current['status'] not in ('PROCESSING','PICKING'):raise ValueError('Order state changed during fulfilment.')
        for item in order['items']:
            inv=c.execute('SELECT quantity FROM inventory WHERE product_id=?',(item['product_id'],)).fetchone()
            if inv is None or inv['quantity']<item['quantity']:
                c.execute("UPDATE robots SET status='AVAILABLE' WHERE robot_id=?",(r['robot_id'],))
                c.execute("UPDATE robot_runtime SET state='IDLE',destination_x=NULL,destination_y=NULL,updated_at=CURRENT_TIMESTAMP WHERE robot_id=?",(r['robot_id'],))
                c.execute("UPDATE orders SET status='FAILED',updated_at=CURRENT_TIMESTAMP WHERE id=?",(order_id,))
                c.execute("UPDATE picking_tasks SET status='FAILED',updated_at=CURRENT_TIMESTAMP WHERE id=?",(task_id,))
                c.execute("UPDATE order_runtime SET lifecycle='FAILED' WHERE order_id=?",(order_id,))
                raise ValueError('Insufficient stock at fulfilment; no stock was deducted.')
        c.execute("UPDATE orders SET status='PICKING',updated_at=CURRENT_TIMESTAMP WHERE id=?",(order_id,))
        c.execute("UPDATE picking_tasks SET status='PICKING',current_stop=?,updated_at=CURRENT_TIMESTAMP WHERE id=?",(len(stops),task_id))
        c.execute("UPDATE order_runtime SET lifecycle='PICKING' WHERE order_id=?",(order_id,))
        for item in order['items']:
            c.execute('UPDATE inventory SET quantity=quantity-?,updated_at=CURRENT_TIMESTAMP WHERE product_id=?',(item['quantity'],item['product_id']))
            c.execute('UPDATE order_items SET deducted=1 WHERE id IN (SELECT id FROM order_items WHERE order_id=? AND product_id=?)',(order_id,item['product_id']))
            record_event(c,'product_picked',f"Picked {item['quantity']} × {item['name']} for order #{order_id}.",order_id,r['robot_id'],{'product_id':item['product_id'],'quantity':item['quantity']})
        record_event(c,'packing_station_reached',f"Robot {r['robot_id']} reached packing for order #{order_id}.",order_id,r['robot_id'])
        c.execute("UPDATE order_runtime SET lifecycle='PACKING' WHERE order_id=?",(order_id,))
        c.execute("UPDATE orders SET status='COMPLETED',completed_at=CURRENT_TIMESTAMP,updated_at=CURRENT_TIMESTAMP,route_distance=?,fulfilment_seconds=? WHERE id=?",(route['distance'],elapsed,order_id))
        c.execute("UPDATE order_runtime SET lifecycle='COMPLETED' WHERE order_id=?",(order_id,))
        c.execute("UPDATE picking_tasks SET status='COMPLETED',updated_at=CURRENT_TIMESTAMP WHERE id=?",(task_id,))
        c.execute("UPDATE robots SET x=?,y=?,status='AVAILABLE',total_distance=total_distance+?,completed_picks=completed_picks+? WHERE robot_id=?",(PACKING[0],PACKING[1],route['distance'],len(stops),r['robot_id']))
        c.execute("UPDATE robot_runtime SET state='IDLE',battery_pct=MAX(0,battery_pct-?),destination_x=NULL,destination_y=NULL,move_target_x=NULL,move_target_y=NULL,move_progress=0,updated_at=CURRENT_TIMESTAMP WHERE robot_id=?",(route['distance']*0.5,r['robot_id']))
        record_event(c,'order_dispatched',f'Order #{order_id} moved from packing to dispatch.',order_id,r['robot_id'])
        record_event(c,'order_completed',f'Order #{order_id} completed; stock deducted once.',order_id,r['robot_id'],{'distance':route['distance'],'picks':len(stops)})
        c.execute('INSERT INTO fulfilment_metrics(order_id,robot_id,distance,elapsed_seconds,pick_count,completed) VALUES(?,?,?,?,?,1)',(order_id,r['robot_id'],route['distance'],elapsed,len(stops)))
        c.execute('INSERT INTO simulation_runs(order_id,mode,distance,movements,seconds,completed) VALUES(?,?,?,?,?,1)',(order_id,'SMART',route['distance'],route['distance'],elapsed))
    return {'order_id':order_id,'robot_id':r['robot_id'],'route':route['path'],'stops':route['order'],'distance':route['distance'],'baseline_distance':route['baseline_distance'],'seconds':elapsed,'picks':len(stops)}
