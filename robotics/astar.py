import heapq
from robotics.warehouse_map import valid

def astar(start,goal,blocked=None,rows=14,cols=20):
    start=tuple(start);goal=tuple(goal); blocked=set(blocked or [])
    def ok(p):return 0<=p[0]<cols and 0<=p[1]<rows and p not in blocked
    if not ok(start) or not ok(goal):return None
    if start==goal:return [start]
    h=lambda p:abs(p[0]-goal[0])+abs(p[1]-goal[1])
    q=[(h(start),0,start)];came={};cost={start:0};seen=set()
    while q:
        _,g,p=heapq.heappop(q)
        if p in seen:continue
        seen.add(p)
        if p==goal:
            path=[p]
            while p in came:p=came[p];path.append(p)
            return path[::-1]
        for n in ((p[0]+1,p[1]),(p[0]-1,p[1]),(p[0],p[1]+1),(p[0],p[1]-1)):
            ng=g+1
            if ok(n) and ng<cost.get(n,float('inf')):
                cost[n]=ng;came[n]=p;heapq.heappush(q,(ng+h(n),ng,n))
    return None

def path_length(path):return max(0,len(path)-1) if path else 0
