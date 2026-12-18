"""Clickable Sculta drive studies. They never write robot or PLC state."""
from inspect_parts import *
from service_check import read_meshes,out
from service_model import axes
records=json.loads((out/'items.json').read_text('utf8'))
GOLD='#ffc36c'
CLASSES={'示意':GOLD,'规格有据':TEAL,'总成有据':'#98c9ff'}
def cent(d):return (np.array(d['min'])+d['max'])*.5
def displacement(d,mode):
    if mode=='axis':return np.array(d['shift'])
    if mode=='single':return np.zeros(3)
    group=d['group'];k=d['stage']
    scale=axes[d['axis']-1][0]
    if '轴承' in group:return np.array([0,0,{1:-46,2:46,3:0,4:-20,5:20}[k]*scale])
    if group=='传动':
        return np.array([0,0,({1:-20,2:-20,3:38,4:9} if d['axis']<=4 else {1:-40,2:-40,3:0,4:-40,5:-40}).get(k,0)*scale])
    if group in ('定子','转子','壳体'):
        name=d['title']
        u=cent(d);u[2]=0
        if '定子齿' in name or '绕组' in name or '磁极' in name or '散热筋' in name:
            extra=33 if '绕组' in name else 16
            return u/max(1,np.linalg.norm(u))*extra*scale
        if '背铁' in name:return np.array([0,0,-110*scale])
        if '电机轴' in name:return np.array([0,0,153*scale])
        if '接口' in name:return np.array([-45*scale,0,0])
    return np.array(d['shift'])*1.55

def layout_drive(rows,mode,index,factor):
    k=rows[index];xf={'SVC':k['axis']}
    bounds=[]
    R=Ry(90)
    ids=[]
    for i,d in enumerate(rows):
        if (mode=='single' and i!=index) or (mode=='group' and d['group']!=k['group']):
            xf[d['id']]=(np.array([0.,0.,-90000.]),I);continue
        ids.append(i)
        shift=displacement(d,mode)*factor
        xf[d['id']]=(R@shift,R)
        bounds.extend([R@(np.array(d[key])+shift) for key in ['min','max']])
    lo=np.min(bounds,axis=0);hi=np.max(bounds,axis=0)
    midpoint=(lo+hi)*.5
    anchor=np.array([0.,0.,530.])
    for i in ids:
        key=rows[i]['id']
        xf[key]=(xf[key][0]+anchor-midpoint,R)
    return xf,C@anchor*.001,np.maximum(.01,hi-lo),ids

