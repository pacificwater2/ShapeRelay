"""Dynamic workpiece. Only the five gripper collision proxies receive kinematic writes."""
from motion import *
import ovstage as ov
from ovphysx import PhysX
from ovphysx.types import SimObjectType
from ovphysx.samples.python_samples.kinematic_support import attach_scene
from contextlib import ExitStack
HZ=120
def mat(p,R,size):
    m=np.eye(4)
    m[:3,:3]=np.diag(np.array(size)/1000)@R.T
    m[3,:3]=p/1000
    return m
def fingers(q,g):
    return {k:mat(p,r,size) for k,p,r,size in boxes(fk(q,g)[2])}
def write_scene():
    src=['''#usda 1.0
(
    defaultPrim = "World"
    metersPerUnit = 1
    upAxis = "Z"
    kilogramsPerUnit = 1
)
def Xform "World" {
    def PhysicsScene "Scene" {
        vector3f physics:gravityDirection = (0,0,-1)
        float physics:gravityMagnitude = 9.81
    }
    def Material "Grip" (prepend apiSchemas=["PhysicsMaterialAPI"]) {
        float physics:staticFriction = 0.85
        float physics:dynamicFriction = 0.75
        float physics:restitution = 0
    }''']
    def box(name,m,mode):
        schemas=['PhysicsCollisionAPI','MaterialBindingAPI']
        attrs=''
        if mode:
            schemas+=['PhysicsRigidBodyAPI','PhysicsMassAPI','PhysxRigidBodyAPI']
            attrs='float physics:mass = 1.25\n        float physxRigidBody:sleepThreshold = 0'
        if mode==2: attrs+='\n        bool physics:kinematicEnabled = true'
        matrix='('+','.join('('+','.join(map(str,row))+')' for row in m)+')'
        import json
        src.append(f'''    def Cube "{name}" (prepend apiSchemas={json.dumps(schemas)}) {{
        {attrs}
        rel material:binding:physics = </World/Grip>
        double size = 1
        matrix4d xformOp:transform = {matrix}
        uniform token[] xformOpOrder = ["xformOp:transform"]
    }}''')
    for name,m in fingers(ik(HOME),OPEN).items(): box(name,m,2)
    box('Payload',mat(A,np.eye(3),(128,128,128)),1)
    box('Floor',mat(np.array([0,0,-20]),np.eye(3),(2050,1880,40)),0)
    for k,p in enumerate([A,B]):
        box(f'Seat{k}',mat(np.array([*p[:2],107]),np.eye(3),(82,154,58)),0)
        box(f'Plinth{k}',mat(np.array([*p[:2],39]),np.eye(3),(330,296,78)),0)
    path=D/'contacts.usda'
    path.write_text('\n'.join(src+['}']),encoding='utf8')
    return path


class Contact:
    def __init__(self):
        self.ph=PhysX()
        self.s=attach_scene(self.ph,D/'contacts.usda')
        self.ph.wait_all()
        self.stack=ExitStack()
        paths=self.stack.enter_context(ov.PathDictionary(self.s))
        self.handle=paths.intern_path('/World/Payload')
        self.queries={}
        for k in fingers(ik(HOME),OPEN):
            pl=self.stack.enter_context(paths.create_path_list_from_strings(['/World/'+k]))
            self.queries[k]=self.stack.enter_context(self.s.query_from_path_list(pl))
        self.n=1
        for _ in range(16):self.ph.step_sync(1/HZ)
    def read(self):
        with self.ph.read_sync(SimObjectType.RIGID_BODY,['position','orientation'],prim_paths=[self.handle]) as state:
            x,q=sorted([a.numpy().flatten().copy() for group in state.groups for a in group.tensors],key=len)
            return np.r_[1000*x,q].tolist()
    def step(self,q,g):
        self.n+=1
        for k,m in fingers(q,g).items():
            for a in ('omni:xform','omni:fabric:worldMatrix'):
                self.s.write_attribute(self.queries[k],a,self.n,m[None,:,:],is_array=False,semantic=ov.AttributeSemantic.MATRIX).wait()
        self.s.advance_write_floor(self.n).wait()
        self.ph.wait_task(self.ph.update_from_ovstage(self.n,self.n))
        self.ph.step_sync(1/HZ)
    def close(self):
        self.stack.close()
        self.ph.wait_task(self.ph.detach_ovstage())
        self.s.destroy()
        self.ph.destroy()
def test():
    write_scene()
    sim=Contact()
    try:
        q,g=ik(HOME),OPEN
        rows=[]
        for name in ['抓取','B','放下','抓取','A','放下']:
            for q,g in action(q,g,name):
                sim.step(q,g)
                rows.append([*q,g,*sim.read()])
            pos=np.array(sim.read()[:3])
            print(name,pos,flush=True)
            dest=(A if fk(q,g)[0][0]>0 else B).copy()
            if g==CLOSED:dest[2]+=267
            assert np.linalg.norm(pos-dest)<4
        np.savetxt(D/'test_cycle.csv',rows,delimiter=',',header='J1,J2,J3,J4,J5,J6,gap,x,y,z,qx,qy,qz,qw',comments='')
    finally:sim.close()
if __name__=='__main__':
    import sys,json
    PhysX.set_cpu_mode(True)
    if '--serve' in sys.argv:
        sim=Contact()
        try:
            print('BODY'+json.dumps(sim.read()),flush=True)
            for line in sys.stdin:
                rows=json.loads(line)
                if rows=='reset':
                    sim.close()
                    sim=Contact()
                else:
                    for q,g in rows:sim.step(q,g)
                print('BODY'+json.dumps(sim.read()),flush=True)
        finally:sim.close()
    else:test()
