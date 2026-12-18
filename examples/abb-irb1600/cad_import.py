"""Convert original ABB IRB1600 X-145 STEP bodies. CAD worker environment only."""
from pathlib import Path
import numpy as np,json,re,zipfile,hashlib
from OCP.STEPControl import STEPControl_Reader
from OCP.TopExp import TopExp_Explorer
from OCP.TopAbs import TopAbs_SOLID,TopAbs_FACE,TopAbs_REVERSED,TopAbs_SHELL
from OCP.TopoDS import TopoDS
from OCP.BRepBndLib import BRepBndLib
from OCP.Bnd import Bnd_Box
from OCP.BRepGProp import BRepGProp
from OCP.GProp import GProp_GProps
from OCP.BRep import BRep_Tool
from OCP.BRepMesh import BRepMesh_IncrementalMesh
from OCP.TopLoc import TopLoc_Location
from motion import *
CAD=D/'cad'
def read(path):
    reader=STEPControl_Reader()
    reader.ReadFile(str(path))
    assert reader.TransferRoots()
    return reader.OneShape()
def items(s,k):
    it=TopExp_Explorer(s,k)
    while it.More():
        yield it.Current()
        it.Next()
def bbox(shape):
    b=Bnd_Box()
    BRepBndLib.AddOptimal_s(shape,b,False,False)
    limits=np.array([[pt.X(),pt.Y(),pt.Z()] for pt in (b.CornerMin(),b.CornerMax())])
    # The bounding box of a trimmed B-spline on P406 extends outside the trim.
    # Measure the actual support point using the distance to a plane beyond +X.
    if sum(1 for _ in items(shape,TopAbs_FACE))==764:
        from OCP.BRepExtrema import BRepExtrema_DistShapeShape
        from OCP.gp import gp_Pln,gp_Pnt,gp_Dir
        from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeFace
        plane=gp_Pln(gp_Pnt(3000.,0.,0.),gp_Dir(1.,0.,0.))
        face=BRepBuilderAPI_MakeFace(plane,-3000,3000,-3000,3000).Face()
        distance=BRepExtrema_DistShapeShape(shape,face)
        assert distance.IsDone()
        limits[1,0]=3000.-distance.Value()
    return limits
def volume(shape):
    props=GProp_GProps()
    BRepGProp.VolumeProperties_s(shape,props)
    return props.Mass()
def paths():
    return sorted(CAD.glob('*rev2*.STEP'))
def inspect():
    for path in paths()+[CAD/'IRB1600_X-145.STEP']:
        shape=read(path)
        print(path.name,bbox(shape).round(2).ravel())
        for j,solid in enumerate(items(shape,TopAbs_SOLID)):
            b=bbox(solid)
            print(j,b.mean(0).round(2),(b[1]-b[0]).round(2),round(volume(solid)))
if __name__=='__main__' and 'inspect' in __import__('sys').argv:inspect()


