"""Bake the authored triangles into rigid group BVH inputs, in local Z-up mm."""
from motion import *
from pxr import Usd,UsdGeom
import hashlib
def build():
    file=D/'Assembly.usd'
    scene=Usd.Stage.Open(str(file))
    groups={}
    for p in scene.Traverse():
        if not p.IsA(UsdGeom.Mesh):continue
        names=str(p.GetPath()).split('/')
        key=names[3]
        if key=='Bench':key='Base' if names[4]=='Casting' else 'Cell'
        if key=='J6' and names[4]!='Casting':key='Tool'
        mesh=UsdGeom.Mesh(p)
        points=np.array(mesh.GetPointsAttr().Get(),dtype=float)
        xf=UsdGeom.XformCache().ComputeRelativeTransform(p,scene.GetPrimAtPath('/World/Model/'+names[3]))[0]
        t=np.array(xf)
        points=(points@t[:3,:3]+t[3,:3])@C*1000
        indices=np.array(mesh.GetFaceVertexIndicesAttr().Get()).reshape(-1,3)
        groups.setdefault(key,[]).append(points[indices])
    out={k:np.concatenate(v) for k,v in groups.items()}
    for k,t in out.items():print(k,len(t),t.min((0,1)).round(1),t.max((0,1)).round(1))
    np.savez_compressed(D/'bvh.npz',**out,sha=hashlib.sha256(file.read_bytes()).hexdigest())
if __name__=='__main__':build()
