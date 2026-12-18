"""Joint demonstration for the local simulator. No Modbus commands."""
import numpy as np
from motion import LIM

def loop_path(start,gap,slow=False):
    # A closed, smooth curve about the starting pose, sampled at the simulator's 120 Hz.
    n=1200*(4 if slow else 1)
    phase=np.arange(1,n+1)*2*np.pi/n
    a=np.sin(.5*phase)**2
    b=np.sin(phase)**2
    offsets=np.column_stack((-15*a,-7*a,5*b,26*np.sin(phase)*a,-22*b,30*np.sin(2*phase)*a))
    angles=np.clip(start+offsets,LIM[:,0],LIM[:,1])
    angles[-1]=start
    return [(q,gap) for q in angles]

from motion import D,fk,quat
CLIP=D/'service'/'demo.npz'
def bake():
    """Record one checked cycle including the workpiece from the local physics child."""
    from control import Simulation
    s=Simulation()
    try:
        s.button('使能')
        assert s.ready,s.fault
        clip=loop_path(s.q,s.g)
        s.queue.extend(clip)
        trace=[]
        for i in range(len(clip)):
            trace.append(np.r_[s.q,s.g,s.body])
            assert s.tick(1) and s.ready,(i,s.fault)
        trace=np.array(trace)
        assert len(trace)==1200 and np.isfinite(trace).all()
        assert np.allclose(s.q,trace[0,:6]) and np.linalg.norm(s.body[:3]-trace[0,7:10])<1
        assert (np.ptp(trace[:,:6],axis=0)>3).all()
        np.savez_compressed(CLIP,poses=trace,hz=120)
        print('Recorded',trace.shape,'excursion',np.ptp(trace[:,:6],axis=0))
    finally:s.close()

class Replay:
    def __init__(self):
        with np.load(CLIP) as data:
            self.poses=data['poses']
            self.hz=int(data['hz'])
        self.duration=len(self.poses)/self.hz
        self.elapsed=0.
        self.playing=False
        self.last=None
    def play(self,active):
        self.playing=active
        self.last=None
    def sample(self,now):
        if self.playing:
            if self.last is not None:self.elapsed=(self.elapsed+max(0.,now-self.last))%self.duration
            self.last=now
        u=self.elapsed*self.hz
        i=int(u)%len(self.poses)
        pose=self.poses[i]+(u-int(u))*(self.poses[(i+1)%len(self.poses)]-self.poses[i])
        q=pose[:6]
        tcp,rot,frames=fk(q,pose[6])
        frames['Load']=(pose[7:10],quat(pose[10:14]))
        return q,tcp,rot,frames
if __name__=='__main__':bake()
