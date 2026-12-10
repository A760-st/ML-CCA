"""Persistent, opt-in digital-twin simulation for the existing warehouse app.

Order creation and the existing synchronous fulfilment service remain available.
This module only advances orders while the user has explicitly started the twin.
Each animation pulse is a short SQLite transaction so pause/restart never loses
the current robot cell, route index, stock-pick flag, or activity history.
"""
from __future__ import annotations

import json
import random
import time
from backend.activity_service import record_event
from backend.database import connect,init_db,transaction
from backend.inventory_service import list_products
from backend.order_service import create_order
from backend.warehouse_service import ensure_robots
from robotics.astar import astar,path_length
from robotics.route_optimizer import optimise_stops
from robotics.task_allocator import allocate_tasks,DEFAULT_CAPACITY_UNITS
from robotics.warehouse_map import (ROWS,COLS,PACKING,DISPATCH,STARTS,OBSTACLES,
    CHARGING_STATIONS,PICKING_STATIONS,ENTRANCES,valid)

SIM_STEP_SECONDS=0.25
MOVE_BATTERY_PER_CELL=0.7
PICK_BATTERY_PER_STOP=0.3
BATTERY_SAFETY_RESERVE=10.0
LOW_BATTERY=22.0
CHARGE_TARGET=85.0
ROBOT_CARRYING_CAPACITY_UNITS=DEFAULT_CAPACITY_UNITS

def simulation_state():
    with connect() as c:
        r=c.execute('SELECT * FROM simulation_state WHERE id=1').fetchone()
        return dict(r) if r else {'id':1,'status':'STOPPED','speed':1.0,'tick':0,'seed':42}

def _set_status(status,event_type,message):
    with transaction() as c:
        c.execute('UPDATE simulation_state SET status=?,updated_at=CURRENT_TIMESTAMP WHERE id=1',(status,))
        record_event(c,event_type,message)
    return simulation_state()

def start_simulation():
    return _set_status('RUNNING','simulation_started','Warehouse simulation started by the user.')

def pause_simulation():
    return _set_status('PAUSED','simulation_paused','Warehouse simulation paused; current tasks and inventory state were preserved.')

def resume_simulation():
    return _set_status('RUNNING','simulation_resumed','Warehouse simulation resumed from its persisted positions.')

def reset_simulation():
    """Reset the view/timeline only; never reverse orders or inventory changes."""
    with transaction() as c:
        c.execute("UPDATE simulation_state SET status='PAUSED',tick=0,updated_at=CURRENT_TIMESTAMP WHERE id=1")
        for r in c.execute('SELECT robot_id,x,y FROM robots'):
            c.execute('UPDATE robot_runtime SET trail_json=?,updated_at=CURRENT_TIMESTAMP WHERE robot_id=?',(json.dumps([[r['x'],r['y']]]),r['robot_id']))
        record_event(c,'simulation_visual_reset','Visual trail reset at current positions; active jobs, orders, and stock were preserved.')
    return simulation_state()

def set_simulation_speed(speed):
    speed=float(speed)
    if speed not in (0.5,1.0,2.0,4.0):raise ValueError('Simulation speed must be 0.5x, 1x, 2x, or 4x.')
    with transaction() as c:
        c.execute('UPDATE simulation_state SET speed=?,updated_at=CURRENT_TIMESTAMP WHERE id=1',(speed,))
        record_event(c,'simulation_speed_changed',f'Simulation speed set to {speed:g}x.',details={'speed':speed})
    return simulation_state()

def _blocked(c):
    return set(OBSTACLES)|{(r['x'],r['y']) for r in c.execute('SELECT x,y FROM dynamic_obstacles')}

def list_dynamic_obstacles():
    with connect() as c:return [tuple(r) for r in c.execute('SELECT x,y FROM dynamic_obstacles ORDER BY y,x')]

def add_obstacle(x,y):
    p=(int(x),int(y))
    if not (0<=p[0]<COLS and 0<=p[1]<ROWS) or p in OBSTACLES:raise ValueError('Choose a free warehouse cell; static obstacles cannot be changed.')
    if p in {PACKING,DISPATCH,*PICKING_STATIONS,*CHARGING_STATIONS,*ENTRANCES}:raise ValueError('A station or entry point cannot be blocked.')
    with transaction() as c:
        if c.execute('SELECT 1 FROM products p JOIN inventory i ON i.product_id=p.id WHERE i.x=? AND i.y=?',(p[0],p[1])).fetchone():raise ValueError('A product storage location cannot be blocked.')
        if c.execute('SELECT 1 FROM robots WHERE x=? AND y=?',(p[0],p[1])).fetchone():raise ValueError('A robot is currently occupying that cell.')
        if c.execute('SELECT 1 FROM robot_runtime WHERE move_target_x=? AND move_target_y=? AND move_progress<1',(p[0],p[1])).fetchone():raise ValueError('A robot is moving into that cell.')
        c.execute('INSERT INTO dynamic_obstacles(x,y) VALUES(?,?)',p)
        record_event(c,'obstacle_added',f'Dynamic obstacle added at {p}.',details={'x':p[0],'y':p[1]})
    return p

def remove_obstacle(x,y):
    p=(int(x),int(y))
    with transaction() as c:
        cur=c.execute('DELETE FROM dynamic_obstacles WHERE x=? AND y=?',p)
        if not cur.rowcount:raise ValueError('No user-added obstacle exists at that cell.')
        record_event(c,'obstacle_removed',f'Dynamic obstacle removed from {p}.',details={'x':p[0],'y':p[1]})
    return p

def add_robot():
    """Add a robot at a free aisle cell without changing the two original IDs."""
    candidates=[(2,1),(3,1),(2,11),(3,11),(4,11),(5,11),(2,0),(2,13)]
    with transaction() as c:
        blocked=_blocked(c)
        occupied={(r['x'],r['y']) for r in c.execute('SELECT x,y FROM robots')}
        product_cells={(r['x'],r['y']) for r in c.execute('SELECT x,y FROM inventory')}
        spawn=next((p for p in candidates if valid(p,blocked) and p not in occupied and p not in product_cells and p not in PICKING_STATIONS),None)
        if spawn is None:raise ValueError('No free robot spawn cell is available.')
        ids=[r['robot_id'] for r in c.execute("SELECT robot_id FROM robots WHERE robot_id LIKE 'R-%'")]
        number=max([int(v.split('-')[-1]) for v in ids if v.split('-')[-1].isdigit()]+[0])+1
        rid=f'R-{number:02d}'
        c.execute("INSERT INTO robots(robot_id,x,y,status) VALUES(?,?,?,'AVAILABLE')",(rid,*spawn))
        c.execute("INSERT INTO robot_runtime(robot_id,state,battery_pct,trail_json) VALUES(?,'IDLE',100,?)",(rid,json.dumps([spawn])))
        record_event(c,'robot_added',f'Robot {rid} added at {spawn}.',robot_id=rid)
    return rid


