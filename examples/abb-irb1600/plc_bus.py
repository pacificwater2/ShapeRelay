"""Local Modbus TCP robot station. Network threads never call simulation methods."""
import secrets
from threading import Lock
from time import monotonic
from pyModbusTCP.server import ModbusServer,DataHandler,DataBank,EXP_DATA_ADDRESS,EXP_DATA_VALUE,EXP_NONE
from motion import A,B,fk,np
from plc_scan import PORT,HOST,IDENT,COMMANDS,BASE,COUNT,TIMEOUT

class Registers(DataHandler):
    def __init__(self):
        super().__init__(DataBank(virtual_mode=True))
        self.lock=Lock()
        self.epoch=secrets.randbelow(65535)+1
        self.words=[0]*COUNT
        self.clear()

    def clear(self):
        with self.lock:
            self.epoch=self.epoch%65535+1
            self.owner=None
            self.last=0.
            self.heartbeat=0
            self.seq=self.code=0
            self.pending=None
            self.words=[0]*COUNT

    def read_h_regs(self,address,count,srv_info):
        i=address-BASE
        if srv_info.recv_frame.mbap.unit_id!=1 or i<0 or i+count>COUNT:
            return self.Return(EXP_DATA_ADDRESS)
        with self.lock:return self.Return(EXP_NONE,self.words[i:i+count])

    def write_h_regs(self,address,words_l,srv_info):
        if srv_info.recv_frame.mbap.unit_id!=1 or address!=0 or len(words_l)!=4 or srv_info.recv_frame.pdu.func_code!=16:
            return self.Return(EXP_DATA_ADDRESS)
        epoch,hb,seq,code=words_l
        now=monotonic()
        client=(srv_info.client.address,srv_info.client.port)
        with self.lock:
            if not hb or epoch!=self.epoch or not self.words[0]:
                return self.Return(EXP_DATA_VALUE)
            if self.owner!=client and self.owner is not None and now-self.last<TIMEOUT:
                return self.Return(6)
            if code:
                if code not in COMMANDS or not seq or not self.words[2]:
                    return self.Return(EXP_DATA_VALUE)
                if (seq,code)!=(self.seq,self.code):
                    if seq!=self.seq%65535+1:return self.Return(EXP_DATA_VALUE)
                    if self.pending or (self.words[5]==1 and code!=7) or self.words[4]!=self.seq:return self.Return(6)
                    self.pending=(seq,code,now)
                    self.seq,self.code=seq,code
            elif seq:return self.Return(EXP_DATA_VALUE)
            self.owner=client
            if hb!=self.heartbeat:self.last=now
            self.heartbeat=hb
        return self.Return(EXP_NONE)

class Station:
    def __init__(self,s,port=PORT):
        self.s=s
        self.reg=Registers()
        self.server=ModbusServer(host=HOST,port=port,no_block=True,data_hdl=self.reg)
        self.reset()
        self.server.start()

    def reset(self):
        self.reg.clear()
        self.ack=self.state=self.code=0
        self.was_ready=self.s.ready
        self.since=monotonic()
        self.publish()

    def stop(self):
        if self.s.ready:self.s.do('停止')
        self.reset()

    def close(self):
        self.stop()
        self.server.stop()

    def publish(self):
        s=self.s
        station={'A':1,'B':2}.get(s.where(),0)
        seat=next((i for i,x in enumerate((A,B),1) if not s.held and np.linalg.norm(s.body[:3]-x)<6),0)
        # All signed telemetry is encoded as two's complement, tenths of a unit.
        data=np.r_[fk(s.q,s.g)[0],s.q,s.tau,s.body[:3]]
        telemetry=[int(v)&65535 for v in np.clip(np.rint(10*data),-32768,32767)]
        r=self.reg
        with r.lock:
            r.words=[IDENT,r.epoch,int(s.ready),r.heartbeat,self.ack,self.state,self.code,
                     int(bool(s.fault)),int(s.estop),int(s.door),int(s.held),station,seat,
                     round(s.g*10),*telemetry]
            assert len(r.words)==COUNT

    def poll(self):
        s,r=self.s,self.reg
        if s.ready!=self.was_ready:self.reset()
        now=monotonic()
        with r.lock:
            cmd=r.pending
            r.pending=None
            expired=now-(r.last or self.since)>TIMEOUT
        if s.ready and (expired or (cmd and now-cmd[2]>TIMEOUT)):
            s.trip('PLC 心跳或命令超时')
            self.reset()
            return True
        if self.state==1 and not s.queue:
            self.state=2 if s.ready else 3
            s.record(f'PLC 结束 {self.ack} / {self.code}')
        if cmd and s.ready:
            self.ack,self.code,_=cmd
            name=COMMANDS[self.code]
            s.do(name)
            self.state=2 if self.code==7 else 1 if s.queue else 3
            s.record(f'PLC 接收 {self.ack} / {self.code}')
        self.publish()
        return bool(cmd)
