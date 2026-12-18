"""Local replay and an independent, manually operated simulation workcell."""
import tkinter as tk
from PIL import ImageTk,Image
from control import *
from rtx import Engine,look
from types import SimpleNamespace
from plc_panel import PLCPanel
from joint_view import JointView
from demo_view import DemoView
BG='#11171e'; PANEL='#19212a'; SURF='#273441'; WHITE='#f1f5f9'; FADE='#a1b3c7'
TEAL='#4ce0c7'; AMBER='#ffbf57'; RED='#ff7768'
class Viewer(DemoView,JointView,PLCPanel):
    def __init__(self,w,presentation=False):
        self.init_demo(presentation)
        self.w=w
        w.title('ShapeRelay    /    ABB IRB 1600-10/1.45    ·    交互仿真')
        w.configure(bg=BG)
        self.scale=min(1.12,(w.winfo_screenwidth()-66)/1420,(w.winfo_screenheight()-130)/900)
        self.px=lambda x:round(x*self.scale)
        self.c=tk.Canvas(w,width=self.px(1420),height=self.px(900),bg=BG,highlightthickness=0)
        self.c.pack()
        w.resizable(False,False)
        self.screen=self.c.create_image(0,self.px(54),anchor='nw')
        self.buttons=[]
        self.drag=None
        self.cam('全景')
        self.engine=self.sim=None
        self.keys=True
        self.xray=False
        self.xray_chosen=False
        self.transparency=72
        self.panel=True
        self.axis=1
        self.message=''
        self.dirty=True
        self.refresh=0
        self.c.bind('<ButtonPress-1>',self.click)
        self.c.bind('<B1-Motion>',self.move)
        self.c.bind('<ButtonRelease-1>',lambda e:self.demo_release(e) if self.simple else self.release_view(e))
        self.c.bind('<ButtonPress-3>',lambda e:self.orbit(e.x/self.scale,e.y/self.scale))
        self.c.bind('<B3-Motion>',self.move)
        self.c.bind('<ButtonRelease-3>',lambda e:setattr(self,'drag',None))
        self.c.bind('<MouseWheel>',self.wheel)
        w.bind('<KeyPress>',self.key)
        self.text(710,450,'正在启动 RTX 与 PhysX …',23,WHITE,'center')
    def cam(self,name):
        self.closeup=False
        self.view=name
        self.az,self.el,self.dist={'全景':(-35,17,5.22),'俯视':(0,79,4.7),'夹爪':(-22,17,1.86),'侧面':(-78,12,4.68)}[name]
        self.dirty=True
    def matrix(self):
        return look(self.az,self.el,self.demo_distance if self.simple else self.dist,self.center)[0]
    def project(self,p):
        m=self.matrix()
        x,y,z=m[:3,:3]@(C@p/1000-m[3,:3])
        return np.array([532-x*1064*55/(36*z),453+y*1064*55/(36*z)])
    def plane(self,x,y,z):
        m=self.matrix()
        v=np.array([(x-532)*36/1064/55,(453-y)*36/1064/55,-1.])@m[:3,:3]
        origin=C.T@m[3,:3]*1000
        ray=C.T@v
        if abs(ray[2])<.01:return self.tcp.copy()
        return origin+ray*((z-origin[2])/ray[2])
    def text(self,x,y,msg,size=16,fg=WHITE,anchor='w',bold=False,mono=False):
        self.c.create_text(self.px(x),self.px(y),text=msg,fill=fg,anchor=anchor,tags='ui',font=('Consolas' if mono else 'Microsoft YaHei UI',-self.px(size),'bold' if bold else 'normal'))
    def rect(self,x,y,width,height,color):
        self.c.create_rectangle(self.px(x),self.px(y),self.px(x+width),self.px(y+height),fill=color,outline='',tags='ui')
    def circle(self,x,y,r,color,border='',width=1):
        self.c.create_oval(*[self.px(a) for a in (x-r,y-r,x+r,y+r)],fill=color,outline=border,width=width,tags='ui')
    def button(self,x,y,w,h,label,fn,bg=SURF,fg=WHITE,size=16):
        self.rect(x,y,w,h,bg)
        self.text(x+w/2,y+h/2,label,size,fg,'center',True)
        self.buttons.append((x,y,x+w,y+h,fn))
    def overlay(self):
        if self.simple:return self.demo_overlay()
        s=self.sim
        self.c.delete('ui')
        self.buttons.clear()
        self.rect(0,0,1420,54,BG)
        self.rect(0,852,1420,48,BG)
        self.rect(1064,54,356,798,PANEL)
        self.rect(20,15,5,25,TEAL)
        self.text(38,26,'SHAPERELAY',16,WHITE,'w',True,True)
        self.text(159,26,'/    ABB IRB 1600-10/1.45',18,WHITE,'w',True)
        self.xray_controls()
        self.button(856,9,167,36,'▶  自动演示',lambda:self.open_demo('shaft'),SURF,TEAL,15)
        self.button(1044,8,166,38,'撤销使能' if s.enabled else '使能',lambda:self.interlock('使能'),
                    SURF if s.fault or s.enabled else TEAL,WHITE if s.fault or s.enabled else BG)
        self.button(1220,8,176,38,'释放急停' if s.estop else '急停    F12',
                    lambda:self.interlock('释放' if s.estop else '急停'),'#b62938',WHITE,17)
        for i,name in enumerate(('全景','俯视','夹爪','侧面')):
            self.button(18+i*79,72,75,34,name,lambda v=name:self.cam(v),BG,TEAL if self.view==name else WHITE,15)
        self.button(938,72,104,34,'标记  '+('开' if self.keys else '关'),self.marks,BG,FADE,14)
        self.button(466,72,148,34,'PLC  /  切回手动' if self.station else '连接虚拟 PLC',self.switch_plc,TEAL if self.station else BG,BG if self.station else TEAL,14)
        self.button(622,72,125,34,'零件浏览  24',self.inspect_parts,BG,TEAL,14)
        self.button(755,72,86,34,'零件目录',self.inspect_service,BG,WHITE,14)
        self.button(848,72,85,34,'腕部轴系',lambda:self.choose_drive(5,'shaft'),BG,AMBER,14)
        if self.keys and not self.station and not self.closeup:
            for j,place in enumerate(STATIONS):
                u,v=self.project(place+[0,-230,-188])
                if 25<u<1039 and 133<v<827:
                    self.button(u-23,v-16,46,32,'AB'[j],lambda i=j:self.do('AB'[i]),(TEAL,AMBER)[j],BG,18)
            x,y=self.project(self.tcp)
            if 25<x<1035 and 146<y<825:
                self.circle(x,y,20,'',TEAL,2)
                self.circle(x,y,5,TEAL,BG)
                self.rect(x-1,y-66,2,45,AMBER)
                self.circle(x,y-68,12,AMBER)
                self.text(x,y-68,'Z',14,BG,'center',True,True)
        if self.selected:self.drive_panel()
        elif self.keys:self.joint_pins()
        if self.station:self.plc_panel()
        else:self.manual_panel()
        self.safety_panel()
        guide='虚拟 PLC 控制中    ·    点使能后选择单步或往返    ·    切回手动可拖动关节' if self.station else '拖动绿圈平移夹爪     ·     拖黄色 Z 调高度     ·     拖空白旋转视角     ·     滚轮缩放'
        if self.plc and self.plc.observer:guide='本机外部客户端模式    ·    确认心跳后再使能'
        if self.selected:guide='内部运动示意    ·    使能后可点动或拖动关节    ·    滚轮缩放    ·    拖动旋转    ·    Esc 停止' if not self.station else '内部运动跟随虚拟 PLC    ·    切回手动可点动关节'
        msg=s.fault+'    ·    '+s.status if s.fault else s.note or self.message or guide
        self.text(22,876,msg,16,RED if s.fault else AMBER if s.note else WHITE)
        self.text(1396,876,'仅仿真   /   未连接实体设备',14,FADE,'e')
    def inspect_parts(self):
        if getattr(self,'review',None) and self.review.root.winfo_exists():
            self.review.root.deiconify();self.review.root.lift()
            return
        from inspect_parts import Review
        self.review=Review(tk.Toplevel(self.w))
        self.review.open_drives=self.inspect_service
        self.review.root.protocol('WM_DELETE_WINDOW',self.review.close)
        self.review.root.bind('<F12>',lambda event:self.interlock('急停'))
        self.review.engine=self.engine
        self.review.refine=False
        self.review.tick()
    def inspect_service(self,axis=None):
        if getattr(self,'service',None) and self.service.root.winfo_exists():
            if axis:self.service.axis(axis)
            self.service.root.deiconify();self.service.root.lift()
            return
        from service_view import DriveReview
        self.service=DriveReview(tk.Toplevel(self.w))
        if axis:self.service.axis(axis)
        self.service.root.protocol('WM_DELETE_WINDOW',self.service.close)
        self.service.root.bind('<F12>',lambda event:self.interlock('急停'))
        self.service.engine=self.engine
        self.service.refine=False
        self.service.tick()
    def manual_panel(self):
        s=self.sim
        self.text(1088,93,'工位操作',22,WHITE,'w',True)
        mode='已暂停' if s.paused else ('移动中' if s.queue or s.target is not None else '等待操作')
        if s.pulse:mode='力矩点动'
        self.text(1396,94,mode if s.ready else ('已锁定' if s.fault else '未使能'),15,TEAL if s.ready else AMBER,'e')
        nxt=s.next()
        label={'A':'移到 A 台','B':'移到 B 台','抓取':'抓取工件','放下':'放下工件','复位':'复位工作站'}.get(nxt,nxt)
        if s.ready:
            self.button(1088,126,308,52,label+'     [ 空格 ]',lambda:self.do(s.next()),AMBER if s.queue else TEAL,BG,18)
        else:
            self.button(1088,126,308,52,s.status,lambda:self.do(s.next()),SURF,AMBER,17)
        for i,n in enumerate(['A','B','抓取','放下']):
            self.button(1088+i*78,188,74,38,n+' 台' if i<2 else n,lambda name=n:self.do(name))
        self.button(1088,235,149,36,'张开',lambda:self.do('张开'))
        self.button(1247,235,149,36,'合爪',lambda:self.do('合爪'))
        self.text(1088,301,f'开度  {s.g:.0f} mm',15,FADE)
        self.text(1396,301,'工件随爪' if s.held else f'工件高度  {s.body[2]:.0f} mm',15,TEAL if s.held else FADE,'e')
        self.rect(1088,328,308,1,SURF)
        self.text(1088,357,'工具中心',18,WHITE,'w',True)
        self.text(1396,357,'TCP  /  mm',15,FADE,'e',False,True)
        for j,x in enumerate(self.tcp):
            self.text(1088+j*105,390,'XYZ'[j],15,FADE,'w',True,True)
            self.text(1088+j*105,416,f'{x:.1f}',21,WHITE,'w',True,True)
        self.rect(1088,447,308,1,SURF)
        self.text(1088,477,'关节点动',18,WHITE,'w',True)
        self.text(1396,477,'拖动滑杆  /  °',14,FADE,'e')
        for j,val in enumerate(s.q):
            y=516+j*42
            self.text(1088,y,'J'+str(j+1),17,AMBER if self.selected==j+1 else WHITE,'w',True,True)
            self.buttons.append((1080,y-16,1113,y+16,lambda j=j:self.choose_drive(j+1)))
            self.rect(1124,y-2,184,4,'#435367')
            lo,hi=LIM[j]
            x=1124+184*(val-lo)/(hi-lo)
            self.rect(1124,y-2,x-1124,4,TEAL)
            self.circle(x,y,6,TEAL)
            self.text(1396,y,f'{val:+.1f}',17,WHITE,'e',True,True)
        self.button(1088,764,98,44,'停止',lambda:self.do('停止'),'#502e34','#ffb4aa')
        self.button(1193,764,98,44,'重置场景',lambda:self.do('复位'),size=15)
        self.button(1298,764,98,44,'保存姿态',self.save,size=15)
        self.text(1088,831,'Esc 停止    ·    R 重置工件和机械臂',14,FADE)
    def interlock(self,name):
        self.drag=None
        self.message=''
        if self.station:self.station.stop()
        self.sim.button(name)
        if self.station:self.station.reset()
        if self.sim.fault:self.panel=True
        self.dirty=True
        self.overlay()
    def toggle(self):
        self.panel=not self.panel
        self.overlay()
    def safety_panel(self):
        s=self.sim
        color=RED if s.fault else TEAL if s.ready else AMBER
        self.button(340,72,118,34,'收起监控' if self.panel else '展开监控',self.toggle,BG,color,15)
        if not self.panel and not s.fault:return
        self.rect(18,123,238,462,BG)
        self.rect(18,123,238,3,color)
        self.circle(37,149,4,color)
        self.text(50,149,'联锁仿真',17,WHITE,'w',True)
        self.text(242,149,'已锁定' if s.fault else '已使能' if s.ready else '待使能',14,color,'e',True)
        for j,(key,title,active) in enumerate([
            ('防护门','关防护门' if s.door else '开防护门',s.door),
            ('限速','限速 25%' if s.slow else '速度 100%',s.slow),
            ('安全复位','安全复位',s.fault and not (s.estop or s.door)),
            ('碰撞测试','碰撞自检',False),
        ]):
            self.button(31+j%2*109,173+j//2*39,103,33,title,lambda k=key:self.interlock(k),
                        AMBER if active else SURF,BG if active else WHITE,14)
        self.rect(31,259,212,1,SURF)
        self.text(32,281,'关节力矩估算',15,WHITE,'w',True)
        self.text(242,281,'N·m',15,FADE,'e',False,True)
        for i,(t,limit) in enumerate(zip(s.tau,s.drive.limit)):
            y=311+i*28
            ratio=min(1,abs(t)/limit)
            self.text(32,y,f'J{i+1}',15,TEAL if self.axis==i else FADE,'w',True,True)
            self.buttons.append((30,y-13,244,y+13,lambda j=i:self.select_axis(j)))
            self.rect(64,y-3,98,6,SURF)
            self.rect(64,y-3,98*ratio,6,AMBER if ratio>.8 else TEAL)
            self.text(242,y,f'{t:+.2f}',16,WHITE,'e',True,True)
        self.text(32,482,'TCP',15,FADE,'w',True,True)
        self.text(242,482,f'{s.speed:5.1f} / {s.drive.speed*(.25 if s.slow else 1):g} mm/s',14,TEAL,'e',False,True)
        self.button(31,502,98,32,f'点动 J{self.axis+1}   ›',lambda:self.select_axis((self.axis+1)%6),SURF,TEAL,14)
        self.button(135,502,51,32,'− τ',lambda:self.impulse(-1),SURF,WHITE,16)
        self.button(192,502,51,32,'+ τ',lambda:self.impulse(1),SURF,WHITE,16)
        self.button(31,541,212,30,'模拟过载跳闸',lambda:self.interlock('过载测试'),SURF,AMBER,14)
    def select_axis(self,j):
        if not self.sim.pulse:self.axis=j
        self.overlay()
    def impulse(self,direction):
        if self.station:
            self.sim.note='力矩点动请切回手动'
            self.overlay()
            return
        self.sim.impulse(self.axis,direction)
        self.overlay()
    def marks(self):self.keys=not self.keys;self.overlay()
    def xray_controls(self):
        accent=TEAL if self.xray else FADE
        self.button(422,9,136,36,'外壳透视   '+('开' if self.xray else '关'),self.toggle_xray,
                    TEAL if self.xray else SURF,BG if self.xray else WHITE,15)
        self.text(572,27,'透明度',14,accent)
        self.rect(632,25,146,4,SURF)
        x=632+1.46*self.transparency
        self.rect(632,25,x-632,4,accent)
        self.circle(x,27,7,accent,BG)
        self.text(833,27,f'{self.transparency}%',16,accent,'e',True,True)
        self.buttons.append((623,6,789,48,lambda:self.set_transparency(self.press_x)))
    def toggle_xray(self):
        self.xray=not self.xray
        self.xray_chosen=True
        if self.xray and self.transparency==0:self.transparency=72
        self.dirty=True
        self.overlay()
    def set_transparency(self,x):
        self.drag=('transparency',)
        self.xray=True
        self.xray_chosen=True
        start,width=(1162,1.62) if self.simple else (632,1.46)
        self.transparency=int(np.clip(round((x-start)/width),0,100))
        self.dirty=True
    def save(self):
        if self.sim.pulse or self.sim.queue and not self.sim.paused:
            self.sim.note='请先暂停，再保存姿态'
        else:
            name=self.sim.save()
            self.sim.note=''
            self.message='已保存  '+str(name)
        self.overlay()
    def do(self,name):
        self.message=''
        if self.station:
            if name not in ('停止','复位'):return
            self.station.stop()
        self.sim.do(name)
        if name=='复位':self.cam('全景')
        self.dirty=True
        self.overlay()
    def key(self,e):
        if not self.sim:return
        key=e.keysym.lower()
        if self.simple:return self.demo_key(key)
        if key=='f12':self.interlock('急停')
        elif key=='x':self.toggle_xray()
        elif self.station:
            if key=='space':self.plc.request('step')
            elif key=='escape':self.do('停止')
            elif key=='r':self.do('复位')
        elif key=='space':self.do(self.sim.next())
        elif key in ('a','b'):self.do(key.upper())
        elif key=='r':self.do('复位')
        elif key=='escape':self.do('停止')
        elif key=='g':self.do('合爪' if self.sim.g>160 else '张开')
        elif key in ('left','right','up','down','prior','next'):
            v={'left':(-1,0,0),'right':(1,0,0),'up':(0,1,0),'down':(0,-1,0),'prior':(0,0,1),'next':(0,0,-1)}[key]
            self.sim.pose(self.tcp+np.array(v)*(2 if e.state&1 else 15),self.R)
            self.overlay()
    def orbit(self,x,y):self.drag=('orbit',x,y,self.az,self.el)
    def wheel(self,e):
        if self.closeup:self.lens=np.clip(self.lens*.89**(e.delta/120),.29,5.)
        self.dist=np.clip(self.dist*.89**(e.delta/120),.6,8.)
        self.dirty=True
    def click(self,e):
        if not self.sim:return
        x,y=e.x/self.scale,e.y/self.scale
        self.press_x=x
        for x0,y0,x1,y1,fn in reversed(self.buttons):
            if x0<=x<=x1 and y0<=y<=y1:fn();return
        if self.simple:
            if 68<y<816:self.orbit(x,y)
            return
        if self.station:
            if x<1064:self.orbit(x,y)
            return
        if x>=1064:
            j=round((y-516)/42)
            if 0<=j<6 and 1115<=x<=1317 and not self.sim.queue:
                self.drag=('joint',j)
                self.move(e)
            return
        u,v=self.project(self.tcp)
        if self.keys and not self.closeup and abs(u-x)<36 and v-95<y<v+36 and not self.sim.queue:
            axis='z' if y<v-32 or e.state&1 else 'xy'
            self.drag=(axis,x,y,self.tcp.copy(),self.R.copy(),self.plane(x,y,self.tcp[2]))
        else:self.orbit(x,y)
    def move(self,e):
        if not self.drag:return
        x,y=e.x/self.scale,e.y/self.scale
        mode,*args=self.drag
        if mode=='scrub':
            self.scrub(x)
        elif mode=='transparency':
            self.set_transparency(x)
        elif mode=='spread':
            self.spread=float(np.clip((x-125)/204,0,1))
            self.dirty=True
        elif mode=='orbit':
            u,v,a,b=args
            if self.closeup:self.free=True
            self.az=a-(x-u)*.32
            self.el=np.clip(b+(y-v)*.26,-87 if self.closeup else 4,87)
            self.dirty=True
        elif mode=='joint':
            j=args[0]
            q=self.sim.q.copy()
            lo,hi=LIM[j]
            q[j]=np.clip(lo+(x-1124)/184*(hi-lo),lo,hi)
            self.sim.goal(q)
        else:
            u,v,p,r,anchor=args
            if mode=='xy':p=p+self.plane(x,y,p[2])-anchor
            else:p=p+np.array([0,0,(v-y)*self.dist*.6])
            self.sim.pose(p,r)
        if self.sim.note:self.overlay()
    def bootstrap(self):
        from concurrent.futures import ThreadPoolExecutor
        pool=ThreadPoolExecutor(max_workers=1)
        self.loading=pool.submit(Simulation)
        # Tk remains responsive during the large FCL tree build.
        pool.shutdown(wait=False)
        self.check_load()
    def check_load(self):
        if not self.loading.done():
            self.w.after(80,self.check_load)
            return
        self.start(self.loading.result())
    def start(self,simulation=None):
        self.sim=simulation or Simulation()
        self.engine=Engine()
        self.last=time.perf_counter()
        if self.simple:self.open_demo('shaft' if '--wrist' in sys.argv else 'arm')
        self.tick()
        if '--plc' in sys.argv:self.switch_plc()
        if '--parts' in sys.argv:self.inspect_parts()
        if '--service' in sys.argv:self.inspect_service()
    def tick(self):
        now=time.perf_counter()
        elapsed=now-self.last
        self.last=now
        if self.simple:
            if self.dirty or self.refresh or self.replay.playing:self.demo_image(now)
            self.w.after(max(2,round(33-1000*(time.perf_counter()-now))),self.tick)
            return
        s=self.sim
        if self.station and self.station.poll():self.dirty=True
        if s.tick(max(1,min(10,round(elapsed*120)))):
            self.dirty=True
            if s.fault:self.panel=True;self.drag=None
        if self.dirty or self.refresh:self.tick_view()
        elif self.station and time.monotonic()>=self.next_refresh:self.overlay()
        self.w.after(max(2,round(33-1000*(time.perf_counter()-now))),self.tick)
    def tick_view(self):
        s=self.sim
        if self.dirty or self.refresh:
            self.tcp,self.R,_=fk(s.q,s.g)
            frames=s.frames()
            frames['_rig']=(s.q,self.selected,self.rigmode,self.spread,self.closeup)
            if self.selected and self.closeup:self.follow_drive(frames)
            elif self.view=='夹爪':
                if not self.drag or self.drag[0] not in ('xy','z'):
                    self.center=C@self.tcp/1000+[0,.09,0]
            else:self.center=(0,.415,0)
            img=self.engine.workcell(self.az,self.el,self.dist,12 if not hasattr(self,'pic') else (2 if self.dirty else 5),
                                     self.center,frames,self.transparency/100 if self.xray else 0.)
            self.pic=ImageTk.PhotoImage(img.resize((self.px(1064),self.px(798)),Image.Resampling.BILINEAR))
            self.c.itemconfig(self.screen,image=self.pic)
            self.refresh=int(self.dirty)
            self.dirty=False
            self.overlay()
    def close(self):
        self.layers.close()
        self.close_plc()
        if not self.sim and getattr(self,'loading',None):
            self.loading.add_done_callback(lambda f:f.result().close() if not f.exception() else None)
        if self.sim:self.sim.close()
        if self.engine:self.engine.close()