def set_robot_availability(robot_id, available):
    """Temporarily take an idle robot out of service or restore it."""
    robot_id = str(robot_id)
    with transaction() as c:
        row = c.execute("""SELECT r.status,rt.state,rt.current_job_id
            FROM robots r JOIN robot_runtime rt ON rt.robot_id=r.robot_id
            WHERE r.robot_id=?""", (robot_id,)).fetchone()
        if not row:
            raise ValueError('Robot not found.')
        if row['current_job_id'] is not None or row['state'] not in ('IDLE', 'OFFLINE'):
            raise ValueError('Only an idle robot without an assigned task can be taken offline or restored.')
        status = 'AVAILABLE' if available else 'OFFLINE'
        state = 'IDLE' if available else 'OFFLINE'
        c.execute('UPDATE robots SET status=? WHERE robot_id=?', (status, robot_id))
        c.execute('UPDATE robot_runtime SET state=?,updated_at=CURRENT_TIMESTAMP WHERE robot_id=?', (state, robot_id))
        label = 'returned to service' if available else 'marked unavailable for maintenance'
        record_event(c, 'robot_availability_changed', f'Robot {robot_id} {label}.', robot_id=robot_id,
                     details={'available': bool(available)})
    return status


def set_robot_battery(robot_id, battery_pct):
    """Set the battery on an idle robot for a controlled low-battery demo."""
    robot_id = str(robot_id)
    battery_pct = float(battery_pct)
    if not 0 <= battery_pct <= 100:
        raise ValueError('Battery percentage must be between 0 and 100.')
    with transaction() as c:
        row = c.execute("""SELECT r.status,rt.state,rt.current_job_id
            FROM robots r JOIN robot_runtime rt ON rt.robot_id=r.robot_id
            WHERE r.robot_id=?""", (robot_id,)).fetchone()
        if not row:
            raise ValueError('Robot not found.')
        if row['status'] != 'AVAILABLE' or row['state'] != 'IDLE' or row['current_job_id'] is not None:
            raise ValueError('Battery simulation is only available for an idle, available robot.')
        c.execute('UPDATE robot_runtime SET battery_pct=?,updated_at=CURRENT_TIMESTAMP WHERE robot_id=?',
                  (battery_pct, robot_id))
        record_event(c, 'robot_battery_test_set',
                     f'Robot {robot_id} battery set to {battery_pct:.0f}% for a controlled simulation.',
                     robot_id=robot_id, details={'battery_pct': battery_pct})
    return battery_pct


def reassign_unstarted_job(robot_id):
    """Take an assigned robot offline and safely move its pre-pick job.

    Reassignment is allowed only before any product has been deducted or
    picked. A replacement must be idle, available, within simulated carrying
    capacity, route-reachable, and have enough battery reserve. If no safe
    replacement exists, the transaction makes no state changes.
    """
    robot_id = str(robot_id)
    with transaction() as c:
        source = c.execute("""SELECT r.x,r.y,rt.current_job_id,rt.battery_pct,j.order_id,
            j.picking_task_id,j.stops_json,j.picked_count,j.pick_wait_ticks,j.phase
            FROM robots r JOIN robot_runtime rt ON rt.robot_id=r.robot_id
            LEFT JOIN simulation_jobs j ON j.id=rt.current_job_id
            WHERE r.robot_id=?""", (robot_id,)).fetchone()
        if not source:
            raise ValueError('Robot not found.')
        if source['current_job_id'] is None or source['phase'] not in ('PICKING',):
            raise ValueError('Choose a robot assigned to an active pre-pick task.')
        if int(source['picked_count']) != 0:
            raise ValueError('A task can only be reassigned before its first pick.')
        if int(source['pick_wait_ticks']) != 0:
            raise ValueError('A task cannot be reassigned after its pick operation has started.')
        if c.execute('SELECT 1 FROM order_items WHERE order_id=? AND deducted=1', (source['order_id'],)).fetchone():
            raise ValueError('This order already has deducted stock and cannot be reassigned.')

        lines = c.execute('''SELECT oi.quantity,i.x,i.y,i.quantity AS stock FROM order_items oi
            JOIN inventory i ON i.product_id=oi.product_id WHERE oi.order_id=?''',
            (source['order_id'],)).fetchall()
        load_units = sum(int(row['quantity']) for row in lines)
        stops_json = json.loads(source['stops_json'] or '[]')
        stops = [tuple((stop['x'], stop['y'])) for stop in stops_json if not stop.get('picked')]
        obstacles = _blocked(c)
        home = min(CHARGING_STATIONS, key=lambda p: abs(p[0]-PACKING[0])+abs(p[1]-PACKING[1]))
        return_path = astar(PACKING, home, obstacles)
        return_distance = path_length(return_path) if return_path else 0
        speed_row = c.execute('SELECT speed FROM simulation_state WHERE id=1').fetchone()
        speed = float(speed_row['speed']) if speed_row else 1.0
        options = []
        replacements = c.execute('''SELECT r.robot_id,r.x,r.y,rt.battery_pct,rt.busy_ticks,rt.idle_ticks
            FROM robots r JOIN robot_runtime rt ON rt.robot_id=r.robot_id
            WHERE r.robot_id<>? AND r.status='AVAILABLE' AND rt.state='IDLE'
              AND rt.current_job_id IS NULL ORDER BY r.robot_id''', (robot_id,)).fetchall()
        for replacement in replacements:
            if load_units > ROBOT_CARRYING_CAPACITY_UNITS:
                continue
            occupied = {(row['x'], row['y']) for row in c.execute(
                'SELECT x,y FROM robots WHERE robot_id NOT IN (?,?)', (robot_id, replacement['robot_id']))}
            occupied |= {(row['move_target_x'], row['move_target_y']) for row in c.execute(
                '''SELECT move_target_x,move_target_y FROM robot_runtime
                   WHERE robot_id NOT IN (?,?) AND move_target_x IS NOT NULL AND move_progress<1''',
                (robot_id, replacement['robot_id']))}
            route = optimise_stops((replacement['x'], replacement['y']), stops, PACKING,
                                   obstacles | occupied)
            if not route['path']:
                continue
            required = ((route['distance'] + return_distance) * MOVE_BATTERY_PER_CELL
                        + len(set(stops)) * PICK_BATTERY_PER_STOP + BATTERY_SAFETY_RESERVE)
            if float(replacement['battery_pct']) < required:
                continue
            workload = replacement['busy_ticks'] / max(1, replacement['busy_ticks'] + replacement['idle_ticks'])
            options.append((workload, route['distance'], -float(replacement['battery_pct']),
                            replacement['robot_id'], dict(replacement), route, required))
        if not options:
            raise ValueError('No idle robot has enough capacity, battery reserve, and a safe route to take this job.')

        _workload, _distance, _battery, _rid, replacement, route, required = min(options, key=lambda item:item[:4])
        by_cell = {(stop['x'], stop['y']): stop for stop in stops_json if not stop.get('picked')}
        ordered_stops = [by_cell[cell] for cell in route['order']]
        reordered_stops = ordered_stops + [stop for stop in stops_json if stop.get('picked')]
        job_id = int(source['current_job_id'])
        new_robot_id = replacement['robot_id']
        task_id = int(source['picking_task_id'])
        order_id = int(source['order_id'])
        estimated = route['distance'] / max(speed, 0.5) + len(ordered_stops) * 0.75 + 4

        c.execute('''UPDATE simulation_jobs SET robot_id=?,stops_json=?,route_json=?,route_index=0,
            start_distance=(SELECT total_distance FROM robots WHERE robot_id=?),baseline_distance=?,
            estimated_seconds=?,updated_at=CURRENT_TIMESTAMP WHERE id=?''',
            (new_robot_id, json.dumps(reordered_stops), json.dumps(route['path']), new_robot_id,
             route['baseline_distance'] or route['distance'], estimated, job_id))
        c.execute('UPDATE picking_tasks SET robot_id=?,updated_at=CURRENT_TIMESTAMP WHERE id=?',
                  (new_robot_id, task_id))
        c.execute('UPDATE orders SET robot_id=?,updated_at=CURRENT_TIMESTAMP WHERE id=?',
                  (new_robot_id, order_id))
        c.execute("UPDATE robots SET status='OFFLINE' WHERE robot_id=?", (robot_id,))
        c.execute('''UPDATE robot_runtime SET current_job_id=NULL,state='OFFLINE',destination_x=NULL,
            destination_y=NULL,route_json='[]',route_index=0,move_target_x=NULL,move_target_y=NULL,
            move_progress=0,eta_seconds=0,updated_at=CURRENT_TIMESTAMP WHERE robot_id=?''', (robot_id,))
        first_stop = tuple(route['order'][0]) if route['order'] else PACKING
        c.execute("UPDATE robots SET status='BUSY' WHERE robot_id=?", (new_robot_id,))
        c.execute('''UPDATE robot_runtime SET current_job_id=?,state='NAVIGATING',destination_x=?,
            destination_y=?,route_json=?,route_index=0,eta_seconds=?,updated_at=CURRENT_TIMESTAMP
            WHERE robot_id=?''',
            (job_id, first_stop[0], first_stop[1], json.dumps(route['path']), estimated, new_robot_id))
        record_event(c, 'robot_task_reassigned',
                     f'Order #{order_id} was reassigned from {robot_id} to {new_robot_id} before the first pick.',
                     order_id, new_robot_id, {'previous_robot_id': robot_id, 'new_robot_id': new_robot_id,
                     'route_distance': route['distance'], 'load_units': load_units,
                     'capacity_units': ROBOT_CARRYING_CAPACITY_UNITS, 'required_battery_pct': required,
                     'reason': 'pre-pick robot unavailable'})
    return {'order_id': order_id, 'previous_robot_id': robot_id, 'robot_id': new_robot_id,
            'route_distance': route['distance'], 'status': 'REASSIGNED'}