class DriveReview(Review):
    def __init__(self,root):
        super().__init__(root)
        root.title('ShapeRelay   /   IRB 1600   ·   Sculta 传动拆解')
        self.axis(1)
        root.bind('<Up>',lambda e:self.navigate(-1))
        root.bind('<Down>',lambda e:self.navigate(1))
        root.bind('<Escape>',lambda e:self.select('axis'))
        root.bind('<space>',lambda e:self.explode())
        self.c.bind('<MouseWheel>',self.scroll)
        self.c.bind('<Double-Button-1>',self.identify)
    def axis(self,j):
        self.j=j
        self.rows=[d for d in records if d['axis']==j]
        self.groups=list(dict.fromkeys(d['group'] for d in self.rows))
        self.index=next(i for i,d in enumerate(self.rows) if d['group']=='传动')
        self.geometry={}
        self.offset=0
        self.select('axis')
    def select(self,m):
        if m in ('arm','wrist'):return
        self.mode=m
        self.az,self.el={'axis':(29,20),'group':(38,19),'single':(58,24)}[m]
        if m=='group' and self.rows[self.index]['group']=='传动':self.az,self.el=66,18
        self.magnify=1.
        self.factor=.88 if m=='axis' else .65 if m=='group' else 0.
        self.dirty=True
    def show_group(self,g):
        self.index=next(i for i,d in enumerate(self.rows) if d['group']==g)
        self.offset=0
        self.select('group')
    def navigate(self,direction):
        self.pick((self.index+direction)%len(self.rows))
    def pick(self,i):
        self.index=i
        self.offset=max(0,self.indices().index(i)-3)
        self.select('single')
    def indices(self):
        return [i for i,d in enumerate(self.rows) if d['group']==self.rows[self.index]['group']]
    def explode(self):
        if self.mode=='single':self.select('group')
        else:self.factor=0. if self.factor>.5 else 1.
        self.dirty=True
    def scroll(self,e):
        if e.x/self.scale>=1024:
            self.offset=max(0,min(len(self.indices())-7,self.offset+(-1 if e.delta>0 else 1)))
            self.draw()
        else:self.zoom(e)
    def identify(self,e):
        x,y=e.x/self.scale,e.y/self.scale
        if not (0<=x<=1024 and 62<y<830) or self.mode=='single':return
        self.drag=None
        if not self.geometry:self.geometry=dict(read_meshes(self.j))
        m=self.camera
        origin=C.T@m[3,:3]*1000
        ray=C.T@(np.array([(x-512)*36/1024/55,(446-y)*36/1024/55,-1.])@m[:3,:3])
        hit=(np.inf,None)
        for i in self.visible:
            d=self.rows[i]
            pos,r=self.transforms[d['id']]
            dr=r.T@ray;o=r.T@(origin-pos)
            inv=1/np.where(abs(dr)<1e-12,1e-12,dr)
            a=(d['min']-o)*inv;b=(d['max']-o)*inv
            if max(0,np.minimum(a,b).max())>np.maximum(a,b).min():continue
            p,q,v=self.geometry[d['id']].transpose(1,0,2)
            h=np.cross(dr,v-p);s=o-p;g=np.cross(s,q-p)
            dot=lambda a,b:np.einsum('ij,ij->i',a,b)
            det=dot(q-p,h);det[abs(det)<1e-12]=np.nan
            a=dot(s,h)/det;b=(g@dr)/det;z=dot(v-p,g)/det
            inside=z[(a>=0)&(b>=0)&(a+b<=1)&(z>0)]
            if len(inside) and inside.min()<hit[0]:hit=(inside.min(),i)
        if hit[1] is not None:self.pick(hit[1])
    def draw(self):
        self.c.delete('ui');self.clicks.clear()
        self.rect(0,0,1390,62,BG);self.rect(1024,62,366,838,PANEL);self.rect(0,830,1024,70,BG)
        self.rect(21,17,5,28,TEAL)
        self.text(39,31,'IRB 1600',21,FG,'w',True,True)
        self.text(159,31,'/   传动拆解',18,FG,'w',True)
        for k in range(6):self.button(306+57*k,12,50,38,'J'+str(k+1),lambda n=k+1:self.axis(n),k+1==self.j)
        for i,(name,m) in enumerate([('轴组','axis'),('分组','group'),('单件','single')]):
            self.button(701+102*i,12,94,38,name,lambda m=m:self.select(m),self.mode==m)
        row=self.rows[self.index]
        self.text(1044,31,f'J{self.j}    /    零件目录',18,FG,'w',True)
        self.text(1367,31,f'{len(self.rows)} 件',16,TEAL,'e',True)
        self.text(1044,90,'关联电机   '+axes[self.j-1][1],16,FG,'w',True)
        self.text(1044,119,['J1 / J2 共用减速箱总成 · SAMP','J1 / J2 共用减速箱总成 · SAMP','上臂内电机 · SAMP','上臂内电机 · 输入小齿轮','上臂内电机 · 同步带 3HAC021304-001','上臂内电机 · 同步带 3HAC6779-1'][self.j-1],14,DIM)
        for i,g in enumerate(self.groups):
            self.button(1044+(i%3)*111,146+(i//3)*42,103,35,g,lambda g=g:self.show_group(g),row['group']==g)
        ids=self.indices()
        self.text(1045,302,row['group']+'  /  点选单件',16,FG,'w',True)
        self.text(1368,302,f'{self.offset+1}–{min(self.offset+7,len(ids))}  /  {len(ids)}',14,DIM,'e')
        for k,i in enumerate(ids[self.offset:self.offset+7]):
            d=self.rows[i];y=324+34*k
            self.rect(1042,y,327,32,'#22504f' if i==self.index else BG)
            self.text(1051,y+16,d['id'],13,DIM,'w',False,True)
            self.text(1114,y+16,d['title'],14,FG)
            self.text(1360,y+16,d['grade'],12,CLASSES[d['grade']],'e')
            self.clicks.append((1042,y,1369,y+32,lambda i=i:self.pick(i)))
        self.text(1044,582,'清单内滚轮翻页    ·    ↑ ↓ 逐件查看',13,DIM)
        self.rect(1044,605,323,1,LINE)
        self.text(1044,636,row['id']+'    '+row['title'],17,TEAL,'w',True)
        self.text(1044,668,'模型   '+' × '.join(f'{v:.2f}' for v in row['size'])+' mm',14,FG)
        self.text(1044,700,'资料   '+(row['known'] or row['ref'] or '无公开几何尺寸'),14,FG)
        self.text(1044,731,'出处   '+(row['source'] or 'Sculta 参数化示意'),14,DIM)
        self.button(1044,759,157,39,'查看清单',lambda:os.startfile(str(out/'BOM.csv')))
        self.button(1211,759,157,39,'资料说明',lambda:os.startfile(str(out/'sources.html')))
        self.text(1044,831,'内部构造为示意，尺寸以资料栏为准。',14,GOLD)
        self.text(1044,861,'非制造图或实机维修指引。',14,GOLD)
        self.text(26,92,'SCULTA    /    '+('BELT DRIVE' if self.j>4 else 'GEAR DRIVE')+'    ·    '+str(len(self.visible))+' PARTS',15,TEAL,'w',True,True)
        self.text(26,121,'内部结构推演    ·    不影响仿真运动',14,GOLD)
        if self.mode!='single':
            self.button(20,845,110,40,'合拢' if self.factor>.5 else '展开',self.explode)
            self.rect(153,863,273,4,LINE);self.rect(153,863,273*self.factor,4,TEAL)
            self.rect(149+273*self.factor,855,8,20,TEAL)
            self.text(445,865,f'{100*self.factor:.0f}%',16,TEAL,'w',True,True)
            self.text(1003,865,'双击零件放大   ·   拖动旋转   ·   滚轮缩放   ·   空格拆合',15,DIM,'e')
        else:
            self.button(20,845,130,40,'返回分组',lambda:self.select('group'))
            self.text(177,865,'原始坐标系包围盒    ·    '+row['grade'],15,CLASSES[row['grade']])
            self.text(1003,865,'Esc 返回轴组    ·    拖动旋转    ·    滚轮缩放',14,DIM,'e')
    def tick(self):
        if self.dirty or self.refine:
            data,center,span,ids=layout_drive(self.rows,self.mode,self.index,self.factor)
            self.visible=ids
            dist=distance(span,self.az,self.el)/self.magnify
            self.transforms=data;self.camera=look(self.az,self.el,dist,center)[0]
            img=self.engine.frame(0,self.az,self.el,dist,3 if self.dirty else 9,center,data)
            self.pic=ImageTk.PhotoImage(img.resize((self.p(1024),self.p(768)),Image.Resampling.LANCZOS))
            self.c.itemconfig(self.screen,image=self.pic)
            self.draw();self.refine=self.dirty;self.dirty=False
        self.next_tick=self.root.after(24,self.tick)
