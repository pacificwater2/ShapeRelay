"""Equivalent SI drive model. Measured magnitudes vs illustrative directions and coupling, see TRANSMISSION.html."""
import numpy as np
from motion import Rx,Ry,Rz
RATIOS=np.array([130.,130.,104.,60.1,66.8,64.1])
KT=np.array([.64,.64,.70,.47,.47,.47]) # Paes et al. Table 1, Nm / A rms
# theta = A @ q. 2:1 open belt, shafts inside rotating J4 carrier and a differential at J5.
A=np.diag(RATIOS*[-1,1,-1,-1,1,-1])
A[4,3]=2.
A[5,3:5]=2.
DUAL=np.linalg.inv(A.T)
def states(q,v,tau):
    w=A@v
    t=DUAL@tau
    return A@q,w*30/np.pi,t,t/KT,t*w
def wrist(q):
    motor=A@q
    roll,tilt,tool=q[3:]
    tube,core=motor[4:]/2
    s5,s6=tube-roll,core-roll
    # angles in each element's bearing frame
    return dict(M5=motor[4],M6=motor[5],Tube=tube,Core=core,
                Feed5=s5,Feed6=s6,Counter5=-s5,Counter6=-s6,
                Bevel5=s5,Bevel6=s6,Cross=s6-tilt,Final=tilt-s6,
                Pitch=tilt,Tool=tool,Carrier=roll)
def test_impulse(q,held,j,lash_arcmin,stiffness_scale=1.,dt=1/12000,duration=.60):
    """Bench, remaining joints locked. Incremental deflection about a gravity-balanced state.
    Generalized motor coordinate x = theta / signed N. A dry gap and a one-sided spring-damper.
    Externally applied input torque is a zero-mean pair of half-sines. No motion commands."""
    from drives import Drives
    from motion import fk
    d=Drives()
    N=A[j,j]
    Jm=d.rotor[j]
    Jl=(d.matrix(fk(q)[2],held)-d.reflected)[j,j]
    K=np.array([170000.,180000.,100000.,18000.,11000.,6000.])[j]*stiffness_scale
    h=np.deg2rad(lash_arcmin/120)
    c=2*.11*np.sqrt(K*Jm*Jl/(Jm+Jl))
    amplitude=min(d.limit[j]*.06,(Jm+Jl)*5.)
    def derivative(t,y):
        a,b,u,v=y
        delta=a-b
        load=0.
        if abs(delta)>h:
            sign=1 if delta>0 else -1
            load=sign*max(0,K*(abs(delta)-h)+sign*c*(u-v))
        applied=amplitude*np.sin(2*np.pi*t/.32) if t<=.32 else 0.
        return np.array([u,v,(applied-load-.02*u)/Jm,(load-d.visc[j]*v)/Jl]),load,applied
    y=np.zeros(4)
    trace=[]
    for k in range(round(duration/dt)+1):
        t=k*dt
        a,load,torque=derivative(t,y)
        x,z,u,v=y
        E=(Jm*u*u+Jl*v*v+K*max(0.,abs(x-z)-h)**2)*.5
        trace.append([t,x*N,z,u*N,v,load,torque/N,(x-z)*10800/np.pi,E,torque*u])
        b=derivative(t+dt/2,y+a*(dt/2))[0]
        c1=derivative(t+dt/2,y+b*(dt/2))[0]
        e=derivative(t+dt,y+c1*dt)[0]
        y+=(dt/6)*(a+2*b+2*c1+e)
    return np.array(trace)

TRAIN='/World/Model/J3/WristTrain'
def belt_index(side,angle):
    # External common tangents and unequal pulley arcs. Positive shaft rotation about +X.
    r=12.035;R=2*r;d=78.
    alpha=np.arccos((R-r)/d)
    L=np.sqrt(d*d-(R-r)**2)
    arc=2*alpha*r
    period=arc+2*L+(2*np.pi-2*alpha)*R
    u=(side*np.deg2rad(angle)*r+alpha*r)%period
    if u<arc:
        b=u/r-alpha
        y,z=d,0
        radius=r
    elif u<arc+L:
        b=alpha
        y,z=d-(u-arc)*np.sin(b),(u-arc)*np.cos(b)
        radius=r
    elif u<period-L:
        b=alpha+(u-arc-L)/R
        y,z=0.,0.
        radius=R
    else:
        b=-alpha
        y,z=d-(period-u)*np.sin(alpha),-(period-u)*np.cos(alpha)
        radius=r
    radius+=2.25
    return np.array([0.,side*(y+radius*np.cos(b)),z+radius*np.sin(b)]),Rx(np.degrees(b)*side+(180 if side<0 else 0))
def wrist_frames(q):
    a=wrist(q); r=Rx(q[3]); tilt=r@Ry(q[4])
    pivot=np.array([600.,0.,0.])
    for side,key,x in [(-1,'5',145.),(1,'6',105.)]:
        u='M'+key
        yield u,(np.array([x,side*78.,0]),Rx(a[u]))
        yield 'Case'+key,(np.array([x,side*78.,0]),np.eye(3))
        yield 'Belt'+key,(np.array([x,0.,0.]),np.eye(3))
        mark,orientation=belt_index(side,a[u])
        yield 'Index'+key,(mark+[x,0.,0.],orientation)
        shaft='Tube' if key=='5' else 'Core'
        yield shaft,(np.zeros(3),Rx(a[shaft]))
        at=443. if key=='5' else 476.
        yield 'Counter'+key,(r@[at,side*34.,0],r@Rx(a['Counter'+key]))
        yield 'Bevel'+key,(pivot+r@[0,side*34.,0],r@Ry(a['Bevel'+key]))
    yield 'Carrier',(np.zeros(3),r)
    yield 'Pitch',(pivot,tilt)
    yield 'Cross',(pivot,tilt@Ry(a['Cross']))
    yield 'Final',(pivot,tilt@Rx(a['Final']))
    yield 'Tool',(pivot,tilt@Rx(a['Tool']))