def simulate_product_unavailable(order_id):
    """Fail an unstarted picking job without deducting any order stock.

    This controlled fault is intentionally limited to a job before its first
    pick, so the scenario cannot create partially fulfilled stock deductions.
    """
    order_id = int(order_id)
    with transaction() as c:
        job = c.execute("""SELECT j.*,rt.robot_id AS runtime_robot
            FROM simulation_jobs j JOIN robot_runtime rt ON rt.current_job_id=j.id
            WHERE j.order_id=? AND j.phase='PICKING'""", (order_id,)).fetchone()
        if not job:
            raise ValueError('Choose an active order that is currently in its picking phase.')
        if job['picked_count'] != 0:
            raise ValueError('Product-unavailable simulation is only allowed before the first pick.')
        if c.execute('SELECT 1 FROM order_items WHERE order_id=? AND deducted=1', (order_id,)).fetchone():
            raise ValueError('This order already has deducted stock and cannot use the pre-pick failure scenario.')
        robot_id = job['runtime_robot']
        c.execute("UPDATE simulation_jobs SET phase='FAILED',completed_at=CURRENT_TIMESTAMP,updated_at=CURRENT_TIMESTAMP WHERE id=?", (job['id'],))
        c.execute("UPDATE picking_tasks SET status='FAILED',updated_at=CURRENT_TIMESTAMP WHERE id=?", (job['picking_task_id'],))
        c.execute("UPDATE orders SET status='FAILED',updated_at=CURRENT_TIMESTAMP WHERE id=?", (order_id,))
        c.execute("UPDATE order_runtime SET lifecycle='FAILED' WHERE order_id=?", (order_id,))
        c.execute("""UPDATE robot_runtime SET current_job_id=NULL,state='IDLE',destination_x=NULL,
            destination_y=NULL,route_json='[]',route_index=0,move_target_x=NULL,move_target_y=NULL,
            move_progress=0,eta_seconds=0,updated_at=CURRENT_TIMESTAMP WHERE robot_id=?""", (robot_id,))
        c.execute("UPDATE robots SET status='AVAILABLE' WHERE robot_id=?", (robot_id,))
        record_event(c, 'product_unavailable',
                     f'Order #{order_id} failed at the next pick: the product was unavailable; no stock was deducted.',
                     order_id, robot_id, {'picked_count': 0, 'stock_deducted': False})
    return {'order_id': order_id, 'robot_id': robot_id, 'status': 'FAILED', 'stock_deducted': False}

def create_random_order(seed=None):
    state=simulation_state(); seed=state['seed'] if seed is None else int(seed)
    rng=random.Random(seed)
    with connect() as c:
        rows=c.execute("""SELECT p.id,i.quantity-(SELECT COALESCE(SUM(oi.quantity),0) FROM order_items oi JOIN orders o ON o.id=oi.order_id WHERE oi.product_id=p.id AND oi.deducted=0 AND o.status IN('PENDING','PROCESSING','PICKING','PACKED')) available FROM products p JOIN inventory i ON i.product_id=p.id WHERE i.quantity>0 ORDER BY p.id""").fetchall()
    available=[(r['id'],r['available']) for r in rows if r['available']>0]
    if not available:raise ValueError('No unreserved inventory is available for a new order.')
    chosen=rng.sample(available,k=min(rng.randint(1,3),len(available)))
    items={pid:rng.randint(1,min(2,qty)) for pid,qty in chosen}
    return create_order('Auto-generated warehouse order',items,priority=rng.choice(['NORMAL','HIGH']))

def _order_stops(items,optimized_order):
    by_cell={}
    for item in items:
        cell=(item['x'],item['y'])
        entry=by_cell.setdefault(cell,{'x':cell[0],'y':cell[1],'picked':False,'products':[]})
        entry['products'].append({'product_id':item['product_id'],'name':item['name'],'quantity':item['quantity']})
    return [by_cell[p] for p in optimized_order]


def _charging_option(c,robot_id,position,blocked,occupied):
    """Return the nearest reachable unreserved single-capacity charger."""
    reserved={tuple((r['destination_x'],r['destination_y'])) for r in c.execute(
        """SELECT destination_x,destination_y FROM robot_runtime
           WHERE robot_id<>? AND destination_x IS NOT NULL
             AND state IN('RETURNING_TO_CHARGE','CHARGING')""",(robot_id,))}
    options=[]
    for station in CHARGING_STATIONS:
        if station in occupied or station in reserved:continue
        path=astar(position,station,blocked|occupied)
        if path:options.append((path_length(path),station,path))
    return min(options,key=lambda item:(item[0],item[1])) if options else None

