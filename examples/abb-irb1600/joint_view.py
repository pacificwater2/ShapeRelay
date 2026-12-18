"""On-robot selection, close-ups and section controls. All phase information comes from Simulation.q."""
from installed import *
from transmission import RATIOS,states,wrist
SHAFT=('shaft','tip','belts')
from functools import lru_cache
BG='#11171e'; SURF='#273441'; WHITE='#f1f5f9'; FADE='#a1b3c7'
TEAL='#4ce0c7'; AMBER='#ffbf57'
cad=json.loads((D/'cad/bodies.json').read_text('utf8'))
@lru_cache(maxsize=24)
def triangles(k):
    with np.load(D/'cad/bodies.npz') as data:
        return data[k+'v'][data[k+'t']].astype(np.float32)
def ray_joint(m,x,y,frames):
    # Intersect actual CAD triangles in their local link frames, nearest hit wins.
    origin=C.T@m[3,:3]*1000
    ray=C.T@(np.array([(x-532)*36/1064/55,(453-y)*36/1064/55,-1.])@m[:3,:3])
    near=np.inf
    selected=0
    for d in cad:
        k,host=d['id'],d['parent']
        p,r=(ROOT,Rz(-90)) if host=='Bench' else frames[host]
        o=r.T@(origin-p);v=r.T@ray
        half=np.array(d['size'])/2+.01
        inv=1/np.where(abs(v)<1e-10,1e-10,v)
        a=(d['center']-half-o)*inv;b=(d['center']+half-o)*inv
        if max(0,np.minimum(a,b).max())>min(near,np.maximum(a,b).min()):continue
        tris=triangles(k)
        for offset in range(0,len(tris),48000):
            u,t,w=tris[offset:offset+48000].transpose(1,0,2)
            e=t-u;f=w-u
            cross=np.cross(v,f);s=o-u;h=np.cross(s,e)
            dot=lambda x,y:np.einsum('ij,ij->i',x,y)
            det=dot(e,cross);det[abs(det)<1e-10]=np.nan
            a=dot(s,cross)/det;b=(h@v)/det;dist=dot(f,h)/det
            hits=dist[(a>=0)&(b>=0)&(a+b<=1)&(dist>0)&(dist<near)]
            if hits.size:
                near=hits.min();local=o+v*near
                j=max(1,int(k[1]))
                if j==1 and local[2]>360 and k!='P001':j=2
                elif j==2 and local[2]>355:j=3
                elif j==3 and local[0]>165:j=4
                elif j==4 and local[0]>229:j=5
                selected=j
    return selected

def focus(j,frames,mode,spread):
    p,r,scale=frame(j,frames)
    f=size_factor(j)
    if mode in SHAFT:
        origin,basis=frames['J3']
        scale=1
        axis,distance={'shaft':(335,1.72),'tip':(550,.62),'belts':(107,.62)}[mode]
        p=origin+basis[:,0]*axis
        local=Z
        if mode=='tip':back=frames['J4'][1]@np.array([.28,.32,1.])
        else:back=basis@np.array([.89 if mode=='belts' else .26,.51,1.])
    elif mode=='gear':
        local=point(j)*(.69 if j<5 else .5)+[0,0,25*f+8 if j<5 else 20]
        back=r@np.array([.25,.34,-1 if j==1 else 1])
        distance=(.43*f if j<5 else .27)
    elif mode=='bearing':
        local=np.array([0.,0.,-16*f])
        back=r@np.array([1,.25,.68])
        distance=(.13+spread*.16)*f
    else:
        local=np.array([-spacing(j)*.32,0.,-37*f])
        if mode=='spread':local[2]-=spread*170*f
        # View from the open side of the input shaft, relative to its carrier.
        vec=viewvec[j]
        back=r@np.array(vec)
        distance=(1.05 if mode=='open' else .94)*f
        if mode=='spread':distance+=1.34*f*spread
    back=back/np.linalg.norm(back)
    az=math.degrees(math.atan2(back[0],-back[1]))
    el=math.degrees(math.asin(back[2]))
    up=np.cross(back,np.array([math.cos(math.radians(az)),math.sin(math.radians(az)),0]))
    return C@(p+r@local*scale)/1000-up*distance*scale*.024,az,el,distance*scale

