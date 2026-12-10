"""Lightweight coordinated route planning for the existing warehouse map.

This planner is a route preview: it assigns distinct product locations to
available robots and reserves cells by timestep. Live order movement continues
to use the digital twin's transactional occupancy and collision checks.
"""
from __future__ import annotations

import heapq
from itertools import count

from robotics.astar import astar, path_length
from robotics.route_optimizer import optimise_stops
from robotics.warehouse_map import CHARGING_STATIONS

MAX_ROUTE_REPLANS=3
SPACE_TIME_HORIZON=240
ENERGY_PER_CELL=0.7
ENERGY_PER_PICK_STOP=0.3
BATTERY_SAFETY_RESERVE=10.0
_MOVES=((1,0),(-1,0),(0,1),(0,-1),(0,0))


def _movement_conflicts(path_a, path_b):
    """Return timestep conflicts for two paths, extending arrival by waiting."""
    conflicts=[]
    horizon=max(len(path_a),len(path_b))
    for tick in range(1,horizon):
        prev_a=path_a[min(tick-1,len(path_a)-1)];next_a=path_a[min(tick,len(path_a)-1)]
        prev_b=path_b[min(tick-1,len(path_b)-1)];next_b=path_b[min(tick,len(path_b)-1)]
        if next_a==next_b:
            conflicts.append({'type':'shared_cell_reservation','tick':tick,'cell':next_a})
        if prev_a==next_b and prev_b==next_a and prev_a!=prev_b:
            conflicts.append({'type':'head_on_swap','tick':tick,'cells':[prev_a,prev_b]})
    return conflicts


def detect_route_conflicts(routes):
    """Compare all route pairs for timestep cell conflicts and head-on swaps."""
    conflicts=[]
    for index,left in enumerate(routes):
        if not left.get('path'):continue
        for right in routes[index+1:]:
            if not right.get('path'):continue
            conflicts.extend({**c,'robot_ids':[left['robot_id'],right['robot_id']]}
                             for c in _movement_conflicts(left['path'],right['path']))
    return conflicts


def _plan_stops(start, stops, finish, blocked):
    """Reuse nearest-neighbour A* with a fallback to direct A* for no-pick trips."""
    if stops:
        return optimise_stops(start,stops,finish,blocked)
    path=astar(start,finish,blocked)
    return {'path':path,'order':[],'distance':path_length(path) if path else float('inf'),
            'baseline_distance':path_length(path) if path else None}


def _space_time_path(start, goal, start_tick, blocked, cell_reservations,
                     edge_reservations, owner, *, horizon=SPACE_TIME_HORIZON):
    """Cooperative A* over (cell,tick), including a one-tick safe wait action."""
    start=tuple(start);goal=tuple(goal);blocked=set(blocked)
    if start in blocked or goal in blocked:return None
    serial=count();queue=[(abs(start[0]-goal[0])+abs(start[1]-goal[1]),0,next(serial),(start,start_tick))]
    cost={(start,start_tick):0};parent={};goal_state=None
    while queue:
        _f,g,_order,state=heapq.heappop(queue);cell,tick=state
        if g!=cost.get(state):continue
        if cell==goal:goal_state=state;break
        if tick-start_tick>=horizon:continue
        for dx,dy in _MOVES:
            nxt=(cell[0]+dx,cell[1]+dy);nt=tick+1
            if nxt in blocked:continue
            if cell_reservations.get((nxt,nt)) not in (None,owner):continue
            if edge_reservations.get((nt,nxt,cell)) not in (None,owner):continue
            new_state=(nxt,nt);new_cost=g+1
            if new_cost>=cost.get(new_state,float('inf')):continue
            cost[new_state]=new_cost;parent[new_state]=state
            heuristic=abs(nxt[0]-goal[0])+abs(nxt[1]-goal[1])
            heapq.heappush(queue,(new_cost+heuristic,new_cost,next(serial),new_state))
    if goal_state is None:return None
    path=[];state=goal_state
    while True:
        path.append(state[0])
        if state==(start,start_tick):break
        state=parent[state]
    return path[::-1]


