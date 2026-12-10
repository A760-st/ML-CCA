from robotics.coordinated_routes import detect_route_conflicts, plan_coordinated_routes, _space_time_path, _reserve_path
from robotics.route_optimizer import optimise_stops


def _robots():
    return [
        {'robot_id':'R-01','position':(1,1),'available':True},
        {'robot_id':'R-02','position':(1,12),'available':True},
    ]


def test_multiple_robots_receive_distinct_coordinated_destinations():
    result=plan_coordinated_routes(_robots(),[
        {'id':'p1','cell':(4,2)}, {'id':'p2','cell':(12,4)},
    ])
    assert len(result['routes'])==2
    assert {r['robot_id'] for r in result['routes']}=={'R-01','R-02'}
    assigned=[destination for route in result['routes'] for destination in route['assigned_destinations']]
    assert sorted(assigned)==['p1','p2']
    assert all(r['path'] and r['distance']>0 for r in result['routes'])


def test_individual_paths_are_valid_and_avoid_blocked_cells():
    blocked={(3,1)}
    result=plan_coordinated_routes(_robots(),[{'id':'p1','cell':(4,2)}],blocked)
    route=next(r for r in result['routes'] if r['assigned_destinations'])
    assert route['path'][0]==route['position']
    assert route['path'][-1]==route['destination']
    assert blocked.isdisjoint(route['path'])
    assert route['distance']==len(route['path'])-1


def test_shared_cell_reservations_are_reported():
    conflicts=detect_route_conflicts([
        {'robot_id':'R-01','path':[(1,1),(2,1),(3,1)]},
        {'robot_id':'R-02','path':[(3,2),(3,1)]},
    ])
    assert any(c['type']=='shared_cell_reservation' and c['cell']==(3,1) for c in conflicts)


def test_head_on_swap_is_reported():
    conflicts=detect_route_conflicts([
        {'robot_id':'R-01','path':[(1,1),(2,1)]},
        {'robot_id':'R-02','path':[(2,1),(1,1)]},
    ])
    assert any(c['type']=='head_on_swap' for c in conflicts)


def test_dynamic_obstacle_replans_route():
    start=(1,1);destination=(4,1);obstacle={(2,1)}
    result=plan_coordinated_routes([{'robot_id':'R-01','position':start}],
                                   [{'id':'p','cell':destination}],obstacle)
    route=result['routes'][0]
    assert route['path'] and obstacle.isdisjoint(route['path'])
    assert route['path'][-1]==destination


def test_unreachable_destination_is_reported():
    start=(1,1);destination=(2,1)
    # Surround the destination with four blocked neighbours.
    blocked={(1,1),(3,1),(2,0),(2,2)}
    result=plan_coordinated_routes([{'robot_id':'R-01','position':start}],
                                   [{'id':'isolated','cell':destination}],blocked)
    assert result['unreachable']==[{'destination_id':'isolated','cell':destination,
                                    'reason':'No available robot has a feasible path and sufficient battery reserve.'}]


def test_low_battery_robot_is_not_assigned_unsafe_preview():
    robot={'robot_id':'R-01','position':(1,1),'available':True,'battery_pct':1}
    result=plan_coordinated_routes([robot],[{'id':'p','cell':(12,10)}])
    assert not result['assignments']
    assert result['unreachable'][0]['destination_id']=='p'


def test_space_time_planner_uses_safe_wait_for_reserved_cell():
    path=_space_time_path((1,1),(2,1),0,set(),{((2,1),1):'R-02'},{},'R-01')
    assert path==[(1,1),(1,1),(2,1)]


def test_space_time_planner_prevents_reserved_head_on_edge_swap():
    path=_space_time_path((1,1),(2,1),0,set(),{}, {(1,(2,1),(1,1)):'R-02'},'R-01')
    assert path and path!=[(1,1),(2,1)]


def test_completed_route_keeps_its_destination_reserved():
    cells={};edges={}
    _reserve_path('R-01',[(1,1),(2,1)],0,cells,edges)
    assert cells[((2,1),1)]=='R-01'
    assert cells[((2,1),100)]=='R-01'


def test_bounded_replanning_reports_blocked_deadlock(monkeypatch):
    import robotics.coordinated_routes as planner
    monkeypatch.setattr(planner,'_space_time_path',lambda *args,**kwargs:None)
    result=planner.plan_coordinated_routes([{'robot_id':'R-01','position':(1,1)}],
        [{'id':'p','cell':(4,2)}],max_replans=2)
    route=result['routes'][0]
    assert route['status']=='BLOCKED'
    assert route['planning_attempts']<=2
    assert result['conflicts'][0]['type']=='reservation_deadlock'


def test_existing_single_robot_optimizer_interface_is_unchanged():
    result=optimise_stops((1,1),[(4,2)],(18,12),set())
    assert result['path'][0]==(1,1)
    assert result['path'][-1]==(18,12)
    assert result['distance']==len(result['path'])-1