def _queue_and_assign(c,tick,speed):
    pending=c.execute("""SELECT o.id,o.customer,COALESCE(rt.priority,'NORMAL') priority,COALESCE(rt.lifecycle,'PLACED') lifecycle
        FROM orders o LEFT JOIN order_runtime rt ON rt.order_id=o.id WHERE o.status='PENDING'
        ORDER BY CASE COALESCE(rt.priority,'NORMAL') WHEN 'URGENT' THEN 0 WHEN 'HIGH' THEN 1 WHEN 'NORMAL' THEN 2 ELSE 3 END,o.created_at,o.id""").fetchall()
    for order in pending:
        if order['lifecycle']=='PLACED':
            c.execute("UPDATE order_runtime SET lifecycle='VALIDATED' WHERE order_id=?",(order['id'],))
            record_event(c,'order_validated',f"Order #{order['id']} inventory validated.",order_id=order['id'])
        c.execute("UPDATE order_runtime SET lifecycle='QUEUED' WHERE order_id=? AND lifecycle='VALIDATED'",(order['id'],))
    robot_rows=c.execute("""SELECT r.robot_id,r.x,r.y,r.status,rt.state,rt.current_job_id,rt.battery_pct,
        rt.busy_ticks,rt.idle_ticks FROM robots r JOIN robot_runtime rt ON rt.robot_id=r.robot_id
        WHERE r.status='AVAILABLE' AND rt.state='IDLE' AND rt.current_job_id IS NULL ORDER BY r.robot_id""").fetchall()
    blocked=_blocked(c);robot_inputs=[];task_inputs=[];line_by_order={};order_by_id={};candidate_routes={}
    for source in robot_rows:
        robot=dict(source);rid=robot['robot_id']
        robot['position']=(robot['x'],robot['y']);robot['available']=True
        robot['workload']=robot['busy_ticks']/max(1,robot['busy_ticks']+robot['idle_ticks'])
        robot_inputs.append(robot)
    for order in pending:
        if c.execute('SELECT 1 FROM simulation_jobs WHERE order_id=?',(order['id'],)).fetchone():continue
        lines=[dict(r) for r in c.execute('SELECT oi.product_id,oi.quantity,p.name,i.x,i.y,i.quantity stock FROM order_items oi JOIN products p ON p.id=oi.product_id JOIN inventory i ON i.product_id=p.id WHERE oi.order_id=?',(order['id'],))]
        if not lines or any(i['stock']<i['quantity'] for i in lines):continue
        order_id=order['id'];line_by_order[order_id]=lines;order_by_id[order_id]=dict(order)
        task_inputs.append({'task_id':order_id,'priority':order['priority'],'load_units':sum(int(i['quantity']) for i in lines)})
        stops=[(i['x'],i['y']) for i in lines]
        home=min(CHARGING_STATIONS,key=lambda p:abs(p[0]-PACKING[0])+abs(p[1]-PACKING[1]))
        charge_route=astar(PACKING,home,blocked)
        return_distance=path_length(charge_route) if charge_route else 0
        for robot in robot_rows:
            rid=robot['robot_id']
            occupied={(r['x'],r['y']) for r in c.execute('SELECT x,y FROM robots WHERE robot_id<>?',(rid,))}
            occupied|={(r['move_target_x'],r['move_target_y']) for r in c.execute('SELECT move_target_x,move_target_y FROM robot_runtime WHERE robot_id<>? AND move_target_x IS NOT NULL AND move_progress<1',(rid,))}
            route=optimise_stops((robot['x'],robot['y']),stops,PACKING,blocked|occupied)
            if not route['path']:continue
            required=(route['distance']+return_distance)*MOVE_BATTERY_PER_CELL+len(set(stops))*PICK_BATTERY_PER_STOP+BATTERY_SAFETY_RESERVE
            candidate_routes[(rid,order_id)]={'route':route,'distance':route['distance'],'required_battery':required}
    allocation=allocate_tasks(robot_inputs,task_inputs,candidate_routes,capacity_units=ROBOT_CARRYING_CAPACITY_UNITS)
    for assignment in allocation['assignments']:
        robot=next(r for r in robot_rows if r['robot_id']==assignment['robot_id'])
        order=order_by_id[assignment['task_id']];lines=line_by_order[assignment['task_id']]
        route=assignment['route']
        stops=_order_stops(lines,route['order'])
        task_id=c.execute("INSERT INTO picking_tasks(order_id,robot_id,status,current_stop) VALUES(?,?,'ASSIGNED',0)",(order['id'],robot['robot_id'])).lastrowid
        estimated=route['distance']/max(speed,0.5)+len(stops)*0.75+4
        job_id=c.execute("""INSERT INTO simulation_jobs(order_id,picking_task_id,robot_id,phase,stops_json,route_json,route_index,start_distance,baseline_distance,created_tick,estimated_seconds)
            VALUES(?,?,?,'PICKING',?,?,?,?,?,?,?)""",(order['id'],task_id,robot['robot_id'],json.dumps(stops),json.dumps(route['path']),0,c.execute('SELECT total_distance FROM robots WHERE robot_id=?',(robot['robot_id'],)).fetchone()[0],route['baseline_distance'] or route['distance'],tick,estimated)).lastrowid
        c.execute("UPDATE orders SET status='PROCESSING',robot_id=?,updated_at=CURRENT_TIMESTAMP WHERE id=?",(robot['robot_id'],order['id']))
        c.execute("UPDATE order_runtime SET lifecycle='PICKING' WHERE order_id=?",(order['id'],))
        c.execute("UPDATE robots SET status='BUSY' WHERE robot_id=?",(robot['robot_id'],))
        c.execute("UPDATE robot_runtime SET state='NAVIGATING',current_job_id=?,destination_x=?,destination_y=?,eta_seconds=?,updated_at=CURRENT_TIMESTAMP WHERE robot_id=?",(job_id,stops[0]['x'],stops[0]['y'],estimated,robot['robot_id']))
        record_event(c,'robot_assigned',f"Robot {robot['robot_id']} assigned to order #{order['id']}.",order_id=order['id'],robot_id=robot['robot_id'],details={'task_id':task_id,'priority':order['priority'],'route_distance':route['distance'],'battery_pct':robot['battery_pct'],'load_units':assignment['load_units'],'capacity_units':assignment['capacity_units'],'workload_ratio':assignment['workload_before'],'decision':'priority-first assignment among available robots, subject to load capacity, battery reserve, workload balance, and collision-free A* route'})
        record_event(c,'robot_navigation_started',f"Robot {robot['robot_id']} started navigating to the first pick.",order_id=order['id'],robot_id=robot['robot_id'])
    # Idle robots that could not take any pending order still use the established
    # charging workflow when battery is the blocking constraint.
    assigned_ids={row['robot_id'] for row in allocation['assignments']}
    for robot in robot_rows:
        if robot['robot_id'] in assigned_ids:continue
        occupied=_current_positions(c,robot['robot_id'])
        insufficient_for_task=any(
            rid==robot['robot_id'] and candidate['required_battery']>robot['battery_pct']
            for (rid,_task_id),candidate in candidate_routes.items())
        if robot['battery_pct']>LOW_BATTERY and not insufficient_for_task:continue
        charging=_charging_option(c,robot['robot_id'],(robot['x'],robot['y']),blocked,occupied)
        if charging:
            _distance,charger,path=charging
            if tuple((robot['x'],robot['y']))==charger:
                c.execute("UPDATE robot_runtime SET state='CHARGING',destination_x=?,destination_y=? WHERE robot_id=?",(*charger,robot['robot_id']))
            else:
                c.execute("UPDATE robot_runtime SET state='RETURNING_TO_CHARGE',destination_x=?,destination_y=?,route_json=?,route_index=0 WHERE robot_id=?",(*charger,json.dumps(path),robot['robot_id']))
                c.execute("UPDATE robots SET status='BUSY' WHERE robot_id=?",(robot['robot_id'],))
            record_event(c,'robot_battery_low',f"Robot {robot['robot_id']} is charging before accepting another order.",robot_id=robot['robot_id'],details={'battery_pct':robot['battery_pct']})

