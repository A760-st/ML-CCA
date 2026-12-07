class Robot:
    def __init__(self,robot_id,position):self.robot_id=robot_id;self.position=tuple(position);self.target=None;self.status='AVAILABLE';self.route=[];self.distance=0;self.picks=0
    def assign(self,route):
        if self.status!='AVAILABLE':raise ValueError('Robot is already assigned.')
        self.route=list(route);self.target=self.route[-1] if self.route else self.position;self.status='MOVING'
    def step(self):
        if not self.route:return False
        next_pos=self.route.pop(0);self.distance+=1;self.position=tuple(next_pos)
        if not self.route:self.status='AVAILABLE';self.target=None
        return True