def _reserve_path(robot_id, path, start_tick, cells, edges):
    for offset,cell in enumerate(path):
        tick=start_tick+offset;cells[(cell,tick)]=robot_id
        if offset:edges[(tick,path[offset-1],cell)]=robot_id
    # A completed preview robot remains stopped on its destination. Reserve
    # that cell for the rest of the planning horizon to prevent later routes
    # from planning through a robot that has already arrived.
    if path:
        final_tick=start_tick+len(path)-1
        for tick in range(final_tick+1,start_tick+SPACE_TIME_HORIZON+1):
            cells[(path[-1],tick)]=robot_id


def _cooperative_route(robot, stops, destination, blocked, cells, edges,
                       *, max_replans=MAX_ROUTE_REPLANS):
    """Try a bounded set of stop orders and build time-reserved legs."""
    if not stops:
        orders=[[]]
    else:
        nearest=optimise_stops(robot['position'],stops,destination,blocked)
        nearest_order=nearest['order'] if nearest['path'] else []
        orders=[nearest_order,list(stops),list(reversed(stops))]
    seen=set();attempts=0
    for order in orders:
        key=tuple(order)
        if key in seen:continue
        seen.add(key)
        if attempts>=max(1,int(max_replans)):break
        attempts+=1;path=[robot['position']];tick=0;current=robot['position'];ok=True
        for waypoint in [*order,destination]:
            leg=_space_time_path(current,waypoint,tick,blocked,cells,edges,robot['robot_id'])
            if leg is None:ok=False;break
            path.extend(leg[1:]);tick+=len(leg)-1;current=waypoint
        if ok:return {'path':path,'order':order,'replans':attempts-1,'planning_attempts':attempts}
    return {'path':None,'order':[],'replans':max(0,attempts-1),'planning_attempts':attempts}


