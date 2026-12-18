from motion import *
import sys,json
sys.path.insert(0,str(D.parents[1]/'shaperelay'))
from scene import import_sculta,studio
from pxr import Usd,Sdf,UsdGeom,Gf,UsdLux
s=Usd.Stage.CreateInMemory()
UsdGeom.SetStageUpAxis(s,UsdGeom.Tokens.y)
UsdGeom.SetStageMetersPerUnit(s,1.)
s.SetDefaultPrim(UsdGeom.Xform.Define(s,'/World').GetPrim())
UsdGeom.Scope.Define(s,'/World/Looks')
_,tris=import_sculta(s,D/'cell.glb')
groups=json.loads((D/'groups.json').read_text())
path='/World/Model/'
rig={g:UsdGeom.Xform.Define(s,path+g) for g in sorted((set(groups.values())|{'J1','J2','J3','J4','J5','J6'}))}
edit=Sdf.BatchNamespaceEdit()
for n,g in groups.items(): edit.Add(path+n,path+g+'/'+n[len(g)+1:])
assert s.GetRootLayer().Apply(edit)
ops={k:v.AddTransformOp() for k,v in rig.items() if k!='Bench'}

from cad_usd import author,review_asset
total=author(s)
review_asset()
def place(q,g,body):
    f=fk(q,g)[2]
    f['Load']=body
    for k,(p,r) in f.items():
        ops[k].Set(Gf.Matrix4d(*usd(p,r).ravel().tolist()))
place(ik(HOME),OPEN,(A,np.eye(3)))
s.GetRootLayer().customLayerData={'source':'ABB STEP 9AKK107045A3821. ROS-Industrial kinematics, see source/LICENSE and README.md. Custom end effector and fixtures.'}
assert s.GetRootLayer().Export(str(D/'Assembly.usd'))
print('Sculta',tris,'ABB STEP',total)
bounds=Gf.Range3d(Gf.Vec3d(-1.025,-.145,-.94),Gf.Vec3d(1.025,1.325,.94))
studio(s,bounds,1600,1200,30,19,1,True)
cam=UsdGeom.Camera.Get(s,'/World/Camera')
cam.CreateFocalLengthAttr(55)
center=Gf.Vec3d(0,.415,0)
a,e=map(math.radians,(-35,17))
eye=center+5.22*Gf.Vec3d(math.sin(a)*math.cos(e),math.sin(e),math.cos(a)*math.cos(e))
cam.GetOrderedXformOps()[0].Set(Gf.Matrix4d().SetLookAt(eye,center,Gf.Vec3d(0,1,0)).GetInverse())
s.GetPrimAtPath('/World/Looks/Ground/Surface').GetAttribute('inputs:diffuseColor').Set(Gf.Vec3f(.018,.025,.036))
s.GetPrimAtPath('/World/Studio/Front').GetAttribute('inputs:intensity').Set(2240.)
s.GetPrimAtPath('/World/Studio/Softbox').GetAttribute('inputs:intensity').Set(4200.)
assert s.GetRootLayer().Export(str(D/'IRB1600.usd'))
s.GetPrimAtPath('/Render/Camera').GetAttribute('resolution').Set(Gf.Vec2i(1200,900))
assert s.GetRootLayer().Export(str(D/'live.usd'))
from cad_usd import combined_asset
combined_asset()
