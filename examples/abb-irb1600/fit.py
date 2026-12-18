"""Build clearances in copies of the two display castings. Original CAD and collision assets are unchanged."""
from installed import *
from service_check import read_meshes
import manifold3d as m
import trimesh as tr
def casting(h):
    k={1:'P104',3:'P301'}[h]
    with np.load(D/'cad/bodies.npz') as data:
        t=tr.Trimesh(data[k+'v'],data[k+'t'])
    assert t.is_volume
    return m.Manifold(m.Mesh(np.array(t.vertices,np.float32),np.array(t.faces,np.uint32)))
def make_volumes(j):
    # Each clearance contains the full circular sweep or the fixed part envelope.
    obj={}
    for d,(k,v) in zip(parts[j],read_meshes(j),strict=True):
        assert d['id']==k
        v=v.reshape(-1,3)
        g=d['group'];n=d['title']
        c=Z
        if g=='传动':
            if d['stage'] in (2,5) or (j<=4 and d['stage'] in (3,4)):c=point(j)
            elif j>4 and d['stage']==3:c=point(j)/2
        if g=='减速端':
            c=point(j) if '示意' not in n or j>=5 else point(j)*35/64
        if '接口' in n:c=np.r_[v[:,:2].mean(0),0.]
        if '安装螺钉' in n or '平垫圈' in n:c=np.r_[(v.min(0)+v.max(0))[:2]*.5,0.]
        radius=np.linalg.norm(v[:,:2]-c[:2],axis=1).max()
        z0,z1=v[:,2].min(),v[:,2].max()
        if '同步带' in n or n=='支架示意':
            raw=m.Manifold.cube(tuple((v.max(0)-v.min(0)+2).tolist())).translate(tuple((v.min(0)-1).tolist()))
        else:
            raw=m.Manifold.cylinder(float(z1-z0+2),float(radius+1),quality=64).translate((float(c[0]),float(c[1]),float(z0-1)))
        obj[k]=raw
    return obj
def place(j,body):
    h,p,r,s,_=mounts[j]
    return body.transform(np.c_[r*s,p])
def cavity(j):
    obj=make_volumes(j)
    return m.Manifold.batch_boolean(list(obj.values()),m.OpType.Add)
def validate(js,debug=False):
    host=casting(mounts[js[0]][0])
    cuts={}
    for j in js:
        raw=make_volumes(j)
        cut=place(j,m.Manifold.batch_boolean(list(raw.values()),m.OpType.Add))
        print('J',j,'bounds',np.round(cut.bounding_box(),1),'outside',round((cut-host).volume(),2),flush=True)
        if debug:
            for d in parts[j]:
                a=place(j,raw[d['id']])-host
                if a.volume()>.01:print(d['title'],round(a.volume(),2),np.round(a.bounding_box(),1))
        for b,other in cuts.items():
            u=cut^other
            if u.volume()>.001:print('overlap',b,j,round(u.volume(),2),np.round(u.bounding_box(),1))
        cuts[j]=cut
if __name__=='__main__':
    for group in [[1,2],[3,4,5,6]]:validate(group)
