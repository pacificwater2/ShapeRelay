"""Offline operator controls. This module only talks to the local PhysX child."""
import sys,subprocess,json,time
from collections import deque
from motion import *

from supervisor import Supervisor
class Simulation(Supervisor):
    def __init__(self):
        self.setup()
        self.log=(D/'contacts.log').open('w')
        self.child=subprocess.Popen([sys.executable,'-u','-X','utf8',D/'physics.py','--serve'],
            stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=self.log,cwd=D,
            creationflags=subprocess.CREATE_NO_WINDOW)
        self.reset(first=True)
    def send(self,data=None):
        if data is not None:
            self.child.stdin.write((json.dumps(data)+'\n').encode())
            self.child.stdin.flush()
        while True:
            row=self.child.stdout.readline()
            if not row:raise RuntimeError('PhysX 进程退出，详见 contacts.log')
            if row.startswith(b'BODY'):return np.array(json.loads(row[4:]))
    def reset(self,first=False):
        if not first and not self.permitted():return
        self.pulse=None
        self.extra=0.
        self.queue=deque()
        self.q=ik(HOME)
        self.g=OPEN
        self.body=self.send(None if first else 'reset')
        self.settle=0
        self.target=None
        self.task=''
        self.paused=False
        self.history=[[*self.q,self.g,*self.body]]
        self.note=''
        self.version=1 if first else self.version+1
        self.idle()
        self.record('初始化' if first else '场景重置')
    def close(self):
        self.stream.close()
        self.child.stdin.close()
        try:self.child.wait(timeout=6)
        except subprocess.TimeoutExpired:self.child.kill();self.child.wait()
        self.log.close()
    @property
    def held(self):
        p,r,_=fk(self.q,self.g)
        return self.g<148 and np.linalg.norm(self.body[:3]-p)<16
    def where(self):
        p=fk(self.q,self.g)[0]
        for n,s in zip('AB',STATIONS):
            if np.linalg.norm(p[:2]-s[:2])<4:return n
        return None
    def next(self):
        if self.pulse:return '停止'
        if self.queue:return '继续' if self.paused else '暂停'
        station=self.where()
        if self.held:
            if station and station!=self.picked:return '放下'
            return 'B' if self.picked=='A' else 'A'
        if self.g<175:return '张开'
        for n,s in zip('AB',STATIONS):
            if np.linalg.norm(self.body[:3]-s)<6:
                return '抓取' if station==n else n
        return '复位'
    picked='A'
    def do(self,key):
        self.note=''
        if not self.permitted():return
        if key=='复位':
            self.reset()
            return
        if key=='停止':
            self.cancel()
            self.settle=100
            self.record(key)
            return
        if self.pulse:
            self.note='力矩点动中，按 Esc 取消'
            return
        if self.queue:
            if key in ('暂停','继续'):self.paused=not self.paused
            else:self.note='先按 Esc 停止当前动作'
            return
        if key=='抓取':self.picked=self.where() or 'A'
        self.cancel()
        self.task=key
        stretch=4 if self.slow else 1
        if key in ('合爪','张开'):
            end=OPEN if key=='张开' else CLOSED
            self.queue.extend((self.q.copy(),float(x)) for x in np.linspace(self.g,end,66*stretch+1))
        else:
            try:self.queue.extend(action(self.q,self.g,key,stretch))
            except ValueError as err:self.note=str(err); self.task=''
        self.record(key)
    def pose(self,p,r=DOWN):
        if not self.permitted() or self.pulse:return
        try:self.goal(ik(p,r,self.q))
        except ValueError as err:self.note=str(err);self.target=None;self.idle()
    def goal(self,q):
        if not self.permitted() or self.queue or self.pulse:return
        try:
            if np.shape(q)!=(6,) or not np.isfinite(q).all():raise ValueError('目标数据无效')
            guard(q,self.g)
            self.target=q.copy()
            self.note=''
        except ValueError as err:self.note=str(err);self.target=None;self.idle()
    def impulse(self,j,direction):
        if not self.permitted():return
        if self.queue or self.pulse or self.target is not None:
            self.note='请等当前动作结束'
            return
        self.cancel()
        self.pulse=(self.q.copy(),j,direction,0)
        self.note=f'J{j+1} 力矩点动，施加 0.5 秒脉冲后回位'
        self.record(self.note)
    def jog(self):
        delta=np.radians(self.target-self.q)
        # Damped tracking for streaming slider and Cartesian commands.
        factor=.25 if self.slow else 1.
        desired=delta*9
        cap=np.minimum(np.radians(RATE*.32),[.44,.44,.55,1.2,1.1,1.4])*factor
        desired/=max(1.,np.max(abs(desired)/cap))
        v=self.v+np.clip((desired-self.v)*.32,-.026,.026)
        if max(abs(delta))<.000025 and max(abs(v))<.001:
            q=self.target
            self.target=None
            return q
        return self.q+np.degrees(v)/120
    def tick(self,n):
        if self.paused or not self.ready:return False
        changed=False
        for _ in range(n):
            command=None
            if self.pulse:
                ref,j,direction,t=self.pulse
                try:
                    q,command,self.extra=self.drive.advance(self.q,self.v,self.held,ref,j,direction,t,self.slow)
                except np.linalg.LinAlgError:
                    self.trip('惯量矩阵求解失败')
                    return True
                self.pulse=(ref,j,direction,t+1)
                g=self.g
            elif self.queue:
                q,g=self.queue.popleft()
                if not self.queue:self.task=''
            elif self.target is not None:
                q=self.jog()
                g=self.g
            elif self.settle>0:
                self.settle-=1
                q,g=self.q,self.g
            else:break
            try:
                v,speed,tau=self.checked(q,g,command)
                body=self.send([[q.tolist(),float(g)]])
                if body.shape!=(7,) or not np.isfinite(body).all() or np.linalg.norm(body[3:])<1e-6:
                    raise ValueError('PhysX 反馈无效')
            except (ValueError,RuntimeError,OSError) as err:
                self.trip(str(err))
                return True
            if self.queue or self.target is not None or q is not self.q:self.settle=150
            self.v,self.speed,self.tau=v,speed,tau
            self.q,self.g,self.body=q,float(g),body
            self.step+=1
            self.record()
            if self.pulse and self.pulse[3]>=288:
                self.pulse=None
                self.note='力矩点动结束'
            changed=True
        if not changed:return False
        self.history.append([*self.q,self.g,*self.body])
        self.version+=1
        return True
    def frames(self):
        p,r,f=fk(self.q,self.g)
        f['Load']=(self.body[:3],quat(self.body[3:]))
        return f
    def save(self):
        name='pose-'+time.strftime('%Y%m%d-%H%M%S')+'-'+str(time.time_ns()%1000000)
        output=D/'saved'
        output.mkdir(exist_ok=True)
        path=output/(name+'.json')
        path.write_text(json.dumps({k:usd(*v).tolist() for k,v in self.frames().items()},indent=2))
        subprocess.run([D.parents[1]/'.model-env/Scripts/python.exe',D/'save.py',path,json.dumps(self.q.tolist())],check=True,creationflags=subprocess.CREATE_NO_WINDOW)
        return path.with_suffix('.usd')
