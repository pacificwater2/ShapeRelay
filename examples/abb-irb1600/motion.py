"""ABB IRB 1600-10/1.45, ROS-Industrial frames. mm, degrees, Z up."""
from pathlib import Path
import numpy as np, math
D=Path(__file__).resolve().parent
ROOT=np.array([0.,410.,0.])
A=np.array([520.,-480.,200.])
B=np.array([-520.,-480.,200.])
STATIONS=[A,B]
OPEN,CLOSED=228.,132.
TOOL=240.
LIM=np.array([[-180,180],[-90,120],[-245,65],[-200,200],[-115,115],[-400,400]],float)
RATE=np.array([180,180,185,385,400,460],float)
C=np.array([[1,0,0],[0,0,1],[0,-1,0]])
def usd(p,r):
    m=np.eye(4)
    m[:3,:3]=(C@r@C.T).T
    m[3,:3]=C@p/1000
    return m
def quat(q):
    x,y,z,w=q/np.linalg.norm(q)
    return np.array([[1-2*(y*y+z*z),2*(x*y-z*w),2*(x*z+y*w)],
                     [2*(x*y+z*w),1-2*(x*x+z*z),2*(y*z-x*w)],
                     [2*(x*z-y*w),2*(y*z+x*w),1-2*(x*x+y*y)]])
def cs(a):
    a=math.radians(a)
    return math.cos(a),math.sin(a)
def Rx(a):
    c,s=cs(a)
    return np.array([[1.,0,0],[0,c,-s],[0,s,c]])
def Ry(a):
    c,s=cs(a)
    return np.array([[c,0,s],[0,1.,0],[-s,0,c]])
def Rz(a):
    c,s=cs(a)
    return np.array([[c,-s,0],[s,c,0],[0,0,1.]])
DOWN=Ry(90)
HOME=A+[0,0,270]
def fk(q,g=OPEN):
    a,b,c,d,e,f=q
    r1=Rz(a-90)
    p2=ROOT+r1@[150,0,486.5]
    r2=r1@Ry(b)
    p3=p2+700*r2[:,2]
    r3=r2@Ry(c)
    p4=p3+300*r3[:,0]
    r4=r3@Rx(d)
    p5=p4+300*r4[:,0]
    r5=r4@Ry(e)
    p6=p5+65*r5[:,0]
    r6=r5@Rx(f)
    p=p6+TOOL*r6[:,0]
    return p,r6,dict(J1=(ROOT,r1),J2=(p2,r2),J3=(p3,r3),J4=(p4,r4),J5=(p5,r5),J6=(p6,r6),
                     Left=(p-g/2*r6[:,2],r6),Right=(p+g/2*r6[:,2],r6))
def ik(p,R=DOWN,ref=None):
    x,y,z=p-(TOOL+65)*R[:,0]-ROOT
    r=math.hypot(x,y)-150
    z-=486.5
    k=(r*r+z*z-700**2-600**2)/840000
    if abs(k)>1: raise ValueError('目标超出工作空间')
    a=(math.degrees(math.atan2(y,x))+270)%360-180
    options=[]
    for sign in (-1,1):
        h=sign*math.acos(k)
        b=90-math.degrees(math.atan2(z,r)-math.atan2(600*math.sin(h),700+600*k))
        c=-90-math.degrees(h)
        M=(Rz(a-90)@Ry(b+c)).T@R
        e=math.degrees(math.acos(np.clip(M[0,0],-1,1)))
        if e<1.e-6:
            d=0 if ref is None else ref[3]
            f=math.degrees(math.atan2(M[2,1],M[1,1]))-d
        else:
            d=math.degrees(math.atan2(M[1,0],-M[2,0]))
            f=math.degrees(math.atan2(M[0,1],M[0,2]))
        for flip in (0,1):
            q=np.array([a,b,c,d+180*flip,e*(-1)**flip,f+180*flip])
            for j in (3,5):
                x0=0 if ref is None else ref[j]
                q[j]+=360*round((x0-q[j])/360)
            if np.all(q>=LIM[:,0]) and np.all(q<=LIM[:,1]):
                if ref is None:return q
                options.append(q)
    if not options:raise ValueError('目标超出关节限位')
    return min(options,key=lambda q:np.linalg.norm(q-ref))

