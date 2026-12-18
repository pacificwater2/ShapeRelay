"""Author a separate USD prim for each ABB CAD solid."""
from motion import *
import sys,json
sys.path.insert(0,str(D.parents[1]/'shaperelay'))
from scene import material,mesh,studio
from pxr import Vt,Usd,UsdGeom,Sdf,Gf
CAD=D/'cad'
records=json.loads((CAD/'bodies.json').read_text(encoding='utf8'))
def author(stage,review=False):
    enamel=material(stage,'/World/Looks/Enamel',(.78,.804,.816),.2,.26)
    zinc=material(stage,'/World/Looks/Zinc',(.5,.53,.57),.75,.27)
    dark=material(stage,'/World/Looks/BlackOxide',(.062,.073,.082),.67,.31)
    steel=material(stage,'/World/Looks/GroundSteel',(.44,.48,.54),.84,.21)
    insert=material(stage,'/World/Looks/Insert',(.19,.21,.235),.7,.36)
    finishes={'P001':enamel,'P104':enamel,'P202':enamel,'P301':enamel,'P401':enamel,'P406':enamel,
              'P501':insert,'P601':steel,'P101':dark,'P103':dark,'P403':dark,'P404':steel,
              'P408':dark,'P409':dark,'P410':dark,'P402':insert}
    zero=fk([90,0,0,0,0,0])[2]
    total=0
    with np.load(CAD/'bodies.npz') as z:
        for d in records:
            k=d['id']; group=d['parent']
            pts=z[k+'v'];norm=z[k+'n'];tri=z[k+'t']
            if review:
                path='/World/Model/'+k
                off=np.zeros(3) if group=='Bench' else zero[group][0]-ROOT
                UsdGeom.Xform.Define(stage,path).AddTransformOp().Set(Gf.Matrix4d(*usd(off,np.eye(3)).ravel().tolist()))
            else:
                path='/World/Model/'+group+'/Casting'
                UsdGeom.Xform.Define(stage,path)
                if group=='Bench':
                    pts=pts@Rz(-90).T+ROOT
                    norm=norm@Rz(-90).T
            obj=mesh(stage,path+'/'+k,pts@C.T/1000,tri.ravel(),finishes.get(k,zinc))
            obj.CreateNormalsAttr(Vt.Vec3fArray.FromNumpy(np.ascontiguousarray(norm@C.T,dtype=np.float32)))
            obj.SetNormalsInterpolation('vertex')
            prim=obj.GetPrim()
            prim.SetDisplayName(k+' · '+d['title'])
            prim.SetCustomDataByKey('partID',k)
            prim.SetCustomDataByKey('sourceSTEP',d['source'])
            prim.SetCustomDataByKey('solidIndex',d['index'])
            prim.SetCustomDataByKey('volumeMM3',d['volume_mm3'])
            total+=len(tri)
    return total
def review_asset():
    s=Usd.Stage.CreateInMemory()
    UsdGeom.SetStageUpAxis(s,UsdGeom.Tokens.y)
    UsdGeom.SetStageMetersPerUnit(s,1.)
    s.SetDefaultPrim(UsdGeom.Xform.Define(s,'/World').GetPrim())
    UsdGeom.Scope.Define(s,'/World/Looks')
    UsdGeom.Xform.Define(s,'/World/Model')
    author(s,True)
    bounds=Gf.Range3d(Gf.Vec3d(-.5,-.55,-.45),Gf.Vec3d(1.55,1.95,.45))
    studio(s,bounds,1440,1080,26,19,1,True)
    s.GetPrimAtPath('/World/Looks/Ground/Surface').GetAttribute('inputs:diffuseColor').Set(Gf.Vec3f(.021,.03,.044))
    s.GetPrimAtPath('/World/Camera').GetAttribute('clippingRange').Set(Gf.Vec2f(.00008,80))
    assert s.GetRootLayer().Export(str(CAD/'Parts.usd'))
def combined_asset():
    # One renderer, one stage. Only switch the visible model between frame submissions.
    s=Usd.Stage.Open(str(D/'live.usd'))
    model=UsdGeom.Xform.Get(s,'/World/Model')
    model.AddTransformOp().Set(Gf.Matrix4d(1.))
    source=Usd.Stage.Open(str(CAD/'Parts.usd'))
    assert Sdf.CopySpec(source.GetRootLayer(),'/World/Model',s.GetRootLayer(),'/World/Review')
    service=D/'service'/'Drives.usd'
    if service.is_file():
        # X-ray toggles the entire castings, including fasteners and base, independently
        # of the gripper, workpiece and fixturing. Original STEP review remains untouched.
        for host in ('Bench','J1','J3'):
            UsdGeom.Xform.Get(s,'/World/Model/'+host+'/Casting').AddTransformOp().Set(Gf.Matrix4d(1.))
        drive=Usd.Stage.Open(str(service))
        for key in ['/World/Service']+[str(x.GetPath()) for x in drive.GetPrimAtPath('/World/Looks').GetChildren() if x.GetName().startswith('svc_')]:
            assert Sdf.CopySpec(drive.GetRootLayer(),key,s.GetRootLayer(),key)
        UsdGeom.Xform.Get(s,'/World/Service').AddTransformOp().Set(Gf.Matrix4d().SetTranslate(Gf.Vec3d(0,-100,0)))
        from assemble_drives import install
        install(s)
    UsdGeom.Xform.Get(s,'/World/Review').AddTransformOp().Set(Gf.Matrix4d().SetTranslate(Gf.Vec3d(0,-100,0)))
    UsdGeom.Mesh.Get(s,'/World/Studio/Floor').AddTransformOp().Set(Gf.Matrix4d(1.))
    s.GetPrimAtPath('/World/Camera').GetAttribute('clippingRange').Set(Gf.Vec2f(.00008,60))
    assert s.GetRootLayer().Export(str(CAD/'Combined.usd'))
    if service.is_file():
        s.RemovePrim('/World/Review')
        s.RemovePrim('/World/Service')
        for h in (1,3):s.RemovePrim(f'/World/Model/J{h}/Casting/Cut')
        s.GetRootLayer().customLayerData={'note':'IRB1600 demonstrator. Display-only drive envelopes, scales and internal geometry. See service/fit.json.'}
        assert s.GetRootLayer().Export(str(CAD/'Mounted.usd'))
if __name__=='__main__':
    review_asset()
    combined_asset()
