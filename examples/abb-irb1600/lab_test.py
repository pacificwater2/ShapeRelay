"""Offline regression for geometry, dynamics, interlocks and PhysX transfer."""
from control import *
from drives import Drives
import itertools

def verify_dynamics():
    d=Drives()
    rng=np.random.default_rng(4)
    worst=np.zeros(3)
    def potential(q):
        f=fk(np.degrees(q))[2]
        U=0.
        for k in range(7+int(held)):
            p,r=f['J'+str(min(k+1,6))]
            U+=d.mass[k]*9.81*(p[2]*.001+(r@d.com[k])[2])
        return U
    for held in (True,False):
        for _ in range(20):
            q=rng.uniform(*LIM.T)
            f=fk(q)[2]
            v=rng.normal(size=6)
            a=rng.normal(size=6)
            z=np.zeros(6)
            M=d.matrix(f,held)
            assert np.linalg.eigvalsh(M).min()>0
            diff=d.torque(f,v,a,held)-d.torque(f,v,z,held)-M@a
            h=1e-5
            R=np.radians(q)
            grad=np.array([(potential(R+h*e)-potential(R-h*e))/(2*h) for e in np.eye(6)])
            static=d.torque(f,z,z,held)
            dM=(d.matrix(fk(np.degrees(R+h*v))[2],held)-d.matrix(fk(np.degrees(R-h*v))[2],held))/(2*h)
            power=(d.torque(f,v,z,held)-static-d.visc*v)@v-.5*v@dM@v
            worst=np.maximum(worst,[max(abs(diff)),max(abs(static-grad)),abs(power)])
    print('40 states: inertia, gravity and velocity power max errors',worst)
    assert max(worst)<1e-6

def regression(s):
    def run(key):
        s.do(key)
        assert s.queue,(key,s.note)
        before=s.step
        while s.queue:s.tick(1)
        assert s.ready,s.fault
        return s.step-before
    def recover():
        s.button('安全复位')
        assert not s.fault and not s.ready
        s.button('使能')
        assert s.ready and not s.queue and not s.pulse and s.target is None
    def blocked():
        q=s.q.copy()
        for key in ('抓取','A','合爪','复位','继续','停止'):s.do(key)
        s.goal(ik(HOME));s.pose(HOME);s.impulse(0,1)
        s.tick(8)
        assert not s.ready and not s.queue and s.target is None and not s.pulse and np.array_equal(q,s.q)
    blocked()
    s.button('使能')
    assert s.ready
    print(len(s.mesh.pairs),'mesh pairs')
    assert len(s.mesh.pairs)==58
    test=np.array([0,-55,-235,0,100,0])
    hits=list(s.mesh.hits(guard(test,OPEN),s.body))
    print('folded pose:',hits)
    assert ('J1','J4') in hits
    q=s.q.copy();q[1]=-85
    assert ('J1','J2') in list(s.mesh.hits(fk(q)[2],s.body))
    q=s.q.copy();q[1]=60
    assert ('Cell','Tool') in list(s.mesh.hits(fk(q)[2],s.body))
    lengths={}
    for key in ('抓取','B','放下','抓取','A','放下'):
        n=run(key)
        lengths[key]=n
        print(key,n,'body',s.body[:3])
        station=A if s.q[0]>0 else B
        assert np.linalg.norm(s.body[:3]-station-[0,0,267 if s.held else 0])<1
    assert s.step==1842
    s.do('抓取');s.tick(32)
    s.button('急停');blocked()
    s.button('安全复位');s.button('使能');blocked()
    s.button('防护门');s.button('释放');s.button('安全复位');blocked()
    s.button('防护门');s.button('使能');blocked()
    recover()
    s.do('复位')
    s.goal(s.q+[8,0,0,0,0,0]);s.tick(16)
    s.button('防护门');blocked()
    s.button('防护门');blocked()
    recover()
    s.do('复位')
    for name,reason in (('碰撞测试','J1 × J4'),('过载测试','过载')):
        s.button(name)
        assert reason in s.fault
        blocked();recover()
    for key in ('超速','过载','作业区','数据无效'):
        orig=s.q.copy();q=orig.copy()
        if key=='超速':q[1]+=2.
        if key=='过载':s.drive.limit[1]=1
        if key=='作业区':s.drive.hi[0]=519
        if key=='数据无效':q[1]=np.nan
        s.queue.append((q,s.g))
        s.tick(1)
        print('injected',s.fault)
        assert key in s.fault and np.array_equal(orig,s.q)
        s.drive=Drives()
        recover()
    # Exercise collision rejection through a real ramped approach.
    q=s.q.copy();q[1]=-85
    s.goal(q)
    for _ in range(650):
        if not s.ready:break
        s.tick(1)
    print('jog stopped',s.q,s.fault)
    assert '自碰撞' in s.fault and s.q[1]>-85
    recover()
    s.do('复位')
    for j in range(6):
        q=s.q.copy()
        s.impulse(j,1 if j%2==0 else -1)
        s.tick(60)
        print('pulse',j+1,'deg',np.round(s.q-q,4))
        assert (s.q[j]-q[j])*(1 if j%2==0 else -1)>.25
        s.tick(230)
        assert s.ready and not s.pulse and max(abs(s.q-q))<.001
    s.do('复位')
    s.button('限速')
    assert run('抓取')==4*lengths['抓取'] and s.held
    assert run('B')==4*lengths['B'] and s.held
    assert run('放下')==4*lengths['放下'] and np.linalg.norm(s.body[:3]-B)<1
    print('reduced speed transfer',s.body[:3])
    print('PASS',s.path)

if __name__=='__main__':
    verify_dynamics()
    sim=Simulation()
    try:regression(sim)
    finally:sim.close()