def _current_positions(c,robot_id):
    result={(r['x'],r['y']) for r in c.execute('SELECT x,y FROM robots WHERE robot_id<>?',(robot_id,))}
    result|={(r['move_target_x'],r['move_target_y']) for r in c.execute('SELECT move_target_x,move_target_y FROM robot_runtime WHERE robot_id<>? AND move_target_x IS NOT NULL AND move_progress<1',(robot_id,))}
    return result

def _replan(c,robot,rt,job,obstacles,occupied):
    start=(robot['x'],robot['y']);phase=job['phase'] if job else rt['state']
    blocked=set(obstacles)|set(occupied);blocked.discard(start)
    if job and phase in ('PICKING','TO_PACKING'):
        stops=[]
        if phase=='PICKING':stops=[(s['x'],s['y']) for s in json.loads(job['stops_json']) if not s['picked']]
        result=optimise_stops(start,stops,PACKING,blocked)
        newpath=result['path'];order=result['order']
        if newpath:
            if phase=='PICKING':
                locations={ (s['x'],s['y']):s for s in json.loads(job['stops_json']) if not s['picked']}
                ordered=[locations[p] for p in order]
                c.execute('UPDATE simulation_jobs SET stops_json=?,route_json=?,route_index=0,updated_at=CURRENT_TIMESTAMP WHERE id=?',(json.dumps(ordered+ [s for s in json.loads(job['stops_json']) if s['picked']]),json.dumps(newpath),job['id']))
            else:c.execute('UPDATE simulation_jobs SET route_json=?,route_index=0,updated_at=CURRENT_TIMESTAMP WHERE id=?',(json.dumps(newpath),job['id']))
            destination=PACKING if phase=='TO_PACKING' or not order else order[0]
            c.execute('UPDATE robot_runtime SET destination_x=?,destination_y=?,state=\'NAVIGATING\' WHERE robot_id=?',(*destination,robot['robot_id']))
            return newpath
    else:
        goal=(robot['destination_x'],robot['destination_y']) if not job else (PACKING if phase=='TO_PACKING' else DISPATCH if phase=='TO_DISPATCH' else (robot['destination_x'],robot['destination_y']))
        newpath=astar(start,goal,blocked)
        if newpath:
            if job:c.execute('UPDATE simulation_jobs SET route_json=?,route_index=0,updated_at=CURRENT_TIMESTAMP WHERE id=?',(json.dumps(newpath),job['id']))
            else:c.execute('UPDATE robot_runtime SET route_json=?,route_index=0,state=\'RETURNING_TO_CHARGE\' WHERE robot_id=?',(json.dumps(newpath),robot['robot_id']))
            return newpath
    return None

def _event_wait(c,rt,robot_id,job,reason):
    if rt['state']!='WAITING':
        c.execute("UPDATE robot_runtime SET state='WAITING',updated_at=CURRENT_TIMESTAMP WHERE robot_id=?",(robot_id,))
        position=c.execute('SELECT x,y FROM robots WHERE robot_id=?',(robot_id,)).fetchone()
        details={'reason':reason}
        if position:details['cell']=(position['x'],position['y'])
        record_event(c,'robot_waiting',f'Robot {robot_id} is waiting for a clear, collision-free route.',order_id=job['order_id'] if job else None,robot_id=robot_id,details=details)

def _begin_return(c,robot,rt,job,obstacles):
    target=min(CHARGING_STATIONS,key=lambda p:abs(robot['x']-p[0])+abs(robot['y']-p[1]))
    path=astar((robot['x'],robot['y']),target,obstacles|_current_positions(c,robot['robot_id']))
    if not path:
        # Dispatch is already complete. Keep the robot available only after it
        # can safely leave; a temporary blocked aisle is retried on a later tick.
        path=[]
    c.execute("UPDATE simulation_jobs SET phase='RETURNING',route_json=?,route_index=0,updated_at=CURRENT_TIMESTAMP WHERE id=?",(json.dumps(path),job['id']))
    c.execute('UPDATE robot_runtime SET destination_x=?,destination_y=?,state=\'RETURNING\',eta_seconds=? WHERE robot_id=?',(target[0],target[1],path_length(path)/max(simulation_state()['speed'],0.5),robot['robot_id']))

def _finish_at_dispatch(c,robot,rt,job):
    order_id=job['order_id'];robot_id=robot['robot_id']
    c.execute("UPDATE orders SET status='COMPLETED',completed_at=CURRENT_TIMESTAMP,updated_at=CURRENT_TIMESTAMP,robot_id=?,route_distance=?,fulfilment_seconds=? WHERE id=?",(robot_id,job['distance_travelled'],max(job['elapsed_seconds'],0.25),order_id))
    c.execute("UPDATE order_runtime SET lifecycle='DISPATCHED' WHERE order_id=?",(order_id,))
    c.execute("UPDATE picking_tasks SET status='DISPATCHED',updated_at=CURRENT_TIMESTAMP WHERE id=?",(job['picking_task_id'],))
    c.execute('INSERT OR IGNORE INTO fulfilment_metrics(order_id,robot_id,distance,elapsed_seconds,pick_count,completed) VALUES(?,?,?,?,?,1)',(order_id,robot_id,job['distance_travelled'],max(job['elapsed_seconds'],0.25),job['picked_count']))
    c.execute('INSERT INTO simulation_runs(order_id,mode,distance,movements,seconds,completed) VALUES(?,?,?,?,?,1)',(order_id,'AUTONOMOUS',job['distance_travelled'],round(job['distance_travelled']),max(job['elapsed_seconds'],0.25)))
    c.execute("UPDATE robot_runtime SET current_job_id=?,state='RETURNING' WHERE robot_id=?",(job['id'],robot_id))
    record_event(c,'order_dispatched',f'Order #{order_id} reached the dispatch zone.',order_id,robot_id,{'distance':job['distance_travelled'],'picks':job['picked_count']})
    _begin_return(c,robot,rt,job,_blocked(c))

