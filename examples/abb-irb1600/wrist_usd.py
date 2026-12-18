"""Standalone wrist transmission study with rotation baked at 120 samples/s."""
from wrist_model import author
from transmission import wrist_frames
from motion import D,usd,np
from wrist_scene import Usd,UsdGeom,Gf,studio
from math import pi,sin
def export():
    s=Usd.Stage.CreateInMemory()
    UsdGeom.SetStageUpAxis(s,UsdGeom.Tokens.y)
    UsdGeom.SetStageMetersPerUnit(s,1)
    s.SetDefaultPrim(UsdGeom.Xform.Define(s,'/World').GetPrim())
    UsdGeom.Scope.Define(s,'/World/Looks')
    author(s,True)
    hz=120
    s.SetTimeCodesPerSecond(hz)
    s.SetFramesPerSecond(60)
    s.SetStartTimeCode(0);s.SetEndTimeCode(10*hz)
    paths={k:UsdGeom.Xform.Get(s,'/World/Wrist/'+k).GetOrderedXformOps()[0] for k,_ in wrist_frames(np.zeros(6))}
    for n in range(10*hz+1):
        a=2*pi*n/(hz*10)
        q=[0.,0.,0.,18*sin(a),12*sin(a*2),16*sin(a*3)]
        for k,pair in wrist_frames(q):
            paths[k].Set(Gf.Matrix4d(*usd(*pair).ravel().tolist()),n)
    bounds=Gf.Range3d(Gf.Vec3d(-.01,-.12,-.135),Gf.Vec3d(.69,.12,.135))
    studio(s,bounds,1600,960,15,48,1.,True)
    s.GetRootLayer().customLayerData={'note':'Illustrative 2:1 belt and bevel chain. Not OEM geometry, contacts or commissioning data.'}
    target=D/'service'/'Wrist.usd'
    assert s.GetRootLayer().Export(str(target))
    test=Usd.Stage.Open(str(target))
    assert len(list(x for x in test.Traverse() if x.IsA(UsdGeom.Mesh) and str(x.GetPath()).startswith('/World/Wrist/')))==85
    assert len(UsdGeom.Xform.Get(test,'/World/Wrist/Core').GetOrderedXformOps()[0].GetTimeSamples())==1201
    print(target,'10 s, 85 meshes, 1201 samples')
if __name__=='__main__':export()
