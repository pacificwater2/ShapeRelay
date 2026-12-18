"""Discrete surface intersections of the rigid groups in Assembly.usd."""
import hashlib,itertools,fcl
from motion import *

def tree(t):
    t=np.ascontiguousarray(t.reshape(-1,3))
    model=fcl.BVHModel()
    model.beginModel(len(t)//3,len(t))
    model.addSubModel(t,np.arange(len(t),dtype=np.int32).reshape(-1,3))
    model.endModel()
    return fcl.CollisionObject(model)

# Child-side triangle masks in the rotating bearing's own frame (mm).
SEAMS={('Base','J1'):(2,100,100,150),('J1','J2'):(1,70,-165,-125),
       ('J2','J3'):(1,76,-122,-105),('J3','J4'):(0,63,0,30)}
FIXED=[('Cell','Base'),('Tool','J6'),('Tool','Left'),('Tool','Right'),
       ('J4','J5'),('Cell','Load'),('Left','Load'),('Right','Load')]
class MeshCheck:
    def __init__(self):
        self.objs={}
        self.trim={}
        self.req=fcl.CollisionRequest(num_max_contacts=1)
        bounds=[]
        with np.load(D/'bvh.npz') as meshes:
            if str(meshes['sha'])!=hashlib.sha256((D/'Assembly.usd').read_bytes()).hexdigest():
                raise RuntimeError('USD 已修改，请运行 bake.py 更新碰撞网格')
            for k in meshes.files:
                if k=='sha':continue
                t=meshes[k].reshape(-1,3)
                self.objs[k]=tree(t)
                bounds.append([t.min(0),t.max(0)])
            for (a,b),(axis,r,lo,hi) in SEAMS.items():
                t=meshes[b]
                z=t[:,:,axis]
                inside=(np.linalg.norm(np.delete(t,axis,axis=2),axis=2)<r)&(z>lo)&(z<hi)
                self.trim[b]=tree(t[~inside.any(1)])
        self.names=list(self.objs)
        self.center=np.mean(bounds,axis=1)
        self.half=np.diff(bounds,axis=1)[:,0,:]/2
        self.pairs=[(a,b) for a,b in itertools.combinations(self.names,2)
                    if (a,b) not in FIXED and (b,a) not in FIXED]
        self.ids=np.array([[self.names.index(i),self.names.index(j)] for i,j in self.pairs]).T
    def hits(self,frames,body):
        tf={**frames,'Tool':frames['J6'],'Load':(body[:3],quat(body[3:]))}
        tf['Base']=tf['Cell']=(np.zeros(3),np.eye(3))
        pos,rot=zip(*(tf[k] for k in self.names))
        r=np.array(rot)
        c=np.array(pos)+np.einsum('ijk,ik->ij',r,self.center)
        e=np.einsum('ijk,ik->ij',abs(r),self.half)
        a,b=self.ids
        changed=set()
        for idx in np.flatnonzero(np.all(abs(c[a]-c[b])<=e[a]+e[b]+1e-6,axis=1)):
            i,j=self.pairs[idx]
            for k in (i,j):
                if k not in changed:
                    p,R=tf[k]
                    self.objs[k].setTransform(fcl.Transform(R,p))
                    if k in self.trim:self.trim[k].setTransform(fcl.Transform(R,p))
                    changed.add(k)
            obj=self.trim[j] if (i,j) in SEAMS else self.objs[j]
            if fcl.collide(self.objs[i],obj,self.req,fcl.CollisionResult()):yield i,j
