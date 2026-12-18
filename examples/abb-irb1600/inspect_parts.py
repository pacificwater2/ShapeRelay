"""Independent parts viewer. No PLC connection or motion commands."""
import json,os,sys,math,itertools
import tkinter as tk
from PIL import Image,ImageTk
from motion import *
from rtx import Engine,look
CAD=D/'cad'
parts=json.loads((CAD/'bodies.json').read_text(encoding='utf8'))
ZERO=fk([90,0,0,0,0,0])[2]
offset={j:p-ROOT for j,(p,r) in ZERO.items()}
offset['Bench']=np.zeros(3)
I=np.eye(3)
# Review offsets only, relative to the zero-pose assembly. Never used by control.py.
wrist={
 'P401':(-152,0,0),'P402':(-15,-42,85),'P403':(0,0,126),'P404':(25,-115,0),
 'P405':(13,-73,0),'P406':(0,0,0),'P407':(-47,9,14),'P411':(-47,-9,14),
 'P412':(-47,0,-15),'P408':(-89,15,19),'P409':(-89,-15,19),'P410':(-89,0,-24),
 'P501':(161,0,0),'P601':(280,0,0)}
spread=np.array([[0,0,0],[0,0,198],[65,-220,300],[106,0,465],[245,0,465],[370,0,465],[495,0,465]])
def layout(mode,index,factor):
    data={}
    extent=[]
    for i,item in enumerate(parts):
        k=item['id']
        parent=item['parent']
        position=offset[parent].copy()
        if mode=='single' and index!=i or mode=='wrist' and k not in wrist:
            data[k]=(np.array([0.,0.,-80000.]),I)
            continue
        if mode=='wrist':position+=factor*np.array(wrist[k])
        if mode=='arm':position+=factor*spread[int(k[1])]
        c=position+item['center']
        half=np.array(item['size'])/2
        extent.extend([c-half,c+half])
        data[k]=(position,I)
    lo,hi=np.min(extent,0),np.max(extent,0)
    center=(lo+hi)*.5
    anchor=np.array([0.,0.,max(620.,(hi-lo)[2]*.5)])
    for k,(p,r) in data.items():data[k]=(p+anchor-center,r)
    return data, C@anchor*.001,hi-lo
def distance(size,az,el):
    a,e=map(math.radians,(az,el))
    x=np.array([math.cos(a),math.sin(a),0])
    back=np.array([math.sin(a)*math.cos(e),-math.cos(a)*math.cos(e),math.sin(e)])
    y=np.cross(back,x)
    corners=np.array(list(itertools.product([-.5,.5],repeat=3)))*size
    # 55 mm camera, 36 x 27 mm gate. Include depth of each projected corner.
    return float(np.max(corners@back+1.12*55/18*np.maximum(abs(corners@x),4/3*abs(corners@y))))*.001