def plan_coordinated_routes(robots, destinations, blocked=None, *, finish=None,
                            max_replans=MAX_ROUTE_REPLANS,
                            energy_per_cell=ENERGY_PER_CELL,
                            battery_reserve=BATTERY_SAFETY_RESERVE):
    """Greedily allocate unique destinations to robots and report conflicts.

    ``robots`` entries contain ``robot_id``, ``position`` and optional
    ``available``/``status`` keys. Destinations are mapping-like items with
    ``id`` and ``cell``. Each candidate is priced by A* distance, then assigned
    to the currently cheapest feasible robot/destination pair. After allocation
    each robot receives an A* nearest-neighbour tour and its cell-time
    reservations are checked against already accepted routes. Conflicting
    candidates are replanned with those reservations blocked. No database state
    is changed; callers can inspect the preview before using the digital twin.
    """
    blocked=set(blocked or [])
    finish=tuple(finish) if finish is not None else None
    available=[]
    excluded=[]
    for robot in robots:
        item=dict(robot);item['position']=tuple(item['position'])
        if item.get('available',item.get('status','AVAILABLE')=='AVAILABLE'):
            available.append(item)
        else:excluded.append({'robot_id':item['robot_id'],'reason':'Robot is unavailable.'})
    priority_rank={'URGENT':0,'HIGH':1,'NORMAL':2,'LOW':3}
    available.sort(key=lambda r:(priority_rank.get(str(r.get('priority','NORMAL')).upper(),2),
                                 -float(r.get('battery_pct',100)),r['robot_id']))
    remaining={str(d['id']):dict(d,cell=tuple(d['cell'])) for d in destinations}
    assignments={r['robot_id']:[] for r in available}
    energy_by_robot={r['robot_id']:0.0 for r in available}
    allocation_events=[]
    # Greedy minimum-cost allocation, spreading the first tasks across idle
    # robots before assigning a second task to a robot already carrying work.
    while remaining and available:
        candidates=[]
        for robot in available:
            current=assignments[robot['robot_id']][-1]['cell'] if assignments[robot['robot_id']] else robot['position']
            for destination in remaining.values():
                leg=astar(current,destination['cell'],blocked)
                if leg:
                    charger_legs=[astar(destination['cell'],station,blocked) for station in CHARGING_STATIONS]
                    return_distance=min((path_length(p) for p in charger_legs if p),default=0)
                    required=(energy_by_robot[robot['robot_id']]+path_length(leg)+return_distance)*float(energy_per_cell)+(len(assignments[robot['robot_id']])+1)*ENERGY_PER_PICK_STOP+float(battery_reserve)
                    if required<=float(robot.get('battery_pct',100)):
                        candidates.append((len(assignments[robot['robot_id']]),path_length(leg),robot['robot_id'],destination['id'],destination,required))
        if not candidates:break
        _load,cost,rid,did,dest,required=min(candidates,key=lambda row:(row[0],row[1],row[2],str(row[3])))
        assignments[rid].append(dest);remaining.pop(str(did))
        energy_by_robot[rid]+=cost
        allocation_events.append({'robot_id':rid,'destination_id':did,'cell':dest['cell'],'estimated_leg_distance':cost,'battery_estimate_pct':required})

    routes=[];conflicts=[];reservations={};edge_reservations={}
    for robot in available:
        rid=robot['robot_id'];stops=[d['cell'] for d in assignments[rid]]
        target=finish if finish is not None else (stops[-1] if stops else robot['position'])
        other_start_cells={r['position'] for r in available if r['robot_id']!=rid}
        route=_cooperative_route(robot,stops,target,blocked|other_start_cells,reservations,
                                 edge_reservations,max_replans=max_replans)
        if not route['path']:
            conflicts.append({'type':'reservation_deadlock','robot_ids':[rid],
                              'classification':'bounded_replan_exhausted',
                              'recovery':'Robot remains at its current safe cell; recalculate after routes or obstacles change.'})
            routes.append({'robot_id':rid,'status':'BLOCKED','position':robot['position'],
                           'destination':target,'assigned_destinations':[d['id'] for d in assignments[rid]],
                           'path':None,'distance':None,'conflicts':[],
                           'planning_attempts':route['planning_attempts'],'replans':route['replans'],
                           'wait_steps':0,'priority':robot.get('priority','NORMAL')})
            continue
        path=list(route['path']);found=[]
        for other in routes:
            if other['path']:
                found.extend({**c,'robot_ids':[other['robot_id'],rid]}
                             for c in _movement_conflicts(path,other['path']))
        if found:conflicts.extend(found)
        _reserve_path(rid,path,0,reservations,edge_reservations)
        status='PLANNED'
        routes.append({'robot_id':rid,'status':status,'position':robot['position'],
                       'destination':target,'assigned_destinations':[d['id'] for d in assignments[rid]],
                       'stop_order':route['order'],'path':path,
                       'distance':sum(a!=b for a,b in zip(path,path[1:])),
                       'conflicts':found,'planning_attempts':route['planning_attempts'],
                       'replans':route['replans'],'wait_steps':sum(a==b for a,b in zip(path,path[1:])),
                       'priority':robot.get('priority','NORMAL')})
    unreachable=[{'destination_id':d['id'],'cell':d['cell'],'reason':'No available robot has a feasible path and sufficient battery reserve.'}
                 for d in remaining.values()]
    conflicts.extend(c for c in detect_route_conflicts(routes) if c not in conflicts)
    return {'routes':routes,'conflicts':conflicts,'unreachable':unreachable,
            'assignments':allocation_events,'excluded_robots':excluded,
            'reservations':[{'cell':cell,'tick':tick,'robot_id':rid} for (cell,tick),rid in sorted(reservations.items(),key=lambda row:(row[0][1],row[0][0]))]}
