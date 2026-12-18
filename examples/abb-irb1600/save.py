from pathlib import Path
from pxr import Usd,Gf,UsdGeom
import sys,json
path=Path(sys.argv[1])
base=Path(__file__).resolve().parent
rig=base/'cad/Mounted.usd'
mounted=len(sys.argv)>2 and rig.exists()
s=Usd.Stage.Open(str(rig if mounted else base/'IRB1600.usd'))
if mounted:
    from installed import updates,usd
    for key,pose in updates(json.loads(sys.argv[2])):
        if key.endswith('/Cut'):continue
        xf=UsdGeom.Xformable(s.GetPrimAtPath(key))
        xf.GetOrderedXformOps()[0].Set(Gf.Matrix4d(*usd(*pose).ravel().tolist()))
for name,m in json.loads(path.read_text()).items():
    obj=UsdGeom.Xformable(s.GetPrimAtPath('/World/Model/'+name))
    obj.GetOrderedXformOps()[0].Set(Gf.Matrix4d(*[v for row in m for v in row]))
assert s.GetRootLayer().Export(str(path.with_suffix('.usd')))