def _finish_job(c,robot,job):
    robot_id=robot['robot_id'];order_id=job['order_id']
    c.execute("UPDATE simulation_jobs SET phase='COMPLETED',completed_at=CURRENT_TIMESTAMP,updated_at=CURRENT_TIMESTAMP WHERE id=?",(job['id'],))
    c.execute("UPDATE picking_tasks SET status='COMPLETED',updated_at=CURRENT_TIMESTAMP WHERE id=?",(job['picking_task_id'],))
    c.execute("UPDATE order_runtime SET lifecycle='COMPLETED' WHERE order_id=?",(order_id,))
    c.execute("UPDATE robots SET status='AVAILABLE' WHERE robot_id=?",(robot_id,))
    c.execute("UPDATE robot_runtime SET current_job_id=NULL,state='IDLE',destination_x=NULL,destination_y=NULL,route_json='[]',route_index=0,move_target_x=NULL,move_target_y=NULL,move_progress=0,eta_seconds=0,updated_at=CURRENT_TIMESTAMP WHERE robot_id=?",(robot_id,))
    record_event(c,'robot_returned_to_base',f'Robot {robot_id} returned to base after order #{order_id}.',order_id,robot_id)
    record_event(c,'order_completed',f'Order #{order_id} completed and robot returned to base.',order_id,robot_id)

def _arrive(c,robot,rt,job,position,obstacles):
    robot_id=robot['robot_id']
    if job is None:
        dest=(rt['destination_x'],rt['destination_y'])
        if position==dest:
            c.execute("UPDATE robot_runtime SET state='CHARGING',route_json='[]',route_index=0,updated_at=CURRENT_TIMESTAMP WHERE robot_id=?",(robot_id,))
            record_event(c,'robot_charging',f'Robot {robot_id} reached a charging station.',robot_id=robot_id)
        return
    if job['phase']=='PICKING':
        stops=json.loads(job['stops_json'])
        if all(s['picked'] for s in stops):
            path=astar(position,PACKING,obstacles)
            c.execute("UPDATE simulation_jobs SET phase='TO_PACKING',route_json=?,route_index=0,updated_at=CURRENT_TIMESTAMP WHERE id=?",(json.dumps(path or []),job['id']))
            c.execute("UPDATE robot_runtime SET destination_x=?,destination_y=?,state='NAVIGATING' WHERE robot_id=?",(*PACKING,robot_id))
            job=dict(job);job['phase']='TO_PACKING'
    if job['phase']=='TO_PACKING' and position==PACKING:
        c.execute("UPDATE orders SET status='PACKED',updated_at=CURRENT_TIMESTAMP WHERE id=?",(job['order_id'],))
        c.execute("UPDATE order_runtime SET lifecycle='PACKING' WHERE order_id=?",(job['order_id'],))
        c.execute("UPDATE picking_tasks SET status='PACKED',updated_at=CURRENT_TIMESTAMP WHERE id=?",(job['picking_task_id'],))
        path=astar(PACKING,DISPATCH,obstacles)
        c.execute("UPDATE simulation_jobs SET phase='TO_DISPATCH',route_json=?,route_index=0,updated_at=CURRENT_TIMESTAMP WHERE id=?",(json.dumps(path or [PACKING]),job['id']))
        c.execute("UPDATE robot_runtime SET destination_x=?,destination_y=?,state='NAVIGATING' WHERE robot_id=?",(*DISPATCH,robot_id))
        record_event(c,'packing_station_reached',f'Robot {robot_id} reached packing for order #{job["order_id"]}.',job['order_id'],robot_id)
    elif job['phase']=='TO_DISPATCH' and position==DISPATCH:
        _finish_at_dispatch(c,robot,rt,job)
    elif job['phase']=='RETURNING' and position==(rt['destination_x'],rt['destination_y']):
        _finish_job(c,robot,job)

def _pick_if_here(c,robot,rt,job,position):
    if job['phase']!='PICKING':return False
    stops=json.loads(job['stops_json']);indices=[i for i,s in enumerate(stops) if not s['picked'] and (s['x'],s['y'])==position]
    if not indices:
        if all(s['picked'] for s in stops):
            path=astar(position,PACKING,_blocked(c))
            c.execute("UPDATE simulation_jobs SET phase='TO_PACKING',route_json=?,route_index=0,updated_at=CURRENT_TIMESTAMP WHERE id=?",(json.dumps(path or []),job['id']))
            c.execute("UPDATE robot_runtime SET destination_x=?,destination_y=?,state='NAVIGATING' WHERE robot_id=?",(*PACKING,robot['robot_id']))
        return False
    if job['pick_wait_ticks']<2:
        if job['pick_wait_ticks']==0:
            record_event(c,'product_pick_started',f"Robot {robot['robot_id']} started picking at {position}.",job['order_id'],robot['robot_id'])
        c.execute("UPDATE simulation_jobs SET pick_wait_ticks=pick_wait_ticks+1,updated_at=CURRENT_TIMESTAMP WHERE id=?",(job['id'],))
        c.execute("UPDATE robot_runtime SET state='PICKING',busy_ticks=busy_ticks+1,updated_at=CURRENT_TIMESTAMP WHERE robot_id=?",(robot['robot_id'],))
        return True
    for index in indices:
        stop=stops[index]
        for product in stop['products']:
            line=c.execute('SELECT id,deducted FROM order_items WHERE order_id=? AND product_id=?',(job['order_id'],product['product_id'])).fetchone()
            if not line or line['deducted']:continue
            cur=c.execute('UPDATE inventory SET quantity=quantity-?,updated_at=CURRENT_TIMESTAMP WHERE product_id=? AND quantity>=?',(product['quantity'],product['product_id'],product['quantity']))
            if cur.rowcount!=1:raise ValueError('Inventory changed before pickup; the simulation tick was rolled back.')
            c.execute('UPDATE order_items SET deducted=1 WHERE id=? AND deducted=0',(line['id'],))
            c.execute('UPDATE robots SET completed_picks=completed_picks+? WHERE robot_id=?',(product['quantity'],robot['robot_id']))
            c.execute('UPDATE simulation_jobs SET picked_count=picked_count+? WHERE id=?',(product['quantity'],job['id']))
            record_event(c,'product_picked',f"Robot {robot['robot_id']} picked {product['quantity']} × {product['name']}.",job['order_id'],robot['robot_id'],{'product_id':product['product_id'],'quantity':product['quantity']})
        c.execute('UPDATE robot_runtime SET battery_pct=MAX(0,battery_pct-?) WHERE robot_id=?',(PICK_BATTERY_PER_STOP,robot['robot_id']))
        stops[index]['picked']=True
    c.execute("UPDATE simulation_jobs SET stops_json=?,pick_wait_ticks=0,updated_at=CURRENT_TIMESTAMP WHERE id=?",(json.dumps(stops),job['id']))
    c.execute("UPDATE picking_tasks SET current_stop=(SELECT COUNT(*) FROM json_each((SELECT stops_json FROM simulation_jobs WHERE id=?)) WHERE json_extract(value,'$.picked')=1),status='PICKING',updated_at=CURRENT_TIMESTAMP WHERE id=?",(job['id'],job['picking_task_id']))
    c.execute("UPDATE robot_runtime SET state='NAVIGATING' WHERE robot_id=?",(robot['robot_id'],))
    return True

