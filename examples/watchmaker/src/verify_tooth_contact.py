"""Source-grounded planar projected tooth clearance for Watchmaker S3.
Exact train and escapement outline sections from the pinned Apache2 Nanolize
region_heart.py. Does not execute Blender; not a 3D FEA/solid collision proof.
"""
import argparse,ast,json,math
from pathlib import Path
import numpy as np
from shapely.geometry import Polygon
import author_motion_native as w
def sections(path):
    node=next(x for x in ast.parse(path.read_text()).body if isinstance(x,ast.FunctionDef) and x.name=='toothring')
    # Source assignment AST is explicit literal numerical outline sections.
    sec=[ast.literal_eval(n.value) for n in ast.walk(node) if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name)and t.id=='section' for t in n.targets)]
    assert len(sec)==3
    train=next(x for x in sec if len(x)==11)
    escape=next(x for x in sec if len(x)==10)
    return np.array(train),np.array(escape)
def check(source):
    assert w.hashfile(source/'region_heart.py')==w.SOURCE_SHA['region_heart.py']
    train,esc=sections(source/'region_heart.py');frames=np.arange(1,120.0001,.25)
    by={x[3]:np.array(x[2]) for x in w.all_motion()}
    angle=lambda role,f:math.radians(float(np.interp(f,*by[role].T)))
    def polygon(p,r,N,a,angle0,profile):
        m=2*r/N;th=a+angle0+(np.arange(N)[:,None]+profile[:,0][None])*math.tau/N;rr=r+m*profile[:,1][None]
        q=Polygon((np.array(p)+np.stack([rr*np.cos(th),rr*np.sin(th)],-1)).reshape(-1,2));assert q.is_valid
        return q
    res=[]
    for r1,r2,p,q,n,m in [('barrel','centre',w.BARREL,w.O,76,12),('centre','third',w.O,w.THIRD,80,10),('third','fourth',w.THIRD,w.FOURTH,75,10),('fourth','escape',w.FOURTH,w.ESC,64,8)]:
        d=math.dist(p,q);r=d*n/(n+m);s=d*m/(n+m);a=math.atan2(q[1]-p[1],q[0]-p[0]);b=math.atan2(p[1]-q[1],p[0]-q[0])+math.pi/m
        x=[]
        for f in frames:
            g=polygon(p,r,n,a,angle(r1,f),train);h=polygon(q,s,m,b,angle(r2,f),train)
            x.append((g.intersection(h).area,g.distance(h)))
        arr=np.array(x);res.append({'pair':r1+'→'+r2,'source_tooth_counts':[n,m],'projected_overlap_max_mm2':float(arr[:,0].max()),'frames_overlapping':int(np.sum(arr[:,0]>1e-8)),'projected_clearance_min_um':float(arr[:,1].min()*1000),'projected_clearance_max_um':float(arr[:,1].max()*1000)})
    records=[];p=np.array(w.ESC);q=np.array(w.FORK);a=math.atan2(*(p-q)[::-1])
    for f in frames:
        angle0=angle('pallet',f);rot=lambda v:np.array([[math.cos(v),-math.sin(v)],[math.sin(v),math.cos(v)]])
        g=polygon(p,5.73,15,.17125,angle('escape',f),esc);v=[]
        for x,y,phi in [(4.703,4.100,.461),(4.801,-4.052,.5114)]:
            cen=q+rot(a+angle0)@np.array([x,y]);outline=np.array([(-.5,-.5),(.5,-.5),(.5,.5),(-.5,.5)])*np.array([1.568,.76]);h=Polygon(cen+outline@rot(a+angle0+phi).T)
            v.append([g.intersection(h).area,g.distance(h)])
        records.append([f,*v[0],*v[1]])
    x=np.array(records);ov=x[:,[1,3]].max(1);hold=np.isin((x[:,0]-1)%6,(2,3,4,5));lock_overlap=ov[hold]
    return {'canonical_original_samples':len(frames),'source_revision_sha256':w.SOURCE_SHA['region_heart.py'],'test':'Exact un-beveled outline cross section and source rotation time keys; actual gear pair pitch geometry. Coordinates mm. No GPU.','train_pairs':res,'all_four_train_pairs_clear_at_source_quarter_frames':all(q['frames_overlapping']==0 for q in res),'pallet_projection':{'all_sample_max_overlap_mm2':float(ov.max()),'all_sample_nonzero_overlap_count':int(np.sum(ov>1e-7)),'held_lock_max_overlap_mm2':float(lock_overlap.max()),'limit':'Source pallet/escape silhouettes have small planar overlap, particularly during impulse. Actual source beveled 3D solids and dynamic contact forces not tested; preserve source geometry/pose, no claim of exact physical interlock or collision-free escapement.'}}
if __name__=='__main__':
    a=argparse.ArgumentParser();a.add_argument('--source',type=Path,required=True);a.add_argument('--out',type=Path,required=True);p=a.parse_args();assert not p.out.exists();v=check(p.source);p.out.write_text(json.dumps(v,indent=2));print(json.dumps(v,indent=2))
