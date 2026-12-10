"""Deterministic, non-mutating route and small-fleet simulation experiments."""
from __future__ import annotations
import json,random
from backend.activity_service import record_event
from backend.database import connect,transaction
from backend.inventory_service import list_products
from robotics.route_comparison import compare_routes
from robotics.coordinated_routes import plan_coordinated_routes
from robotics.warehouse_map import STARTS,PACKING,OBSTACLES

def run_reproducible_experiment(seed=42,scenario_count=12,products=None,blocked=None):
    seed=int(seed);scenario_count=max(1,min(100,int(scenario_count)))
    products=list(products if products is not None else list_products())
    if len(products)<2:raise ValueError('At least two stored products are required for route experiments.')
    candidates=[{'id':p['id'],'name':p['name'],'x':p['x'],'y':p['y']} for p in products]
    rng=random.Random(seed);blocked=set(OBSTACLES if blocked is None else blocked)
    start=STARTS['R-01'];scenarios=[];aggregates={}
    for i in range(scenario_count):
        n=min(rng.randint(2,min(4,len(candidates))),len(candidates))
        selected=sorted(rng.sample(candidates,n),key=lambda p:p['id'])
        comparison=compare_routes(start,[(p['x'],p['y']) for p in selected],PACKING,blocked)
        fleet=[{'robot_id':rid,'position':position,'available':True,'battery_pct':100,'priority':'NORMAL'} for rid,position in STARTS.items()]
        coordinated=plan_coordinated_routes(fleet,[{'id':p['id'],'cell':(p['x'],p['y'])} for p in selected],blocked)
        planned=[r for r in coordinated['routes'] if r.get('path')]
        coordinated_summary={'feasible_destinations':len(coordinated['assignments']),'requested_destinations':len(selected),
            'robots_used':sum(bool(r['assigned_destinations']) and r.get('path') is not None for r in coordinated['routes']),
            'total_distance':sum(r['distance'] or 0 for r in planned),
            'estimated_makespan_seconds':max((r['distance']+len(r['assigned_destinations'])*0.75 for r in planned),default=None),
            'wait_steps':sum(r.get('wait_steps',0) for r in planned),'reroutes':sum(r.get('replans',0) for r in planned),
            'conflicts':len(coordinated['conflicts']),'unreachable':len(coordinated['unreachable'])}
        scenarios.append({'scenario':i+1,'seed':seed,'product_ids':[p['id'] for p in selected],
            'products':[p['name'] for p in selected],'routes':{k:{key:v for key,v in d.items() if key!='path'} for k,d in comparison['strategies'].items()},
            'coordinated_preview':coordinated_summary})
    strategies=list(scenarios[0]['routes'])
    for name in strategies:
        values=[s['routes'][name] for s in scenarios]
        distances=[v['distance'] for v in values if v['distance'] is not None]
        times=[v['estimated_seconds']+v['picking_locations']*0.75 for v in values if v['distance'] is not None]
        # Deterministic two-robot FIFO assignment makes idle time comparable.
        availability=[0.0,0.0]
        for duration in times:
            index=min(range(len(availability)),key=lambda j:(availability[j],j))
            availability[index]+=duration
        end=max(availability,default=0.0);busy=sum(availability)
        aggregates[name]={'completed_orders':len(distances),'total_orders':scenario_count,
            'mean_distance':sum(distances)/len(distances) if distances else None,
            'mean_fulfilment_seconds':sum(times)/len(times) if times else None,
            'robot_idle_seconds':max(0.0,len(availability)*end-busy),
            'mean_turns':sum(v['turns'] for v in values if v['turns'] is not None)/len(distances) if distances else None,
            'mean_obstacles_avoided':sum(v['obstacles_avoided'] or 0 for v in values if v['distance'] is not None)/len(distances) if distances else None}
    baseline=aggregates.get('Sequential A*',{}).get('mean_distance')
    for value in aggregates.values():
        value['route_efficiency_pct']=None if not baseline else 100*(baseline-value['mean_distance'])/baseline
    fleet_values=[s['coordinated_preview'] for s in scenarios]
    aggregates['Coordinated multi-robot preview']={
        'completed_destinations':sum(v['feasible_destinations'] for v in fleet_values),
        'requested_destinations':sum(v['requested_destinations'] for v in fleet_values),
        'mean_total_distance':sum(v['total_distance'] for v in fleet_values)/len(fleet_values),
        'mean_estimated_makespan_seconds':sum(v['estimated_makespan_seconds'] or 0 for v in fleet_values)/len(fleet_values),
        'mean_robots_used':sum(v['robots_used'] for v in fleet_values)/len(fleet_values),
        'total_wait_steps':sum(v['wait_steps'] for v in fleet_values),
        'total_route_replans':sum(v['reroutes'] for v in fleet_values),
        'total_conflicts':sum(v['conflicts'] for v in fleet_values),
        'unreachable_destinations':sum(v['unreachable'] for v in fleet_values),
        'comparison_note':'Separate multi-robot preview metrics; no improvement percentage is inferred against the single-robot route metrics.'}
    return {'seed':seed,'scenario_count':scenario_count,'scenarios':scenarios,'summary':aggregates,
        'layout':'current warehouse map and obstacles','robot_count':len(STARTS),'time_basis':'simulated seconds at 1 grid cell/second plus 0.75 seconds per pick location'}

def save_experiment(result):
    with transaction() as c:
        cur=c.execute('INSERT INTO experiment_results(seed,scenario_count,scenarios_json,results_json) VALUES(?,?,?,?)',
            (result['seed'],result['scenario_count'],json.dumps(result['scenarios'],sort_keys=True),json.dumps(result['summary'],sort_keys=True)))
        record_event(c,'experiment_completed',f"Route experiment #{cur.lastrowid} completed with seed {result['seed']} across {result['scenario_count']} scenarios.",details={'experiment_id':cur.lastrowid,'seed':result['seed'],'scenario_count':result['scenario_count']})
        result['experiment_id']=cur.lastrowid
    return result

def list_experiments(limit=20):
    with connect() as c:return [dict(r) for r in c.execute('SELECT * FROM experiment_results ORDER BY id DESC LIMIT ?',(max(1,min(int(limit),100)),))]
