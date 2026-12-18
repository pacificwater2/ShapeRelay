"""Operator panel rendered in the existing RTX viewer. Values come from FC03."""
from plc_scan import COMMANDS,signed,VirtualPLC
from plc_bus import Station,ModbusServer
import time,sys
BG='#11171e'; PANEL='#19212a'; SURF='#273441'; WHITE='#f1f5f9'; FADE='#a1b3c7'
TEAL='#4ce0c7'; AMBER='#ffbf57'; RED='#ff7768'

class PLCPanel:
    station=plc=None
    next_refresh=0
    def switch_plc(self):
        self.drag=None
        self.message=''
        s=self.sim
        if self.station:
            self.close_plc()
            s.note='已切换为手动操作'
        else:
            if s.queue or s.pulse or s.target is not None:
                s.note='请先按 Esc 停止当前动作'
                self.overlay()
                return
            try:
                self.station=Station(s)
                self.plc=VirtualPLC(observer='--external' in sys.argv)
                s.note=''
            except ModbusServer.NetworkError:
                s.note='本机端口 1502 无法监听，请检查是否已打开另一工作站'
        self.overlay()

    def close_plc(self):
        if self.plc:
            self.plc.close()
            self.plc=None
        if self.station:
            self.station.close()
            self.station=None

    def plc_panel(self):
        online,connected,w,msg,step,n,total,scans=self.plc.view()
        w=w if w and online else None
        ok=bool(w and w[2])
        tone=TEAL if online else RED
        self.text(1088,91,'外部 PLC 监视' if self.plc.observer else '虚拟 PLC',22,WHITE,'w',True)
        self.circle(1312,91,4,tone)
        self.text(1396,91,'在线' if online else '已断开',15,tone,'e',True)
        self.text(1088,123,'Modbus TCP    127.0.0.1:1502',15,FADE,'w',False,True)
        self.rect(1088,146,308,82,BG)
        self.rect(1088,146,4,82,TEAL if ok else AMBER)
        self.text(1105,169,f'第 {step+1} / {n} 步' if n else '顺序控制',14,FADE)
        self.text(1380,169,f'累计搬运  {total} 次',14,FADE,'e')
        self.text(1105,201,msg,16,TEAL if ok else AMBER,'w',True)
        def send(mode):
            self.plc.request(mode)
            self.overlay()
        if self.plc.observer:
            self.text(1088,260,'本机 Modbus TCP 服务端',17,WHITE)
            self.text(1088,292,'读 40101–40132   /   写 40001–40004',15,FADE)
            self.text(1088,322,'内置 PLC 只读，指令来自外部客户端',15,FADE)
            self.button(1088,346,308,37,'本地停止并撤销使能',lambda:self.interlock('使能') if self.sim.enabled else None,'#502e34',RED,15)
        else:
            self.button(1088,243,308,47,'执行单步    [ 空格 ]',lambda:send('step'),TEAL if ok and not n else SURF,BG if ok and not n else FADE,17)
            self.button(1088,298,150,40,'搬运一次',lambda:send('one'))
            self.button(1246,298,150,40,'往返一次',lambda:send('round'))
            self.button(1088,346,150,37,'PLC 停止',lambda:send('stop'),'#502e34','#ffb4aa',15)
            self.button(1246,346,150,37,'断线测试' if connected else '重新连接',lambda:send('link'),SURF,AMBER,15)
        self.text(1088,418,'寄存器监视',18,WHITE,'w',True)
        self.text(1396,418,'FC03   /   50 ms',14,FADE,'e',False,True)
        def row(i,addr,name,value):
            y=458+i*32
            if i%2==0:self.rect(1088,y-15,308,30,BG)
            self.text(1096,y,str(40101+addr),14,FADE,'w',False,True)
            self.text(1160,y,name,14,FADE)
            self.text(1386,y,str(value) if w else '—',15,WHITE,'e',True)
        vals=w or [0]*32
        row(0,3,'心跳',vals[3])
        row(1,4,'应答序号',vals[4])
        row(2,5,'动作状态',['空闲','执行中','完成','拒绝'][vals[5]])
        row(3,6,'最近命令',COMMANDS.get(vals[6],'—'))
        row(4,7,'联锁故障','已锁定' if vals[7] else '无')
        row(5,10,'夹持传感器','有工件' if vals[10] else '空')
        row(6,11,'夹爪位置',['工位外','A 台','B 台'][vals[11]])
        row(7,12,'工件落座',['未落座','A 台','B 台'][vals[12]])
        row(8,16,'TCP 高度',f'{signed(vals[16]):.1f} mm')
        self.button(1088,754,150,42,'重置场景',lambda:self.do('复位'),size=15)
        self.button(1246,754,150,42,'切回手动',self.switch_plc,size=15)
        self.text(1088,824,'Esc 本地停止    ·    F12 仿真急停',14,FADE)
        self.next_refresh=time.monotonic()+.2
