"""Sample cross-group surface interference over rotation, not a tooth-contact or fatigue certification."""
from transmission import *
from service_check import read_meshes,out
from collision import tree,fcl
import json
from collections import Counter
def intersections(count=16):
    records=json.loads((out/'wrist.json').read_text('utf8'))
    models={k:tree(v) for k,v in read_meshes('Wrist')}
    req=fcl.CollisionRequest(num_max_contacts=1)
    pairs=Counter()
    from motion import LIM
    rng=np.random.default_rng(1600)
    for n in range(count):
        q=rng.uniform(*LIM.T)
        if n<3:q=[np.zeros(6),LIM[:,0],LIM[:,1]][n]
        frames=dict(wrist_frames(q))
        objs={}
        for k,obj in models.items():
            g=records[k]['group'];p,r=frames[g]
            a=obj
            a.setTransform(fcl.Transform(r,p))
            for key,b in objs.items():
                if records[key]['group']!=g and fcl.collide(a,b,req,fcl.CollisionResult()):
                    pairs[(k,key)]+=1
            objs[k]=a
    print(count,'states, cross-group hits',dict(pairs))
    return pairs
if __name__=='__main__':assert not intersections(256)