def _advance_aux_route(c,robot,rt,speed,blocked,occupied):
    path=json.loads(rt['route_json'] or '[]');index=rt['route_index']
    if not path:
        goal=(rt['destination_x'],rt['destination_y']);path=astar((robot['x'],robot['y']),goal,blocked|occupied) or []
        if not path:_event_wait(c,rt,robot['robot_id'],None,'no charging path');return
        c.execute('UPDATE robot_runtime SET route_json=?,route_index=0 WHERE robot_id=?',(json.dumps(path),robot['robot_id']));index=0
    if index>=len(path)-1:
        _arrive(c,robot,rt,None,(robot['x'],robot['y']),blocked);return
    target=tuple(path[index+1])
    if target in blocked|occupied:
        nextpath=astar((robot['x'],robot['y']),(rt['destination_x'],rt['destination_y']),blocked|occupied)
        if not nextpath:_event_wait(c,rt,robot['robot_id'],None,'charging route blocked');return
        c.execute("UPDATE robot_runtime SET route_json=?,route_index=0,state='RETURNING_TO_CHARGE' WHERE robot_id=?",(json.dumps(nextpath),robot['robot_id']))
        return
    _advance_motion(c,robot,rt,None,target,speed,index)

def _advance_motion(c,robot,rt,job,target,speed,index):
    robot_id=robot['robot_id'];progress=min(1.0,float(rt['move_progress'])+SIM_STEP_SECONDS*speed)
    if rt['move_target_x'] is None:
        progress=min(1.0,SIM_STEP_SECONDS*speed)
    battery=max(0.0,float(rt['battery_pct'])-(MOVE_BATTERY_PER_CELL*SIM_STEP_SECONDS*speed))
    eta=max(0.0,float(rt['eta_seconds'])-SIM_STEP_SECONDS*speed)
    if progress<1:
        c.execute('UPDATE robot_runtime SET move_target_x=?,move_target_y=?,move_progress=?,battery_pct=?,eta_seconds=?,state=?,busy_ticks=busy_ticks+1,updated_at=CURRENT_TIMESTAMP WHERE robot_id=?',(*target,progress,battery,eta,'RETURNING' if (job and job['phase']=='RETURNING') or (not job and rt['state']=='RETURNING_TO_CHARGE') else 'NAVIGATING',robot_id))
        if job:c.execute('UPDATE simulation_jobs SET elapsed_seconds=elapsed_seconds+?,distance_travelled=distance_travelled,updated_at=CURRENT_TIMESTAMP WHERE id=?',(SIM_STEP_SECONDS*speed,job['id']))
        return
    trail=json.loads(rt['trail_json'] or '[]');trail.append(target);trail=trail[-40:]
    c.execute('UPDATE robots SET x=?,y=?,total_distance=total_distance+1 WHERE robot_id=?',(*target,robot_id))
    c.execute('UPDATE robot_runtime SET move_target_x=NULL,move_target_y=NULL,move_progress=0,battery_pct=?,eta_seconds=?,distance_moved=distance_moved+1,trail_json=?,route_index=route_index+1,state=?,updated_at=CURRENT_TIMESTAMP WHERE robot_id=?',(battery,eta,json.dumps(trail),'RETURNING' if (job and job['phase']=='RETURNING') or (not job and rt['state']=='RETURNING_TO_CHARGE') else 'NAVIGATING',robot_id))
    if job:
        c.execute('UPDATE simulation_jobs SET route_index=route_index+1,elapsed_seconds=elapsed_seconds+?,distance_travelled=distance_travelled+?,updated_at=CURRENT_TIMESTAMP WHERE id=?',(SIM_STEP_SECONDS*speed,1 if job['phase']!='RETURNING' else 0,job['id']))
    record_event(c,'robot_moved',f'Robot {robot_id} moved to {target}.',job['order_id'] if job else None,robot_id,{'x':target[0],'y':target[1],'phase':job['phase'] if job else rt['state']})

def _advance_robot(c,robot_id,speed,tick):
    robot=c.execute('SELECT * FROM robots WHERE robot_id=?',(robot_id,)).fetchone()
    rt=c.execute('SELECT * FROM robot_runtime WHERE robot_id=?',(robot_id,)).fetchone()
    if not robot or not rt:return
    blocked=_blocked(c);occupied=_current_positions(c,robot_id)
    if rt['state']=='CHARGING':
        battery=min(100.0,rt['battery_pct']+6.0)
        if battery>=CHARGE_TARGET:
            c.execute("UPDATE robot_runtime SET battery_pct=?,state='IDLE',idle_ticks=idle_ticks+1,updated_at=CURRENT_TIMESTAMP WHERE robot_id=?",(battery,robot_id))
            c.execute("UPDATE robots SET status='AVAILABLE' WHERE robot_id=?",(robot_id,))
            record_event(c,'robot_charge_complete',f'Robot {robot_id} charged to {battery:.0f}%.',robot_id=robot_id)
        else:c.execute('UPDATE robot_runtime SET battery_pct=?,updated_at=CURRENT_TIMESTAMP WHERE robot_id=?',(battery,robot_id))
        return
    if rt['current_job_id'] is None:
        if rt['state']=='RETURNING_TO_CHARGE':
            _advance_aux_route(c,robot,rt,speed,blocked,occupied);return
        if rt['state'] in ('IDLE','WAITING'):
            if rt['battery_pct']<=LOW_BATTERY:
                charging=_charging_option(c,robot_id,(robot['x'],robot['y']),blocked,occupied)
                if charging:
                    _distance,charger,path=charging
                    if (robot['x'],robot['y'])==charger:
                        c.execute("UPDATE robot_runtime SET state='CHARGING',destination_x=?,destination_y=? WHERE robot_id=?",(*charger,robot_id))
                    else:
                        c.execute("UPDATE robots SET status='BUSY' WHERE robot_id=?",(robot_id,))
                        c.execute("UPDATE robot_runtime SET state='RETURNING_TO_CHARGE',destination_x=?,destination_y=?,route_json=?,route_index=0,eta_seconds=? WHERE robot_id=?",(*charger,json.dumps(path),path_length(path)/max(speed,0.5),robot_id))
                    record_event(c,'robot_battery_low',f'Robot {robot_id} battery is low; heading to charge.',robot_id=robot_id,details={'battery_pct':rt['battery_pct']})
                    return
                queued=c.execute("SELECT 1 FROM activity_log WHERE event_type='robot_charge_queued' AND robot_id=? AND created_at>=datetime('now','-2 seconds') LIMIT 1",(robot_id,)).fetchone()
                if not queued:record_event(c,'robot_charge_queued',f'Robot {robot_id} is waiting for an available charging station.',robot_id=robot_id,details={'battery_pct':rt['battery_pct'],'reason':'all chargers occupied or unreachable'})
                c.execute("UPDATE robot_runtime SET state='WAITING' WHERE robot_id=?",(robot_id,));return
            c.execute("UPDATE robot_runtime SET state='IDLE',idle_ticks=idle_ticks+1,updated_at=CURRENT_TIMESTAMP WHERE robot_id=?",(robot_id,))
        return
    job=c.execute('SELECT * FROM simulation_jobs WHERE id=?',(rt['current_job_id'],)).fetchone()
    if not job or job['phase'] in ('COMPLETED','FAILED'):
        c.execute("UPDATE robot_runtime SET current_job_id=NULL,state='IDLE' WHERE robot_id=?",(robot_id,));return
    position=(robot['x'],robot['y'])
    if job['phase']=='RETURNING' and position==(rt['destination_x'],rt['destination_y']):
        _finish_job(c,robot,job);return
    if job['phase']=='TO_PACKING' and position==PACKING:
        _arrive(c,robot,rt,job,position,blocked);return
    if job['phase']=='TO_DISPATCH' and position==DISPATCH:
        _finish_at_dispatch(c,robot,rt,job);return
    if job['phase']=='PICKING' and _pick_if_here(c,robot,rt,job,position):return
    job=c.execute('SELECT * FROM simulation_jobs WHERE id=?',(job['id'],)).fetchone()
    path=json.loads(job['route_json']);index=job['route_index']
    if index>=len(path)-1:
        if job['phase']=='PICKING' and all(s['picked'] for s in json.loads(job['stops_json'])):
            next_path=astar(position,PACKING,blocked)
            if next_path:
                c.execute("UPDATE simulation_jobs SET phase='TO_PACKING',route_json=?,route_index=0 WHERE id=?",(json.dumps(next_path),job['id']))
                c.execute("UPDATE robot_runtime SET destination_x=?,destination_y=?,state='NAVIGATING' WHERE robot_id=?",(*PACKING,robot_id))
            else:_event_wait(c,rt,robot_id,job,'packing route blocked')
            return
        goal={'TO_PACKING':PACKING,'TO_DISPATCH':DISPATCH,'RETURNING':(rt['destination_x'],rt['destination_y'])}.get(job['phase'])
        if goal and position!=goal:
            next_path=astar(position,goal,blocked|occupied)
            if next_path:
                c.execute('UPDATE simulation_jobs SET route_json=?,route_index=0 WHERE id=?',(json.dumps(next_path),job['id']))
                return
            _event_wait(c,rt,robot_id,job,'destination route blocked');return
        _arrive(c,robot,rt,job,position,blocked);return
    target=tuple(path[index+1])
    if target in blocked or target in occupied:
        newpath=_replan(c,robot,rt,job,blocked,occupied)
        if newpath:
            record_event(c,'route_recalculated',f'Robot {robot_id} recalculated its route around a blocked or occupied cell.',job['order_id'],robot_id,{'from':position,'to':target})
        else:_event_wait(c,rt,robot_id,job,'obstacle or robot in next cell')
        return
    if rt['state']=='WAITING':record_event(c,'robot_navigation_resumed',f'Robot {robot_id} resumed movement.',job['order_id'],robot_id)
    _advance_motion(c,robot,rt,job,target,speed,index)

