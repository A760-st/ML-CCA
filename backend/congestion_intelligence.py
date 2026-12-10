"""Readiness and lightweight features from genuine digital-twin events.

No congestion classifier is trained until the app has explicit labelled outcomes.
"""
from __future__ import annotations

import json
from backend.database import connect
from robotics.simulation_service import robot_snapshots
from robotics.warehouse_map import COLS, ROWS


def congestion_data_snapshot():
    """Summarize live density and historical logged traffic events by map quadrant."""
    robots=robot_snapshots();regions={}
    for robot in robots:
        x,y=int(robot['x']),int(robot['y']);region=f"Q{1+(y>=ROWS/2)*2+(x>=COLS/2)}"
        item=regions.setdefault(region,{'region':region,'active_robot_count':0,'waiting_events':0,'reroute_events':0,'blocked_cells':set()})
        if robot['state'] in ('NAVIGATING','PICKING','WAITING','RETURNING','RETURNING_TO_CHARGE'):item['active_robot_count']+=1
    with connect() as c:
        rows=c.execute("""SELECT event_type,details_json,created_at FROM activity_log
            WHERE event_type IN('robot_waiting','route_recalculated','obstacle_added') ORDER BY id""").fetchall()
    totals={'robot_waiting':0,'route_recalculated':0,'obstacle_added':0}
    for row in rows:
        kind=row['event_type'];totals[kind]+=1
        try:details=json.loads(row['details_json'] or '{}')
        except (TypeError,json.JSONDecodeError):details={}
        cell=details.get('from') or details.get('cell')
        if cell is None and 'x' in details and 'y' in details:cell=(details['x'],details['y'])
        if isinstance(cell,(list,tuple)) and len(cell)==2:
            x,y=int(cell[0]),int(cell[1]);region=f"Q{1+(y>=ROWS/2)*2+(x>=COLS/2)}"
            item=regions.setdefault(region,{'region':region,'active_robot_count':0,'waiting_events':0,'reroute_events':0,'blocked_cells':set()})
            if kind=='robot_waiting':item['waiting_events']+=1
            if kind=='route_recalculated':item['reroute_events']+=1
            if kind=='obstacle_added':item['blocked_cells'].add(tuple(cell))
    for item in regions.values():item['blocked_cells']=len(item['blocked_cells'])
    labeled=0
    return {'regions':sorted(regions.values(),key=lambda r:r['region']),'event_totals':totals,
            'observations':sum(totals.values()),'labeled_outcomes':labeled,'model_trained':False,
            'status':'data limited','message':'No verified future-congestion outcome labels are recorded. Features are observable, but model training and prediction quality cannot be claimed yet.'}