BG='#10161d'; PANEL='#19222c'; LINE='#2a3744'; FG='#eef4fc'; DIM='#9aafbf'; TEAL='#59e4c9'
class Review:
    def __init__(self,root):
        self.root=root
        self.scale=min(1.13,(root.winfo_screenwidth()-65)/1390,(root.winfo_screenheight()-120)/900)
        self.p=lambda n:round(n*self.scale)
        root.title('ShapeRelay   /   IRB 1600   ·   STEP 零件浏览器')
        root.configure(bg=BG);root.resizable(False,False)
        self.c=tk.Canvas(root,width=self.p(1390),height=self.p(900),bg=BG,highlightthickness=0)
        self.c.pack()
        self.screen=self.c.create_image(0,self.p(62),anchor='nw')
        self.clicks=[];self.drag=None;self.engine=None;self.index=15
        self.factor=1.;self.mode='wrist'
        self.select('wrist')
        self.c.bind('<ButtonPress-1>',self.click)
        self.c.bind('<Double-Button-1>',self.identify)
        self.geometry={}
        self.c.bind('<B1-Motion>',self.move)
        self.c.bind('<ButtonRelease-1>',lambda e:setattr(self,'drag',None))
        self.c.bind('<MouseWheel>',self.zoom)
        root.bind('<Up>',lambda e:self.pick((self.index-1)%24))
        root.bind('<Down>',lambda e:self.pick((self.index+1)%24))
        root.bind('<Escape>',lambda e:self.select('arm'))
        root.bind('<space>',lambda e:self.explode())
        self.text(510,430,'正在加载 24 个 CAD 实体 …',21,TEAL,'center')
    def rect(self,x,y,w,h,color):
        self.c.create_rectangle(*map(self.p,[x,y,x+w,y+h]),fill=color,outline='',tags='ui')
    def text(self,x,y,t,size=15,color=FG,anchor='w',bold=False,mono=False):
        self.c.create_text(self.p(x),self.p(y),text=t,fill=color,anchor=anchor,tags='ui',
            font=('Consolas' if mono else 'Microsoft YaHei UI',-self.p(size),'bold' if bold else 'normal'))
    def button(self,x,y,w,h,label,fn,on=False):
        self.rect(x,y,w,h,TEAL if on else LINE)
        self.text(x+w/2,y+h/2,label,15,BG if on else FG,'center',True)
        self.clicks.append((x,y,x+w,y+h,fn))
    def select(self,m):
        self.mode=m
        self.az,self.el={'arm':(25,16),'wrist':(25,21),'single':(32,26)}[m]
        if m=='arm':self.factor=0.
        if m=='wrist':self.factor=1.
        self.magnify=1.;self.dirty=True
    def pick(self,i):
        self.index=i
        self.select('single')
    def explode(self):
        if self.mode=='single':self.select('wrist' if self.index>=10 else 'arm')
        else:self.factor=0. if self.factor>.5 else 1.
        self.dirty=True
    def draw(self):
        self.c.delete('ui')
        self.clicks.clear()
        self.rect(0,0,1390,62,BG);self.rect(1024,62,366,838,PANEL)
        self.rect(0,830,1024,70,BG)
        self.rect(21,17,5,28,TEAL)
        self.text(40,31,'SHAPERELAY',16,FG,'w',True,True)
        self.text(166,30,'IRB 1600   /   X-145',18,FG,'w',True)
        if hasattr(self,'open_drives'):
            self.button(421,12,190,38,'查看内部传动',lambda:self.open_drives(max(1,int(parts[self.index]['id'][1]))))
        else:self.text(421,32,'STEP   ·   IRC5   /   1.45 m',15,DIM,'w',False,True)
        for i,(name,m) in enumerate([('整机','arm'),('腕部拆解','wrist'),('单件','single')]):
            self.button(708+i*101,12,94,38,name,lambda mode=m:self.select(mode),self.mode==m)
        self.text(1046,32,'实体清单',19,FG,'w',True)
        self.text(1369,32,'24   /   24',15,TEAL,'e',True,True)
        for i,item in enumerate(parts):
            y=75+i*28
            active=i==self.index and self.mode=='single'
            if active or i%2==0:self.rect(1036,y,342,27,'#20504e' if active else BG)
            self.text(1046,y+13,item['id'],15,TEAL if active or self.mode=='wrist' and i>=10 else DIM,'w',True,True)
            self.text(1112,y+13,item['title'],14,FG)
            self.text(1366,y+13,item['parent'].replace('Bench','BASE'),14,DIM,'e',False,True)
            self.clicks.append((1036,y,1378,y+27,lambda j=i:self.pick(j)))
        self.rect(1044,760,324,1,LINE)
        self.text(1045,788,'双击模型或点选清单    ·    ↑ ↓ 切换实体',14,DIM)
        self.button(1044,816,158,46,'实体文件夹',lambda:os.startfile(str(CAD/'solids')))
        self.button(1210,816,158,46,'尺寸清单',lambda:os.startfile(str(CAD/'BOM.csv')))
        self.text(1044,883,'独立审阅视图    /    不发送 PLC 指令',13,DIM)
        if self.mode=='single':
            d=parts[self.index]
            self.text(21,854,d['id']+'   '+d['title'],18,TEAL,'w',True)
            self.text(300,854,'XYZ  '+' × '.join(f'{x:.3f}' for x in d['size'])+' mm',17,FG,'w',True,True)
            self.text(1003,854,f"{d['volume_mm3']:,.2f} mm³",16,DIM,'e',False,True)
            self.text(21,883,d['source']+f"   /   SOLID {d['index']:02}   /   {d['faces']} FACES",14,DIM,'w',False,True)
            self.text(1003,883,'原始零位包围盒   ·   拖动旋转   ·   滚轮缩放',13,DIM,'e')
        else:
            self.button(20,845,110,40,'合拢' if self.factor>.5 else '展开',self.explode)
            self.rect(153,863,273,4,LINE);self.rect(153,863,273*self.factor,4,TEAL)
            self.rect(149+273*self.factor,855,8,20,TEAL)
            self.text(445,865,f'{100*self.factor:.0f}%',16,TEAL,'w',True,True)
            self.text(1003,865,'双击查看零件    ·    滚轮缩放    ·    空格拆合    ·    间距示意',14,DIM,'e')
    def identify(self,e):
        x,y=e.x/self.scale,e.y/self.scale
        if not (0<=x<1024 and 62<y<830) or self.mode=='single':return
        self.drag=None
        m=self.camera
        origin=C.T@m[3,:3]*1000
        ray=C.T@(np.array([(x-512)*36/1024/55,(446-y)*36/1024/55,-1.])@m[:3,:3])
        inv=1/np.where(abs(ray)<1e-12,1.e-12,ray)
        hit=(np.inf,None)
        with np.load(CAD/'bodies.npz') as cache:
            for i,d in enumerate(parts):
                k=d['id']
                o=origin-self.transforms[k][0]
                half=np.array(d['size'])/2+.01
                a=(d['center']-half-o)*inv
                b=(d['center']+half-o)*inv
                if max(0,np.minimum(a,b).max())>np.maximum(a,b).min():continue
                if k not in self.geometry:
                    self.geometry[k]=(cache[k+'v'],cache[k+'t'])
                v,t=self.geometry[k]
                for row in range(0,len(t),32000):
                    p,q,r=v[t[row:row+32000]].transpose(1,0,2)
                    u=q-p;w=r-p
                    h=np.cross(ray,w);s=o-p;g=np.cross(s,u)
                    dot=lambda a,b:np.einsum('ij,ij->i',a,b)
                    den=dot(u,h)
                    den[abs(den)<1e-13]=np.nan
                    a=dot(s,h)/den;b=(g@ray)/den;dist=dot(w,g)/den
                    inside=dist[(a>=0)&(b>=0)&(a+b<=1)&(dist>0)]
                    if len(inside) and inside.min()<hit[0]:hit=(inside.min(),i)
        if hit[1] is not None:self.pick(hit[1])
    def click(self,e):
        x,y=e.x/self.scale,e.y/self.scale
        for a,b,c,d,fn in self.clicks:
            if a<=x<=c and b<=y<=d:fn();return
        if self.mode!='single' and 140<x<440 and y>830:self.drag='slide';self.move(e)
        elif x<1024:self.drag=(x,y,self.az,self.el)
    def move(self,e):
        if self.drag is None:return
        x,y=e.x/self.scale,e.y/self.scale
        if self.drag=='slide':self.factor=np.clip((x-153)/273,0.,1.)
        else:
            u,v,a,b=self.drag
            self.az=a-(x-u)*.35
            self.el=np.clip(b+(y-v)*.35,-86,86)
        self.dirty=True
    def zoom(self,e):
        self.magnify=np.clip(self.magnify*1.12**(e.delta/120),.55,5.)
        self.dirty=True
    def start(self):
        self.engine=Engine(scene_path=CAD/'Parts.usd',keys=[x['id'] for x in parts])
        self.refine=False
        self.tick()
    def tick(self):
        if self.dirty or self.refine:
            data,center,span=layout(self.mode,self.index,self.factor)
            d=distance(span,self.az,self.el)/self.magnify
            self.transforms=data;self.camera=look(self.az,self.el,d,center)[0]
            img=self.engine.frame(0,self.az,self.el,d,3 if self.dirty else 10,center,data)
            self.pic=ImageTk.PhotoImage(img.resize((self.p(1024),self.p(768)),Image.Resampling.LANCZOS))
            self.c.itemconfig(self.screen,image=self.pic)
            self.draw()
            self.refine=self.dirty;self.dirty=False
        self.next_tick=self.root.after(24,self.tick)
    def close(self):
        if hasattr(self,'next_tick'):self.root.after_cancel(self.next_tick)
        self.root.destroy()

if __name__=='__main__':
    if '--test' not in sys.argv:
        import runpy
        sys.argv.extend(['--plc','--parts'])
        runpy.run_module('viewer',run_name='__main__')
        raise SystemExit
    root=tk.Tk()
    app=Review(root)
    try:
        if '--test' in sys.argv:
            root.withdraw();app.start()
            from types import SimpleNamespace
            app.identify(SimpleNamespace(x=app.p(510),y=app.p(446)))
            assert app.mode=='single' and parts[app.index]['id']=='P406'
            for mode,idx,file in [('wrist',15,'exploded'),('arm',0,'robot'),('single',13,'P404'),('single',15,'P406'),('single',23,'P601')]:
                app.index=idx;app.select(mode);app.tick();app.tick()
                im=ImageTk.getimage(app.pic)
                im.save(CAD/(file+'.png'))
                print(file,im.getextrema(),flush=True)
            root.destroy()
        else:
            root.after(50,app.start)
            root.mainloop()
    finally:
        if app.engine:app.engine.close()