if __name__=='__main__':
    if '--test' not in sys.argv:
        from instance import claim,watch
        if not claim(3 if '--wrist' in sys.argv else 2 if '--service' in sys.argv else int('--parts' in sys.argv)):sys.exit(0)
    root=tk.Tk()
    app=Viewer(root,presentation=not any(flag in sys.argv for flag in ('--test','--advanced','--plc','--parts','--service','--external')))
    try:
        if '--test' in sys.argv:
            root.withdraw()
            app.start()
            def mouse(x,y):return SimpleNamespace(x=x*app.scale,y=y*app.scale,state=0)
            assert not app.sim.ready
            app.click(mouse(1110,25))
            assert app.sim.ready
            app.click(mouse(110,367))
            assert app.axis==2
            app.click(mouse(215,515))
            assert app.sim.pulse
            app.sim.tick(60)
            assert app.sim.q[2]>ik(HOME)[2]+.5
            app.tick()
            app.click(mouse(85,187))
            assert not app.sim.pulse and app.sim.door and not app.sim.ready
            app.click(mouse(85,187))
            app.click(mouse(80,225))
            app.click(mouse(1110,25))
            app.do('复位')
            app.tick()
            x,y=app.project(app.tcp)
            app.click(mouse(x,y));app.move(mouse(x+15,y-5))
            assert app.sim.target is not None
            app.sim.tick(6)
            app.drag=None
            app.do('复位')
            app.tick()
            app.click(mouse(1200,516))
            assert app.sim.target is not None
            app.drag=None
            app.do('复位')
            for _ in range(3):
                app.click(mouse(1210,148))
                assert app.sim.queue
                while app.sim.queue:app.sim.tick(8)
                app.tick()
            assert np.linalg.norm(app.sim.body[:3]-B)<1
            app.save()
            app.key(SimpleNamespace(keysym='F12'))
            app.key(SimpleNamespace(keysym='r'))
            assert app.sim.estop and not app.sim.ready
            app.click(mouse(1300,25))
            app.click(mouse(80,225))
            assert not app.sim.ready and not app.sim.fault
            app.click(mouse(1110,25))
            app.click(mouse(170,225))
            assert app.sim.fault and not app.sim.ready
            print('GUI PASS',app.message)
            root.destroy()
        else:
            root.after(80,app.bootstrap)
            root.after(300,lambda:watch(app))
            root.mainloop()
    finally:app.close()