def boxes(frames):
    for key,u in [('Left',-1),('Right',1)]:
        p,r=frames[key]
        yield key,p+r@[-16,0,u*9],r,(168,67,18)
        yield key+'Lip',p+r@[73,0,-u*9],r,(12,67,18)
    p,r=frames['J6']
    yield 'Palm',p+r[:,0]*87,r,(86,88,286)
def guard(q,g):
    if np.any(q<LIM[:,0]) or np.any(q>LIM[:,1]):raise ValueError('关节已到限位')
    p,r,f=fk(q,g)
    if min(f['J3'][0][2]-180,f['J4'][0][2]-90,f['J5'][0][2]-80)<0:raise ValueError('臂体接近台面')
    if np.linalg.norm(p[:2]-ROOT[:2])<380 and p[2]<740:raise ValueError('靠近底座')
    obstacles=[([0,410,260],[275,285,260])]
    for x in (-520,520):
        obstacles.extend([([x,-480,39],[165,148,39]),([x,-480,107],[41,77,29])])
    axes=np.vstack((np.eye(3),r.T,np.cross(np.eye(3)[:,None,:],r.T).reshape(-1,3)))
    for _,pos,_,size in boxes(f):
        half=np.array(size)*.5
        if pos[2]-abs(r[2])@half<2:raise ValueError('接近台面')
        rhs=abs(axes@r)@half
        for center,extent in obstacles:
            if not np.any(abs(axes@(pos-center))>rhs+abs(axes)@extent+1e-5):raise ValueError('夹爪与工装干涉')
    return f
def smooth(t):return t**3*(10-15*t+6*t*t)
def segment(q,g,dest,opening,stretch=1):
    start,R,_=fk(q,g)
    v=np.linalg.norm(dest-start)
    if np.linalg.norm(R-DOWN)>.0001:raise ValueError('先按复位恢复垂直夹爪')
    n=math.ceil(120*max(.18,1.875*v/800,math.sqrt(5.8*v/2400),1.875*abs(opening-g)/180))
    n*=stretch
    prev=q
    for i in range(1,n+1):
        u=smooth(i/n)
        qnew=ik(start+u*(dest-start),DOWN,prev)
        if np.any(abs(qnew-prev)*120>RATE):raise ValueError('请先复位再选工位')
        gap=g+u*(opening-g)
        guard(qnew,gap)
        yield qnew,gap
        prev=qnew
def action(q,g,name,stretch=1):
    p=fk(q,g)[0]
    route=[]
    if name in ('A','B'):
        site=A if name=='A' else B
        if p[2]<465:route.append((np.r_[p[:2],470.],g))
        route.append((site+[0,0,270],g))
    elif name in ('抓取','放下'):
        site=min(STATIONS,key=lambda x:np.linalg.norm(x[:2]-p[:2]))
        if np.linalg.norm(p[:2]-site[:2])>4:raise ValueError('请先选择 A 或 B 工位')
        if name=='抓取' and g<175:raise ValueError('请先张开夹爪')
        if name=='放下' and g>139:raise ValueError('夹爪尚未合拢')
        end=CLOSED if name=='抓取' else OPEN
        route=[(site,g),(site,end),(site+[0,0,270],end)]
    elif name in ('合爪','张开'):
        route=[(p,OPEN if name=='张开' else CLOSED)]
    else: raise ValueError(name)
    path=[]
    for pt,opening in route:
        path.extend(segment(q,g,pt,opening,stretch))
        q,g=path[-1]
    return path