class JointView:
    selected=0
    rigmode='section'
    closeup=False
    spread=.58
    free=False
    lens=1.
    def choose_drive(self,j,mode='section',closeup=True):
        if mode in SHAFT and j<4:mode='section'
        if not self.xray_chosen:self.xray=True
        if not self.selected:self.restore_panel=self.panel
        self.drag=None;self.selected=j
        if not self.sim.pulse:self.axis=j-1
        self.closeup=closeup
        self.free=False;self.lens=1.
        self.rigmode=mode
        self.panel=bool(self.sim.fault)
        self.dirty=True
        self.view='内部' if closeup else '全景'
        if not closeup:
            self.cam('全景')
            self.az=135
            self.el=22
            self.dist=4.65
    def close_drive(self):
        self.drag=None;self.selected=0
        if not self.xray_chosen:self.xray=False
        self.panel=self.restore_panel or bool(self.sim.fault)
        self.cam('全景')
    def follow_drive(self,frames):
        self.center,a,e,d=focus(self.selected,frames,self.rigmode,self.spread)
        if not self.free:self.az,self.el=a,e
        self.dist=d*self.lens
    def nudge(self,sign):
        if self.station:return
        q=self.sim.q.copy()
        j=self.selected-1
        q[j]=np.clip(q[j]+sign*12,*LIM[j])
        self.sim.goal(q)
        self.dirty=True
    def release_view(self,e):
        prev=self.drag
        self.drag=None
        if not prev or prev[0]!='orbit' or self.selected or not self.sim:return
        x,y=e.x/self.scale,e.y/self.scale
        if math.hypot(prev[1]-x,prev[2]-y)>4 or not (0<x<1064 and 108<y<850):return
        j=ray_joint(self.matrix(),x,y,self.sim.frames())
        if j:self.choose_drive(j)
    def joint_pins(self):
        fr=self.sim.frames()
        anchors=[fr['J1'][0]+[0,0,209],fr['J2'][0]-fr['J1'][1][:,1]*130,fr['J3'][0]-fr['J3'][1][:,1]*110,
                 fr['J4'][0],fr['J5'][0],fr['J6'][0]]
        taken=[]
        for j,anchor in enumerate(anchors,1):
            u,v=self.project(anchor)
            if not (15<u<1049 and 115<v<840):continue
            dx,dy=[(-72,15),(-71,-14),(-50,-45),(37,-50),(74,-26),(78,37)][j-1]
            for i in range(12):
                a,b=Rz(30*i)[:2,:2]@[dx,dy]
                x,y=u+a,v+b
                if 31<x<1033 and 129<y<821 and not (self.panel and x<285 and y<610) and all(abs(x-xx)>56 or abs(y-yy)>36 for xx,yy in taken):break
            else:continue
            taken.append((x,y))
            self.c.create_line(*map(self.px,[u,v,x,y]),fill=AMBER,width=self.px(1.5),tags='ui')
            self.circle(u,v,4,AMBER,BG)
            self.button(x-23,y-15,46,30,'J'+str(j),lambda j=j:self.choose_drive(j),BG,AMBER,15)
        self.text(22,823,'点击关节或 J1 – J6 查看内部',15,AMBER,'w',True)
    def drive_panel(self):
        j=self.selected
        m,rpm,t,amps,power=states(self.sim.q,self.sim.v,self.sim.tau)
        i=j-1
        self.rect(16,708,1032,130,BG)
        self.rect(16,708,1032,2,TEAL)
        self.text(32,733,'J%d   %+.1f°'%(j,self.sim.q[j-1]),18,TEAL,'w',True,True)
        self.text(162,733,'M%d   %+.2f rev    %+.0f rpm    %+.3f Nm    %+.2f A    %+.1f W'%(j,m[i]/360,rpm[i],t[i],amps[i],power[i]),15,WHITE,'w',True,True)
        self.text(1032,733,'文献总比  %g ∶ 1    ·    结构推演'%RATIOS[i],14,AMBER,'e')
        for i in range(1,7):
            self.button(30+(i-1)*52,755,46,32,'J%d'%i,lambda i=i:self.choose_drive(i,self.rigmode,self.closeup),TEAL if i==j else SURF,BG if i==j else WHITE,15)
        for i,(name,key) in enumerate([('电机','open'),('转子','section'),('展开','spread'),('传动','gear'),('前轴承','bearing')]):
            self.button(362+i*80,755,74,32,name,lambda k=key:self.choose_drive(j,k),TEAL if self.rigmode==key else SURF,BG if self.rigmode==key else WHITE,14)
        self.button(776,755,126,32,'整机联动' if self.closeup else '跟随特写',lambda:self.choose_drive(j,self.rigmode,not self.closeup),SURF,TEAL,15)
        self.button(909,755,124,32,'返回整机',self.close_drive,SURF,WHITE,15)
        if self.rigmode in ('spread','bearing'):
            self.text(31,811,'拆开 %d%%'%(self.spread*100),14,FADE)
            self.rect(125,809,204,4,SURF);self.rect(125,809,204*self.spread,4,TEAL)
            self.circle(125+204*self.spread,811,7,TEAL)
            self.buttons.append((116,795,337,833,lambda:self.start_spread()))
        elif self.rigmode in SHAFT:
            for n,(label,key) in enumerate([('全轴系','shaft'),('带轮端','belts'),('腕端','tip')]):
                self.button(30+104*n,795,98,33,label,lambda k=key:self.choose_drive(j,k),SURF,TEAL if self.rigmode==key else WHITE,14)
            a=wrist(self.sim.q)
            self.rect(18,120,320,70,BG)
            self.text(32,141,'J5  外管   %+.2f 转    ·    摆动'% (a['Tube']/360),15,AMBER)
            self.text(32,169,'J6  内轴   %+.2f 转    ·    工具'% (a['Core']/360),15,TEAL)
        else:self.text(31,811,('局部等径带轮示意' if j>=5 else '局部齿轮 20∶60')+'  ·  比例 %d%%'%(mounts[j][3]*100),14,FADE)
        self.button(362,795,120,33,'腕部轴系',lambda:self.choose_drive(max(5,j) if j!=4 else j,'shaft'),SURF,TEAL,14)
        self.button(490,795,126,33,'齿隙试验',self.open_test,SURF,AMBER,14)
        self.button(624,795,132,33,'传动依据',lambda:__import__('os').startfile(str(D/'TRANSMISSION.html')),SURF,WHITE,14)
        if self.station:self.text(1032,811,'虚拟 PLC 联动中',14,TEAL,'e')
        else:
            for i,sign in enumerate((-1,1)):
                self.button(776+i*133,795,124,33,'J%d   %+d°'%(j,12*sign),lambda s=sign:self.nudge(s),SURF,AMBER,15)
    def open_test(self):
        from transmission_ui import bench
        bench(self)
    def start_spread(self):
        self.drag=('spread',)
        self.spread=float(np.clip((self.press_x-125)/204,0,1))
        self.dirty=True
