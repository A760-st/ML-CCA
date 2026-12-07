ROWS=14; COLS=20
PACKING=(18,12); STARTS={'R-01':(1,1),'R-02':(1,12)}
DISPATCH=(19,12)
PICKING_STATIONS=((2,6),(2,12))
CHARGING_STATIONS=((1,0),(1,13))
ENTRANCES=((0,0),(0,13))
SHELVES=[(x,y) for y in range(2,11,2) for x in (4,8,12,16)]
OBSTACLES={(6,5),(6,6),(10,8),(14,4),(14,5),(3,9),(17,8)}
def valid(p,blocked=None):
    x,y=p; return 0<=x<COLS and 0<=y<ROWS and p not in (OBSTACLES|set(blocked or []))
