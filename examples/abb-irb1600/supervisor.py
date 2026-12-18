"""Local simulation interlocks. No safety-rated or physical I/O."""
from drives import Drives
from transmission import states
from collision import MeshCheck
from motion import *
from datetime import datetime
import csv

class Supervisor:
    def setup(self):
        self.mesh=MeshCheck()
        self.drive=Drives()
        self.estop=self.door=self.enabled=self.slow=False
        self.fault=''
        self.step=0
        self.pulse=None
        self.extra=0.
        folder=D/'logs'
        folder.mkdir(exist_ok=True)
        self.path=folder/(datetime.now().strftime('%Y%m%d-%H%M%S-%f')+'.csv')
        self.stream=self.path.open('w',encoding='utf-8-sig',newline='')
        self.writer=csv.writer(self.stream)
        self.writer.writerow(['time','step','event','enabled','door_open','estop','slow','held','gap_mm','tcp_mm_s','pulse_joint','pulse_Nm',
            *[f'J{i}_{u}' for u in ['deg','deg_s','Nm'] for i in range(1,7)],
            *[f'M{i}_{u}' for u in ['deg','rpm','Nm','A_equiv','W'] for i in range(1,7)]])
    def record(self,event=''):
        self.writer.writerow([datetime.now().isoformat(timespec='milliseconds'),self.step,event,self.enabled,
            self.door,self.estop,self.slow,self.held,round(self.g,3),round(self.speed,3),
            self.pulse[1]+1 if self.pulse else '',round(self.extra,6),
            *np.round(np.r_[self.q,np.degrees(self.v),self.tau],5),
            *np.round(np.concatenate(states(self.q,self.v,self.tau)),6)])
        if event or self.step%60==0:self.stream.flush()
    @property
    def ready(self):return self.enabled and not (self.fault or self.estop or self.door)
    @property
    def status(self):
        if self.estop:return '请先释放急停'
        if self.door:return '请先关闭防护门'
        if self.fault:return '请检查故障并安全复位'
        if not self.enabled:return '请点击「使能」'
        return '运行许可'
    def idle(self):
        self.v=np.zeros(6)
        self.speed=0.
        self.tau=self.drive.torque(fk(self.q)[2],self.v,self.v,self.held)
    def cancel(self):
        self.pulse=None
        self.extra=0.
        self.target=None
        self.queue.clear()
        self.paused=False
        self.task=''
        self.settle=0
        self.idle()
    def trip(self,why):
        self.cancel()
        self.enabled=False
        self.fault=why
        self.note=why+'    ·    '+self.status
        self.record(why)
    def permitted(self):
        if self.ready:return True
        self.note=self.status
        return False
    def monitor(self,q,g,body):
        if np.shape(q)!=(6,) or np.shape(body)!=(7,) or not np.isfinite(np.r_[q,g,body]).all() or np.linalg.norm(body[3:])<1e-6:
            raise ValueError('反馈数据无效')
        if not CLOSED<=g<=OPEN:raise ValueError('开度越界')
        f=guard(q,g)
        hit=next(self.mesh.hits(f,body),None)
        if hit:
            why='外部干涉' if set(hit)&{'Cell','Load'} else '自碰撞'
            raise ValueError(why+'  '+' × '.join(hit))
        p=f['J6'][0]+TOOL*f['J6'][1][:,0]
        if (p<self.drive.lo).any() or (p>self.drive.hi).any():raise ValueError('TCP 超出作业区')
        return f,p
    def effort(self,tau):
        if not np.isfinite(tau).all():raise ValueError('力矩计算无效')
        ratio=np.abs(tau)/self.drive.limit
        j=np.argmax(ratio)
        if ratio[j]>1:raise ValueError(f'J{j+1} 过载 {tau[j]:+.1f} / {self.drive.limit[j]:g} Nm')
    def button(self,name):
        self.note=''
        if name=='急停':
            self.estop=True
            self.trip('急停已锁存')
            return
        if name=='释放':self.estop=False
        elif name=='防护门':
            self.door=not self.door
            if self.door:
                self.trip('防护门打开')
                return
        elif name=='安全复位':
            if not self.estop and not self.door and not self.enabled:
                self.cancel()
                try:
                    self.monitor(self.q,self.g,self.body)
                    self.effort(self.tau)
                except ValueError as err:
                    self.trip(str(err))
                    return
                self.fault=''
        elif name=='使能':
            if not (self.fault or self.door or self.estop):
                self.cancel()
                try:
                    self.monitor(self.q,self.g,self.body)
                    self.effort(self.tau)
                except ValueError as err:
                    self.trip(str(err))
                    return
                self.enabled=not self.enabled
        elif name=='限速':
            self.cancel()
            self.slow=not self.slow
        elif name in ('碰撞测试','过载测试'):
            if not self.permitted():return
            self.cancel()
            try:
                if name=='碰撞测试':
                    self.monitor(np.array([0,-55,-235,0,100,0]),OPEN,np.r_[A,0.,0,0,1.])
                else:
                    demand=self.tau.copy()
                    demand[1]=self.drive.limit[1]*1.1
                    self.effort(demand)
            except ValueError as err:
                self.trip('测试 · '+str(err))
                return
            self.trip('自检未触发')
            return
        self.note=self.status
        self.record(name)
    def checked(self,q,g,command=None):
        v=np.radians(q-self.q)*120
        scale=.25 if self.slow else 1.
        if (abs(np.degrees(v))>RATE*scale+1e-5).any():raise ValueError('关节超速')
        f,p=self.monitor(q,g,self.body)
        speed=np.linalg.norm(p-fk(self.q)[0])*120
        if speed>self.drive.speed*scale+.001:raise ValueError(f'TCP 超速 {speed:.1f} mm/s')
        tau=self.drive.torque(f,v,(v-self.v)*120,self.held) if command is None else command
        self.effort(tau)
        return v,speed,tau
