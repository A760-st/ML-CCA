"""Fair route comparisons for identical stops, obstacles, start, and finish."""
from __future__ import annotations
from itertools import permutations
from robotics.astar import astar,path_length
from robotics.route_optimizer import optimise_stops

def _join_legs(start,stops,finish,blocked):
    path=[tuple(start)];cur=tuple(start)
    for stop in stops:
        leg=astar(cur,stop,blocked)
        if not leg:return None
        path.extend(leg[1:]);cur=tuple(stop)
    leg=astar(cur,finish,blocked)
    if not leg:return None
    path.extend(leg[1:]);return path

def _turns(path):
    directions=[]
    for a,b in zip(path,path[1:]):
        d=(b[0]-a[0],b[1]-a[1])
        if not directions or d!=directions[-1]:directions.append(d)
    return max(0,len(directions)-1)

def _naive_blocked(start,stops,finish,blocked):
    """Count blocked cells on a deterministic x-then-y direct corridor."""
    path=[];cur=tuple(start)
    for goal in [*stops,finish]:
        x,y=cur
        while x!=goal[0]:x+=1 if goal[0]>x else -1;path.append((x,y))
        while y!=goal[1]:y+=1 if goal[1]>y else -1;path.append((x,y))
        cur=tuple(goal)
    return len(set(path)&set(blocked))

def compare_routes(start,stops,finish,blocked=None,max_exact_stops=6):
    start=tuple(start);finish=tuple(finish);stops=[tuple(p) for p in stops]
    blocked=set(blocked or [])
    if len(set(stops))!=len(stops):stops=list(dict.fromkeys(stops))
    sequential=_join_legs(start,stops,finish,blocked)
    nearest=optimise_stops(start,stops,finish,blocked)
    exact_order=None;exact_path=None
    if len(stops)<=max_exact_stops:
        options=[]
        for order in permutations(stops):
            p=_join_legs(start,order,finish,blocked)
            if p:options.append((path_length(p),tuple(order),p))
        if options:
            _,exact_order,exact_path=min(options,key=lambda row:(row[0],row[1]))
            exact_order=list(exact_order)
    strategies={}
    for name,path,order in (
        ('Sequential A*',sequential,stops),
        ('Nearest neighbour + A*',nearest['path'],nearest['order']),
        ('Exact A* stop-order search',exact_path,exact_order)):
        strategies[name]={
            'path':path,'order':order,'distance':path_length(path) if path else None,
            'turns':_turns(path) if path else None,
            'estimated_seconds':float(path_length(path)) if path else None,
            'obstacles_avoided':_naive_blocked(start,order or stops,finish,blocked) if path else None,
            'picking_locations':len(order or []) if path else 0,
        }
    base=strategies['Sequential A*']['distance']
    for value in strategies.values():
        value['route_efficiency_pct']=None if not base or value['distance'] is None else max(0.0,100.0*(base-value['distance'])/base)
    return {'strategies':strategies,'exact_available':len(stops)<=max_exact_stops,'stops':stops,'start':start,'finish':finish}
