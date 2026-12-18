"""Validate local transforms against the pinned ROS-Industrial xacro independently of IK."""
from motion import *
from pxr import Usd,UsdUtils,UsdGeom
import json,xml.etree.ElementTree as ET,re
robot=ET.parse(D/'source/irb1600_10_145_macro.xacro')
joints=[e for e in robot.iter('joint') if e.get('type')=='revolute']
assert len(joints)==6
def vec(tag):return np.fromstring(tag.get('xyz'),sep=' ')
def num(s):return float(re.search(r'radians\((.*?)\)',s).group(1))
offsets=[]
for i,jo in enumerate(joints):
    limit=jo.find('limit')
    assert [num(limit.get(k)) for k in ['lower','upper','velocity']]==[*LIM[i],RATE[i]]
    offsets.append((1000*vec(jo.find('origin')),vec(jo.find('axis'))))
rows=np.loadtxt(D/'test_cycle.csv',delimiter=',',skiprows=1)
peak=np.max(np.abs(np.diff(rows[:,:6],axis=0)),axis=0)*120
assert np.all(peak<RATE+.01)
reference=0
for row in rows[::4]:
    q=row[:6]
    p,r,f=fk(q,row[6])
    o=ROOT.copy()
    M=np.array([[0.,1.,0.],[-1.,0.,0.],[0.,0.,1.]])
    for j,(v,u) in enumerate(offsets):
        o+=M@v
        a,b,c=u
        K=np.array([[0,-c,b],[c,0,-a],[-b,a,0]])
        t=np.deg2rad(q[j])
        M=M@(np.eye(3)+np.sin(t)*K+(1-np.cos(t))*(K@K))
        pos,orient=f['J'+str(j+1)]
        reference=max(reference,np.linalg.norm(o-pos))
        assert np.linalg.norm(M-orient)<1e-7
    assert np.linalg.norm(o+M[:,0]*TOOL-p)<1e-5
assert reference<.001
print('Samples',len(rows),'ROS check mm',reference,'Speed peaks',peak)
for file in ('Assembly.usd','IRB1600.usd','live.usd'):
    s=Usd.Stage.Open(str(D/file))
    assert UsdGeom.GetStageMetersPerUnit(s)==1
    assert all(s.GetPrimAtPath('/World/Model/'+name+'/Casting') for name in ('Bench','J1','J2','J3','J4','J5','J6'))
    layers,assets,missing=UsdUtils.ComputeAllDependencies(str(D/file))
    assert len(layers)==1 and not assets and not missing
    print(file,len([p for p in s.Traverse() if p.IsA(UsdGeom.Mesh)]))
print('PASS')