_last_tick_at=0.0

def tick_simulation(min_interval=0.0):
    """Advance one animation pulse. No work is assigned while stopped or paused."""
    global _last_tick_at
    now=time.monotonic()
    if min_interval and now-_last_tick_at < float(min_interval):
        return simulation_state()
    _last_tick_at=now
    with transaction() as c:
        state=c.execute('SELECT * FROM simulation_state WHERE id=1').fetchone()
        if not state or state['status']!='RUNNING':return dict(state) if state else {'status':'STOPPED','tick':0,'speed':1.0}
        tick=state['tick']+1;speed=state['speed']
        c.execute('UPDATE simulation_state SET tick=?,updated_at=CURRENT_TIMESTAMP WHERE id=1',(tick,))
        _queue_and_assign(c,tick,speed)
        robot_ids=[r['robot_id'] for r in c.execute('SELECT robot_id FROM robots ORDER BY robot_id')]
        if tick%2:robot_ids.reverse()
        for rid in robot_ids:_advance_robot(c,rid,speed,tick)
    return simulation_state()

def robot_snapshots():
    with connect() as c:
        rows=c.execute("""SELECT r.robot_id,r.x,r.y,r.status,r.total_distance,r.completed_picks,rt.state,rt.battery_pct,rt.current_job_id,rt.destination_x,rt.destination_y,rt.move_target_x,rt.move_target_y,rt.move_progress,rt.trail_json,rt.route_json AS runtime_route_json,rt.route_index AS runtime_route_index,rt.eta_seconds,rt.idle_ticks,rt.busy_ticks,j.order_id,j.phase,j.picked_count AS job_picked_count,j.route_json AS job_route_json,j.route_index AS job_route_index
            FROM robots r JOIN robot_runtime rt ON rt.robot_id=r.robot_id LEFT JOIN simulation_jobs j ON j.id=rt.current_job_id ORDER BY r.robot_id""").fetchall()
    out=[]
    for row in rows:
        d=dict(row);x,y=float(d['x']),float(d['y'])
        if d['move_target_x'] is not None:
            p=d['move_progress'];x+=(d['move_target_x']-x)*p;y+=(d['move_target_y']-y)*p
        d['display_x']=x;d['display_y']=y;d['trail']=json.loads(d.pop('trail_json') or '[]')
        raw_path=d.pop('job_route_json',None)
        if raw_path is None:raw_path=d.get('runtime_route_json') or '[]'
        try:planned_path=json.loads(raw_path or '[]')
        except (TypeError,json.JSONDecodeError):planned_path=[]
        route_index=int(d.pop('job_route_index',0) or 0) if d.get('current_job_id') is not None else int(d.get('runtime_route_index',0) or 0)
        d['planned_path']=[tuple(cell) for cell in planned_path[max(0,route_index):]]
        d['utilization_pct']=100*d['busy_ticks']/max(1,d['busy_ticks']+d['idle_ticks'])
        out.append(d)
    return out

def order_board(limit=50):
    with connect() as c:
        return [dict(r) for r in c.execute("""SELECT o.id,o.customer,o.status,o.created_at,o.robot_id,rt.priority,rt.lifecycle,COUNT(oi.id) item_count,COALESCE(j.phase,'') simulation_phase,COALESCE(j.picked_count,0) picked_count,COALESCE(j.pick_wait_ticks,0) pick_wait_ticks,COALESCE(j.estimated_seconds,0) estimated_seconds
            FROM orders o LEFT JOIN order_runtime rt ON rt.order_id=o.id LEFT JOIN order_items oi ON oi.order_id=o.id LEFT JOIN simulation_jobs j ON j.order_id=o.id GROUP BY o.id ORDER BY o.id DESC LIMIT ?""",(max(1,min(int(limit),200)),))]

def live_metrics():
    with connect() as c:
        scalar=lambda q:c.execute(q).fetchone()[0]
        active=scalar("SELECT COUNT(*) FROM robot_runtime WHERE state IN('NAVIGATING','PICKING','WAITING','RETURNING','RETURNING_TO_CHARGE')")
        return {'orders_received':scalar('SELECT COUNT(*) FROM orders'),'orders_completed':scalar("SELECT COUNT(*) FROM orders WHERE status='COMPLETED'"),'orders_pending':scalar("SELECT COUNT(*) FROM orders WHERE status IN('PENDING','PROCESSING','PICKING','PACKED')"),'active_robots':active,'products_picked':scalar('SELECT COALESCE(SUM(completed_picks),0) FROM robots'),'inventory_units':scalar('SELECT COALESCE(SUM(quantity),0) FROM inventory'),'detections':scalar('SELECT COUNT(*) FROM detection_history'),'throughput':scalar("SELECT COUNT(*) FROM orders WHERE status='COMPLETED' AND date(completed_at)=date('now')"),'route_distance':scalar('SELECT COALESCE(SUM(total_distance),0) FROM robots'),'avg_fulfilment_seconds':scalar('SELECT COALESCE(AVG(elapsed_seconds),0) FROM fulfilment_metrics WHERE completed=1')}

