"""Check seated drive axes, spin signs, bearing motion and the mounted USD."""
from installed import *
from pxr import Usd,UsdGeom
from collections import Counter
import sys
def check(asset):
    stage=Usd.Stage.Open(str(asset))
    ids=[p.GetName() for p in stage.Traverse() if p.GetName().startswith('S') and p.GetName()[1:2].isdigit() and '/World/Model/' in str(p.GetPath())]
    assert Counter(ids)==Counter(d['id'] for d in records)
    if asset.name=='Mounted.usd':
        cache=UsdGeom.XformCache()
        for path,(pos,r) in updates(ik(HOME)):
            if path.endswith('/Cut'):continue
            p=stage.GetPrimAtPath(path)
            assert p and np.allclose(usd(pos,r),np.array(cache.GetLocalTransformation(p)[0]))
    print(asset.name,len(ids),'installed objects')
def kinematics():
    rng=np.random.default_rng(79)
    for q in rng.uniform(LIM[:,0],LIM[:,1],(40,6)):
        frames=fk(q)[2]
        for j in parts:
            p,r,s=frame(j,frames)
            motor,out,cage=angles(j,q)
            if j<=4:
                # The driven gear is coaxial with this actual FK line. No axial offsets assumed.
                d=p+r@point(j)*s-frames['J'+str(j)][0]
                assert np.linalg.norm(np.cross(d,r[:,2]))<1e-7
                assert abs(motor*20+out*60)<1e-8
                assert np.isclose(spacing(j),40*1.6*size_factor(j))
            else:
                assert motor==out  # original isolated 1:1 study, not the wrist module
                w=marker(j,motor)[0]
                assert np.isclose(np.hypot(w[0]-np.clip(w[0],-spacing(j),0),w[1]),14.16)
            phase=(motor,out,cage)
            pinion,rot=group_pose(j,'Input',phase)
            assert np.allclose(rot,Rz(motor))
            shift,rot=group_pose(j,'Output',phase)
            assert np.allclose(shift+rot@point(j),point(j))
            assert np.allclose(rot,Rz(out))
            for n in range(1,13):
                h,k=bearing_ball(n,1.,cage)
                v=14*Rz((n-1)*30)[:,0]
                assert np.allclose(k@v+h,Rz(cage)@v)
            assert np.isclose(28*cage,11*motor)
    print('PASS 40 poses x 6 axes, 12 balls per bearing, belt path and gear centres')
if __name__=='__main__':
    kinematics()
    for f in ['Mounted.usd','Combined.usd']:check(D/'cad'/f)
