"""Inverse dynamics for the commanded trajectory, SI units, world-frame Newton-Euler."""
from motion import *
from transmission import A as reduction,DUAL,RATIOS
import json

def cross(u,v):
    a,b,c=u
    x,y,z=v
    return np.array([b*z-c*y,c*x-a*z,a*y-b*x])

class Drives:
    def __init__(self):
        params=json.loads((D/'lab.json').read_text('utf8'))
        def get(k,shape,positive=True):
            a=np.array(params[k],float)
            if a.shape!=shape or not np.isfinite(a).all() or (positive and np.any(a<=0)):
                raise ValueError('lab.json 参数无效 '+k)
            return a
        self.mass=get('mass_kg',(8,))
        self.com=get('com_m',(8,3),False)
        sq=get('box_m',(8,3))**2
        self.inertia=[np.diag(v) for v in self.mass[:,None]*(sq.sum(1)[:,None]-sq)/12]
        self.visc=get('viscous_Nms_rad',(6,),False)
        self.rotor=get('rotor_reflected_kg_m2',(6,))
        self.motor_inertia=self.rotor/RATIOS**2
        self.reflected=reduction.T@np.diag(self.motor_inertia)@reduction
        self.limit=get('trip_Nm',(6,))
        self.lo=get('tcp_min_mm',(3,),False)
        self.hi=get('tcp_max_mm',(3,),False)
        self.speed=float(get('tcp_rate_mm_s',()))
        if (self.lo>=self.hi).any() or (self.visc<0).any():raise ValueError('参数范围无效')
    def torque(self,f,vel,acc,held):
        w=alpha=prev=np.zeros(3)
        lin=np.array([0.,0.,9.81])
        forces=[]
        for i,axis in enumerate([2,1,1,0,1,0]):
            mm,r=f['J'+str(i+1)]
            p=mm*.001
            a=r[:,axis]
            d=p-prev
            lin=lin+cross(alpha,d)+cross(w,cross(w,d))
            alpha=alpha+a*acc[i]+cross(w,a*vel[i])
            w=w+a*vel[i]
            prev=p
            force=moment=np.zeros(3)
            for k in ([5,6,7] if held else [5,6]) if i==5 else [i]:
                c=r@self.com[k]
                I=r@self.inertia[k]@r.T
                F=self.mass[k]*(lin+cross(alpha,c)+cross(w,cross(w,c)))
                force=force+F
                moment=moment+I@alpha+cross(w,I@w)+cross(p+c,F)
            forces.append((a,p,force,moment))
        tau=self.visc*vel+self.reflected@acc
        total=moment=np.zeros(3)
        for i in reversed(range(6)):
            a,p,F,M=forces[i]
            total=total+F
            moment=moment+M
            tau[i]+=a@(moment-cross(p,total))
        return tau
    def matrix(self,f,held):
        # Joint space inertia from kinetic energy, independent of Newton-Euler.
        M=self.reflected.copy()
        origins=np.empty((6,3))
        axes=np.empty((6,3))
        for i,j in enumerate([2,1,1,0,1,0]):
            p,r=f['J'+str(i+1)]
            origins[i]=p*.001
            axes[i]=r[:,j]
        for k in range(7+int(held)):
            i=min(k,5)
            r=f['J'+str(i+1)][1]
            c=origins[i]+r@self.com[k]
            w=axes[:i+1]
            v=np.cross(w,c-origins[:i+1])
            M[:i+1,:i+1]+=self.mass[k]*(v@v.T)+w@r@self.inertia[k]@r.T@w.T
        return M
    def advance(self,q,v,held,ref,j,direction,t,slow):
        f=fk(q)[2]
        M=self.matrix(f,held)
        bias=self.torque(f,v,np.zeros(6),held)
        # Gravity/bias compensation plus critically damped position feedback.
        command=bias+M@(64*np.radians(ref-q)-16*v)
        unit=np.eye(6)[j]
        strength=(.9 if slow else 4.0)/max(abs(np.linalg.solve(M,unit)))
        pulse=direction*strength*math.sin(math.pi*t/60)**2 if t<60 else 0.
        command[j]+=pulse
        motor_torque=DUAL@command
        acceleration=np.linalg.solve(M,reduction.T@motor_torque-bias)
        return q+np.degrees(v+acceleration/120)/120,command,pulse