from OCP.BRepLib import BRepLib_ToolTriangulatedShape
from cad_split import split
from OCP.BRepCheck import BRepCheck_Analyzer
import csv
names=[
['底座总成','底座限位件','底座定位销'],
['肩部侧板 A','肩部限位件','肩部侧板 B','回转座总成'],
['大臂限位件','大臂总成'],
['肘部总成'],
['前臂筒体','侧面塞件','前臂连接件','腕部螺钉','腕部垫片','腕部叉架','连接垫圈 A','连接螺钉 A','连接螺钉 B','连接螺钉 C','连接垫圈 B','连接垫圈 C'],
['腕部摆动体'],['工具法兰与轴']]
def xyz(a):return a.X(),a.Y(),a.Z()
def tess(solid):
    task=BRepMesh_IncrementalMesh(solid,.025,False,.085,True)
    assert task.IsDone()
    vertices=[]; normals=[]; triangles=[]; faces=0
    for item in items(solid,TopAbs_FACE):
        f=TopoDS.Face(item)
        loc=TopLoc_Location()
        t=BRep_Tool.Triangulation_s(f,loc)
        assert t is not None
        BRepLib_ToolTriangulatedShape.ComputeNormals_s(f,t)
        start=len(vertices)-1
        sense=f.Orientation()==TopAbs_REVERSED
        for i in range(1,t.NbNodes()+1):
            vertices.append(xyz(t.Node(i).Transformed(loc.Transformation())))
            normal=t.Normal(i).Transformed(loc.Transformation())
            if sense:normal.Reverse()
            normals.append(xyz(normal))
        for i in range(1,t.NbTriangles()+1):
            a,b,c=t.Triangle(i).Get()
            if sense:b,c=c,b
            triangles.append((start+a,start+b,start+c))
        faces+=1
    v,n,tri=np.array(vertices),np.array(normals),np.array(triangles,dtype=np.int32)
    a,b,c=v[tri].transpose(1,0,2)
    surface=np.cross(b-a,c-a)
    ok=np.linalg.norm(surface,axis=1)>1e-10
    return v,n,tri[ok],faces

def build():
    for num in [3820,3821]:
        with zipfile.ZipFile(CAD/f'{num}.zip') as z:
            for name in z.namelist():
                if name.endswith('.STEP') and 'space' not in name:
                    (CAD/Path(name).name).write_bytes(z.read(name))
    master=read(CAD/'IRB1600_X-145.STEP')
    full=list(items(master,TopAbs_SOLID))
    assert len(full)==24
    z=fk([90,0,0,0,0,0])[2]
    out={};records=[]
    split()
    for i,path in enumerate(paths()):
        parent='J'+str(i) if i else 'Bench'
        offset=z[parent][0]-ROOT if i else np.zeros(3)
        shapes=list(items(read(path),TopAbs_SOLID))
        assert len(shapes)==len(names[i])
        for j,solid in enumerate(shapes):
            code=f'P{i}{j+1:02d}'
            b=bbox(solid)
            reference=full[len(records)]
            delta=bbox(reference)-b
            if not records:shift=delta.mean(0)
            err=float(abs(delta-shift).max())
            vol=volume(solid)
            print('ALIGN',code,(delta-shift).round(5).ravel(),flush=True)
            assert err<.2 and abs(volume(reference)-vol)<max(.01,vol*1e-5),(code,err)
            valid=BRepCheck_Analyzer(solid).IsValid()
            v,n,tri,faces=tess(solid)
            out[code+'v']=v-offset
            out[code+'n']=n.astype('f4')
            out[code+'t']=tri
            info=dict(id=code,parent=parent,title=names[i][j],source=path.name,index=j+1,
                      center=(b.mean(0)-offset).round(6).tolist(),size=np.diff(b,axis=0)[0].round(6).tolist(),
                      volume_mm3=round(vol,4),faces=faces,triangles=len(tri),valid=valid,reference_error_mm=err)
            records.append(info)
            print('BODY',code,len(tri),valid,round(err,6),flush=True)
    (CAD/'bodies.json').write_text(json.dumps(records,indent=2,ensure_ascii=False),encoding='utf8')
    with (CAD/'BOM.csv').open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.writer(f);w.writerow(['实体编号','运动组','识别名（非订货名）','原始文件','实体顺序','X mm','Y mm','Z mm','体积 mm³','曲面数','三角形','整机包围盒偏差 mm','OCC 实体校验'])
        for x in records:w.writerow([x['id'],x['parent'],x['title'],x['source'],x['index'],*x['size'],x['volume_mm3'],x['faces'],x['triangles'],x['reference_error_mm'],x['valid']])
    np.savez_compressed(CAD/'bodies.npz',**out)
    print('TOTAL',len(records),sum(x['triangles'] for x in records),sum(x['faces'] for x in records),'OFFSET',shift)
if __name__=='__main__' and 'inspect' not in __import__('sys').argv:build()
