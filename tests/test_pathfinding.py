from robotics.astar import astar,path_length
def test_start_equals_goal():assert astar((1,1),(1,1))==[(1,1)]
def test_route_avoids_blocked():
 p=astar((0,0),(2,0),{(1,0)},rows=4,cols=4);assert p and (1,0) not in p and path_length(p)==4
