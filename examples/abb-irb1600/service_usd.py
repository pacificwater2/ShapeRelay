"""Sculta GLB to individual USD prims, in a separate non-physical review layer."""
from service_check import read_meshes,out
from motion import *
import sys,json
sys.path.insert(0,str(D.parents[1]/'shaperelay'))
from scene import material,mesh,studio
from pxr import Vt,Usd,UsdGeom,Gf
def generate():
    parts={d['id']:d for d in json.loads((out/'items.json').read_text('utf8'))}
    s=Usd.Stage.CreateInMemory()
    UsdGeom.SetStageUpAxis(s,UsdGeom.Tokens.y)
    UsdGeom.SetStageMetersPerUnit(s,1.)
    s.SetDefaultPrim(UsdGeom.Xform.Define(s,'/World').GetPrim())
    UsdGeom.Scope.Define(s,'/World/Looks')
    UsdGeom.Xform.Define(s,'/World/Service')
    mats={}
    n=0
    for j in range(1,7):
        parent=f'/World/Service/J{j}'
        p=np.array([-290 if j%2 else 290,0,790-300*((j-1)//2)])
        UsdGeom.Xform.Define(s,parent).AddTransformOp().Set(Gf.Matrix4d(*usd(p,Ry(90)).ravel().tolist()))
        for key,v,norm,t,mat in read_meshes(j,True):
            d=parts[key]
            a=mat['name'];pbr=mat['pbrMetallicRoughness']
            if a not in mats:
                mats[a]=material(s,'/World/Looks/'+a,pbr['baseColorFactor'],pbr['metallicFactor'],pbr['roughnessFactor'])
            path=parent+'/'+key
            xf=UsdGeom.Xform.Define(s,path)
            xf.AddTransformOp().Set(Gf.Matrix4d(*usd(np.array(d['shift'])*.31,np.eye(3)).ravel().tolist()))
            prim=xf.GetPrim()
            prim.SetDisplayName(key+' · '+d['title'])
            for k in ['title','grade','group','source','known','ref']:prim.SetCustomDataByKey(k,d[k])
            obj=mesh(s,path+'/Surface',v,t.ravel(),mats[a])
            obj.CreateNormalsAttr(Vt.Vec3fArray.FromNumpy(np.ascontiguousarray(norm,dtype=np.float32)))
            obj.SetNormalsInterpolation('vertex')
            assert np.allclose((v@C*1000).min(0),d['min'],atol=.003)
            assert np.allclose((v@C*1000).max(0),d['max'],atol=.003)
            n+=len(t)
    bounds=Gf.Range3d(Gf.Vec3d(-.64,0,-.16),Gf.Vec3d(.64,1.0,.16))
    studio(s,bounds,1600,1200,24,18,1,True)
    s.GetRootLayer().customLayerData={'note':'Sculta engineering study only. Not production CAD. See BOM.csv.'}
    assert s.GetRootLayer().Export(str(out/'Drives.usd'))
    print('Sculta',len(parts),'triangles',n)
if __name__=='__main__':
    generate()
    from cad_usd import combined_asset
    combined_asset()
