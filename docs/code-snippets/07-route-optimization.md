# 7. Nearest-neighbour multi-stop route optimization

**Source:** [`robotics/route_optimizer.py`](../../robotics/route_optimizer.py), function `optimise_stops` (lines 3–23).

```python
def optimise_stops(start,stops,finish,blocked=None):
    remaining=list(dict.fromkeys(tuple(s) for s in stops)); current=tuple(start); order=[]; path=[current]
    while remaining:
        choices=[]
        for s in remaining:
            p=astar(current,s,blocked)
            if p:choices.append((path_length(p),s,p))
        if not choices:return {'order':order,'path':None,'distance':float('inf'),'baseline_distance':None}
        _,s,p=min(choices,key=lambda x:(x[0],x[1]));order.append(s);path.extend(p[1:]);remaining.remove(s);current=s
    p=astar(current,finish,blocked)
    if not p:return {'order':order,'path':None,'distance':float('inf'),'baseline_distance':None}
    path.extend(p[1:]); distance=path_length(path)
    # Baseline uses caller's natural input sequence.
    base=[tuple(start)];cur=tuple(start)
    for stop in stops:
        leg=astar(cur,stop,blocked)
        if not leg:return {'order':order,'path':path,'distance':distance,'baseline_distance':None}
        base.extend(leg[1:]);cur=tuple(stop)
    leg=astar(cur,finish,blocked)
    if leg:base.extend(leg[1:])
    return {'order':order,'path':path,'distance':distance,'baseline_distance':path_length(base)}
```

**Role:** Repeatedly select the reachable stop with the lowest A* leg distance, then route to the finish cell. It reports a sequential baseline using the original order. This is a nearest-neighbour heuristic, not a global optimum guarantee.
