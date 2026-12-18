"""Compact, local-only replay. The operator's live state is separate from the recording."""
from playback import Replay
from demo_cache import Layers
from joint_view import ray_joint
from PIL import Image,ImageTk
import numpy as np
import math
from motion import C
BG='#10161e';PANEL='#19232e';LINE='#354657';WHITE='#f2f6fb';DIM='#a5b5c4';MINT='#55e2c6';DARK='#09211f'
TOP=68
BOTTOM=816
W=1420
HEIGHT=BOTTOM-TOP

class DemoView:
    def init_demo(self,active):
        self.simple=active
        self.replay=Replay()
        self.layers=Layers()
        self.demo_mode='shaft'
        self.demo_frames=None
        self.before_demo=None
    def open_demo(self,mode='shaft'):
        s=self.sim
        if self.station or s.queue or s.pulse or s.target is not None or s.fault or s.door or s.estop:
            s.note='请先停止动作、断开虚拟 PLC 并解除联锁，再进入演示'
            self.overlay()
            return
        if not self.simple:
            self.before_demo=(self.selected,self.rigmode,self.closeup,self.view,self.az,self.el,self.dist,
                              self.free,self.lens,self.panel,self.axis,getattr(self,'restore_panel',self.panel))
        self.simple=True
        self.drag=None
        self.c.coords(self.screen,0,self.px(TOP))
        if not self.xray_chosen:self.xray=True
        self.demo_view(mode)
        self.replay.play(True)
        self.buttons.clear()
        self.message=''
    def advanced(self):
        self.replay.play(False)
        self.simple=False
        self.drag=None
        self.c.coords(self.screen,0,self.px(54))
        if self.before_demo is not None:
            (self.selected,self.rigmode,self.closeup,self.view,self.az,self.el,self.dist,
             self.free,self.lens,self.panel,self.axis,self.restore_panel)=self.before_demo
            self.before_demo=None
        elif self.selected:
            self.panel=False
        else:
            self.cam('全景')
            self.panel=False
        self.message=''
        self.dirty=True
        self.tick_view()
    def demo_view(self,mode,j=5):
        self.demo_mode=mode
        self.drag=None
        if mode=='arm':
            self.selected=0
            self.cam('全景')
        else:
            self.choose_drive(j,mode)
        self.dirty=True
    def play_pause(self):
        self.replay.play(not self.replay.playing)
        self.dirty=True
        self.overlay()
    def scrub(self,x):
        self.drag=('scrub',)
        self.replay.elapsed=np.clip((x-222)/505,0.,1.)*self.replay.duration
        self.replay.last=None
        self.dirty=True
    def demo_key(self,key):
        if key=='space':self.play_pause()
        elif key=='x':self.toggle_xray()
        elif key=='escape':
            self.replay.play(False)
            self.overlay()
        elif key=='home':
            self.replay.elapsed=0.
            self.replay.last=None
            self.dirty=True
        elif key=='f12':
            self.advanced()
            self.interlock('急停')
    def demo_release(self,e):
        d=self.drag
        self.drag=None
        if not d or d[0]!='orbit' or self.demo_mode!='arm' or not self.demo_frames:return
        x=e.x/self.scale;y=e.y/self.scale
        if math.hypot(d[1]-x,d[2]-y)>4:return
        j=ray_joint(self.matrix(),532+(x-W/2)*1064/W,453+(y-TOP-HEIGHT/2)*1064/W,self.demo_frames)
        if j:self.demo_view('section',j)
    def roundbox(self,x,y,w,h,r,color):
        a=self.px
        self.c.create_polygon(*[a(z) for z in (x+r,y,x+w-r,y,x+w,y,x+w,y+r,x+w,y+h-r,
              x+w,y+h,x+w-r,y+h,x+r,y+h,x,y+h,x,y+h-r,x,y+r,x,y)],smooth=True,splinesteps=16,fill=color,tags='ui')
    def demo_overlay(self):
        self.c.delete('ui');self.buttons.clear()
        self.rect(0,0,W,TOP,BG)
        self.rect(0,BOTTOM,W,900-BOTTOM,BG)
        self.rect(0,TOP-1,W,1,LINE);self.rect(0,BOTTOM,W,1,LINE)
        self.rect(28,22,4,24,MINT)
        self.text(46,34,'ABB IRB 1600',22,WHITE,'w',True)
        self.text(218,35,'仿真回放',15,DIM)
        views=[('整机','arm'),('腕部轴系','shaft'),('带轮','belts'),('腕端','tip')]
        for i,(name,mode) in enumerate(views):
            x=505+i*103
            active=self.demo_mode==mode
            if active:self.roundbox(x,14,98,40,10,'#1c393b')
            self.text(x+49,34,name,17,MINT if active else DIM,'center',active)
            self.buttons.append((x,12,x+98,56,lambda m=mode:self.demo_view(m)))
        if self.demo_mode=='section':self.text(323,35,'J%d  转子'%self.selected,15,MINT)
        self.roundbox(1252,14,140,40,9,PANEL)
        self.text(1322,34,'高级控制  ›',16,WHITE,'center',True)
        self.buttons.append((1252,14,1392,54,self.advanced))
        playing=self.replay.playing
        self.roundbox(28,834,162,48,12,MINT)
        if playing:
            for x in [49,57]:self.rect(x,850,4,16,DARK)
        else:
            self.c.create_polygon(*map(self.px,[49,849,49,867,63,858]),fill=DARK,tags='ui')
        self.text(119,858,'暂停播放' if playing else ('继续播放' if self.replay.elapsed else '自动播放'),17,DARK,'center',True)
        self.buttons.append((28,833,190,883,self.play_pause))
        ratio=self.replay.elapsed/self.replay.duration
        self.roundbox(222,855,505,6,3,LINE)
        self.rect(222,855,505*ratio,6,MINT)
        self.circle(222+505*ratio,858,7,MINT)
        self.buttons.append((209,835,741,882,lambda:self.scrub(self.press_x)))
        self.text(754,858,'0:%02d / 0:%02d'%(self.replay.elapsed,self.replay.duration),16,DIM,'w',False,True)
        self.text(885,858,'循环',14,DIM)
        self.text(1002,858,'外壳透视',16,WHITE,'w',True)
        self.roundbox(1086,846,46,24,12,MINT if self.xray else LINE)
        self.circle(1119 if self.xray else 1099,858,8,DARK if self.xray else WHITE)
        self.buttons.append((990,832,1140,884,self.toggle_xray))
        col=MINT if self.xray else DIM
        self.rect(1162,856,162,4,LINE)
        self.rect(1162,856,1.62*self.transparency,4,col)
        self.circle(1162+1.62*self.transparency,858,7,col)
        self.text(1392,858,f'{self.transparency}%',16,col,'e',True,True)
        self.buttons.append((1152,834,1334,882,lambda:self.set_transparency(self.press_x)))
    def demo_pose(self,now):
        q,self.tcp,self.R,frames=self.replay.sample(now)
        self.demo_frames=frames
        frames['_rig']=(q,self.selected,self.rigmode,self.spread,self.closeup)
        if self.selected:
            self.follow_drive(frames)
            if self.demo_mode=='shaft' and not self.free:
                origin,basis=frames['J3']
                back=basis@np.array([-.58,-.72,.60])
                self.az=math.degrees(math.atan2(back[0],-back[1]))
                self.el=math.degrees(math.asin(back[2]/np.linalg.norm(back)))
                self.center=C@(origin+basis[:,0]*330)/1000
            self.dist*=1.05 if self.demo_mode=='shaft' else 1.36
        else:self.center=(0,.46,0)
        d=self.dist if self.selected else self.dist*1.32
        self.demo_distance=d
        return frames
    def demo_image(self,now):
        frames=self.demo_pose(now)
        default=(not self.free and self.lens==1.) if self.selected else (self.az,self.el,self.dist)==(-35,17,5.22)
        alpha=self.transparency/100 if self.xray else 0.
        img=self.layers.get(self.demo_mode,self.replay.elapsed,alpha) if default and self.replay.playing else None
        steps=2 if self.dirty or self.replay.playing else 5
        if img is None:
            img=self.engine.workcell(self.az,self.el,self.demo_distance,steps,self.center,frames,alpha)
        top=(img.height-img.width*HEIGHT/W)*.5
        img=img.resize((self.px(W),self.px(HEIGHT)),Image.Resampling.BILINEAR,box=(0,top,img.width,img.height-top))
        self.pic=ImageTk.PhotoImage(img)
        self.c.itemconfig(self.screen,image=self.pic)
        self.refresh=int(self.dirty)
        self.dirty=False
        self.demo_overlay()
