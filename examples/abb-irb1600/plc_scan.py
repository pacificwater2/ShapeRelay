"""Virtual PLC. Reads its process image and sends commands only over Modbus TCP."""
from threading import Lock,Thread,Event
from time import monotonic
from pyModbusTCP.client import ModbusClient

HOST,PORT='127.0.0.1',1502
IDENT,BASE,COUNT=0x1600,100,32
SCAN,TIMEOUT=.05,1.5
COMMANDS={1:'A',2:'B',3:'抓取',4:'放下',5:'张开',6:'合爪',7:'停止'}
def signed(w):return (w-65536 if w>=32768 else w)/10

class VirtualPLC:
    def __init__(self,port=PORT,observer=False):
        self.observer=observer
        self.last_echo=self.echo=0
        self.client=ModbusClient(host=HOST,port=port,unit_id=1,timeout=.3,auto_open=True)
        self.halt=Event()
        self.lock=Lock()
        self.connected=True
        self.feedback=None
        self.scans=self.hb=self.cycles=0
        self.msg='连接中'
        self.program=[]
        self.step=0
        self.seq=0
        self.epoch=0
        self.requested=None
        self.online=False
        self.worker=Thread(target=self.loop,daemon=True,name='Virtual PLC')
        self.worker.start()

    def close(self):
        self.halt.set()
        self.worker.join(2)
        self.client.close()

    def view(self):
        with self.lock:
            return (self.online,self.connected,self.feedback,self.msg,self.step,
                    len(self.program),self.cycles,self.scans)

    def request(self,mode):
        with self.lock:
            if self.observer:return
            if mode=='link':
                self.connected=not self.connected
                self.cancel('重新连接中' if self.connected else '已断开，等待联锁')
                return
            if not self.online or not self.feedback or not self.feedback[2]:
                self.msg='请先连接并使能'
            elif mode=='stop' or not (self.program or self.requested):
                self.requested=mode

    def cancel(self,msg):
        self.requested=None
        self.program=[]
        self.seq=self.step=0
        self.msg=msg

    def plan(self,mode,w):
        if mode=='stop':return [7]
        if mode=='step':
            if w[10]:
                return [4] if w[11]==self.dest else [self.dest]
            if w[13]<1750:return [5]
            if w[12]:
                self.dest=3-w[12]
                return [3 if w[11]==w[12] else w[12]]
        if mode in ('one','round') and w[12] and not w[10]:
            origin=w[12]
            self.dest=3-origin
            first=([5] if w[13]<1750 else [])+([origin] if w[11]!=origin else [])
            return first+[3,self.dest,4]+([3,origin,4] if mode=='round' else [])
        return []

    def logic(self,w):
        now=monotonic()
        if self.epoch!=w[1]:
            self.epoch=w[1]
            self.dest=3-w[11] if w[11] else 2
            self.cancel('等待指令')
        if not w[2]:
            self.cancel('联锁已触发' if w[7] else '请点右上角使能')
            return 0,0
        if self.requested:
            mode,self.requested=self.requested,None
            self.program=self.plan(mode,w)
            self.step=self.seq=0
            if not self.program:
                self.cancel('请用单步完成动作或重置场景')
                return 0,0
        if not self.program:return 0,0
        cmd=self.program[self.step]
        if self.seq:
            if now-self.started>60:
                self.cancel('动作超时，已请求停止')
                return w[4]%65535+1,7
            if w[4]!=self.seq or w[5]==1:return 0,0
            if w[5]!=2 or w[6]!=cmd:
                self.cancel('动作被拒绝，请检查姿态')
                return 0,0
            if cmd==3:
                if not w[10]:
                    self.cancel('未夹到工件，流程终止')
                    return 0,0
                self.dest=3-w[11]
            if cmd in (1,2) and (w[11]!=cmd or self.carrying and not w[10]):
                self.cancel('未到位或工件脱落')
                return 0,0
            if cmd==4:
                if w[10] or not w[12] or w[11]!=w[12]:
                    self.cancel('工件未落座')
                    return 0,0
                self.cycles+=1
            self.step+=1
            self.seq=0
            if self.step==len(self.program):
                self.cancel('已停止' if cmd==7 else '执行完成')
                return 0,0
            cmd=self.program[self.step]
        if cmd==3 and (not w[12] or w[12]!=w[11]) or cmd==4 and (not w[10] or not w[11]):
            self.cancel('工位或夹持条件不满足')
            return 0,0
        self.seq=w[4]%65535+1
        self.carrying=bool(w[10])
        self.started=now
        self.msg=COMMANDS[cmd]+(' 台' if cmd in (1,2) else '')
        return self.seq,cmd

    def scan(self):
        with self.lock:
            if not self.connected:
                self.client.close()
                self.online=False
                self.feedback=None
                return
        w=self.client.read_holding_registers(BASE,COUNT)
        with self.lock:
            if not self.connected:return
            if not w or w[0]!=IDENT:
                self.cancel('等待工作站')
                self.online=False
                self.feedback=None
                return
            self.feedback=tuple(w)
            self.scans+=1
            if self.observer:
                self.online=True
                if w[3]!=self.echo:
                    self.last_echo=monotonic()
                    self.echo=w[3]
                self.msg='外部 PLC 扫描中' if self.echo and monotonic()-self.last_echo<TIMEOUT else '等待外部 PLC 心跳'
                return
            self.hb=self.hb%65535+1
            seq,cmd=self.logic(w)
        ok=self.client.write_multiple_registers(0,[w[1],self.hb,seq,cmd])
        with self.lock:
            self.online=ok
            if not ok:self.cancel('写入被拒绝，等待同步')

    def loop(self):
        while not self.halt.is_set():
            t=monotonic()
            self.scan()
            self.halt.wait(max(0.,SCAN-monotonic()+t))
