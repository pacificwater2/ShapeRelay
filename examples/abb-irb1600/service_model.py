"""Sculta drive study. Internal dimensions are demonstrative unless a field is explicitly sourced."""
from pathlib import Path
import json,subprocess,csv,math
from math import sin,cos,pi
D=Path(__file__).resolve().parent
out=D/'service'
out.mkdir(exist_ok=True)
palette={
 'ivory':('.91,.925,.95',.22,.29),'slate':('.217,.264,.33',.70,.32),'black':('.068,.092,.12',.28,.42),
 'zinc':('.64,.71,.79',.74,.27),'inox':('.84,.89,.94',.88,.19),'copper':('.95,.46,.21',.72,.27),
 'gold':('.93,.68,.34',.76,.25),'teal':('.15,.74,.72',.52,.26),'steel':('.424,.506,.58',.84,.29),
 'blue':('.13,.37,.59',.44,.28),'red':('.75,.18,.12',.44,.29)}
study='示意'
def ring(ro,ri,h):return f'pipe({ro},{ri},{h},segs=72)'
def cyl(r,h,n=64):return f'cyl({r},{h},segs={n})'
def mv(shape,x=0,y=0,z=0):return f'{shape} | move({x:.7f},{y:.7f},{z:.7f})'
def turn(shape,a):return f'{shape} | rot(0,0,{a*180/pi:.6f})'
def rounded(x,y,z,b):return f'box({x},{y},{z}) | bevel(all,{b},segs=3)'
def bore(shape,r,h,x=0,y=0,n=40):return shape+' | cut('+mv(cyl(r,h,n),x,y,0)+')'
def around(n,r,phase=0):
    for i in range(n):
        a=i*2*pi/n+phase
        yield i,a,cos(a)*r,sin(a)*r
def caps(r,length):
    return [(round(x+r*cos(a),5),round(r*sin(a),5)) for x,a0 in [(0,-pi/2),(-length,pi/2)] for a in [a0+pi*i/40 for i in range(41)]]
def revolve(points):return f'revolve({points},segs=80)'
def hexbolt(m,h):
    # One socket head with fused shank. Thread and tool socket are approximations.
    profile=[(0,0),(.45*m,0),(.5*m,-.5),(.5*m,-h),(.8*m,-h),(.8*m,-h-m+.55),(.72*m,-h-m),(0,-h-m)]
    return revolve(profile)+f' | cut({mv(cyl(.44*m,1.22*m,6),0,0,-h-m)})'
axes=[
 (1.,'3HAC050383-001','3HAC062042-002','21522012-428',79.5,8,25,4,252,255),
 (1.,'3HAC050383-001','3HAC062042-002','21522012-428',79.5,8,25,4,257,261),
 (.94,'3HAC044557-001','3HAC039803-001','21522012-426',74.5,6,20,4,262,265),
 (.59,'3HAC021799-003','','3HAB3772-81',41.,6,20,4,273,276),
 (.50,'3HAC021800-003','3HAC021304-001','',0,6,20,3,282,285),
 (.50,'3HAC021800-003','3HAC6779-1','',0,6,20,3,305,308)]
def build(j):
    global pieces,lines
    pieces=[];lines=['# IRB 1600 X-145 / internal study. Dimensions in mm. Not production CAD.','units("mm")']
    f,motor,gearbox,oring,diam,m,l,count,p,fast=axes[j-1]
    def add(group,title,solid,mat,z,explode,x=0,y=0,ref='',source='',known='',stage=0):
        if group in ('传动','减速端'):z+=8.
        key=f'S{j}_{len(pieces)+1:03d}'
        color,metal,rough=palette[mat]
        lines.append(f'{key} = {mv(solid,x,y,z)} | smooth(32) | mat("svc_{mat}",color=({color}),metallic={metal},roughness={rough})')
        pieces.append(dict(id=key,axis=j,group=group,title=title,ref=ref,source=source,known=known,
                           grade='规格有据' if known else '总成有据' if source else study,
                           shift=[round(v*f,5) for v in explode],stage=stage))
    def bearing(group,z,e):
        # Deep-groove demonstration. Revolved groove radius 3.18, balls radius 3.
        def race(inner):
            a=11.7 if inner else 16.3
            solid=ring(a*f,7.05*f,11*f) if inner else ring(21*f,a*f,11*f)
            return solid+f' | cut(torus({14*f},{3.18*f},segs=72,rings=24))'
        add(group,'轴承外圈',race(False),'zinc',z,(0,0,e-9),stage=1)
        add(group,'轴承内圈',race(True),'inox',z,(0,0,e+10),stage=2)
        for i,a,x,y in around(12,14*f):
            add(group,f'滚珠 {i+1:02}',f'sphere({3*f},segs=24,rings=14)','inox',z,(0,0,e),x,y,stage=3)
        for s in [-1,1]:
            add(group,'保持架侧环 '+('A' if s<0 else 'B'),ring(15.8*f,12.2*f,.75*f),'gold',z+s*3.45*f,(0,0,e+s*4),stage=4 if s<0 else 5)
    # Rear feedback and housing
    add('后盖','反馈端盖',cyl(34*f,11*f)+' | bevel(outer_rim,'+str(2*f)+',segs=3)','slate',-152*f,(0,0,-228))
    add('后盖','旋变示意环',ring(28*f,14*f,8*f),'copper',-141*f,(0,0,-210))
    add('后盖','反馈转子',ring(13*f,7.1*f,9*f),'steel',-141*f,(0,0,-210))
    add('后盖','尾端座',ring(49*f,21.05*f,10*f),'slate',-128*f,(0,0,-191))
    bearing('后轴承',-128*f,-162)
    motor_source=f'PM {p} · SP '+('13/21' if j<=2 else '13/25' if j==3 else '25')
    add('壳体','电机外套',ring(49*f,44.25*f,102*f),'slate',-72*f,(0,0,-110),ref=motor,source=motor_source)
    for i,a,x,y in around(24,50.5*f,pi/24):
        add('壳体',f'散热筋 {i+1:02}',turn(rounded(3*f,3*f,95*f,.7*f),a),'steel',-72*f,(0,0,-110),x,y)
    for ii in [-1,1]:
        add('壳体','电机端箍',ring(50*f,49.08*f,3*f),'zinc',(-72+ii*49.5)*f,(0,0,-110))
    for i,z in enumerate([-103,-75]):
        label=['信号接口','动力接口'][i]
        add('壳体',label,ring(9*f,6.8*f,19*f)+' | rot(0,-90,0)','black',z*f,(-12,0,-110),-61.8*f,source=f'PM {p}')
        add('壳体',label+'锁母',ring(11*f,9.1*f,5*f)+' | rot(0,-90,0)','zinc',z*f,(-12,0,-110),-56*f)
    add('定子','叠片背铁',ring(44*f,36.7*f,68*f),'steel',-72*f,(0,0,-4))
    for i,a,x,y in around(12,30*f):
        add('定子',f'定子齿 {i+1:02}',turn(rounded(13*f,5*f,68*f,.4*f),a),'zinc',-72*f,(0,0,-4),x,y)
        coil=rounded(10*f,11*f,81*f,2*f)+' | cut('+rounded(14*f,5.6*f,69*f,1*f)+')'
        add('定子',f'铜绕组 {i+1:02}',turn(coil,a),'copper',-72*f,(0,0,-4),x,y)
    add('转子','转子铁芯',ring(18.5*f,7.02*f,67*f),'steel',-72*f,(0,0,101))
    for i,a,x,y in around(8,20*f):
        add('转子',f'磁极 {i+1:02}',turn(rounded(2.8*f,13*f,66*f,.55*f),a),'blue' if i%2 else 'red',-72*f,(0,0,101),x,y)
    add('转子','电机轴',cyl(7*f,179*f+8)+' | bevel(outer_rim,'+str(.65*f)+',segs=2)','inox',-55.5*f+4,(0,0,101))
    bearing('前轴承',-16*f,129)
    pitch=52*f+m+1
    flange=ring(pitch+1.14*m,21.1*f,10*f)
    for i,a,x,y in around(count,pitch,pi/4):flange=bore(flange,m*.56,30,x,y)
    add('安装','电机安装法兰',flange,'zinc',-5*f,(0,0,158),source=f'PM {p}')
    add('安装','前端轴承座',ring(49*f,21.1*f,11*f),'steel',-15.5*f,(0,0,158))
    if diam:
        add('安装','电机 O 形圈',f'torus({diam/2+1.5},1.5,segs=88,rings=16)','black',1.5,(0,0,181),ref=oring,source='SP 21' if j<=2 else 'SP 25',known=f'内径 {diam:g} × 3 mm')
    for i,a,x,y in around(count,pitch,pi/4):
        add('安装',f'安装螺钉 {i+1}',hexbolt(m,l),'inox',l-10*f-1.65,(0,0,112),x,y,source=f'PM {fast}',known=f'{count} × M{m} × {l}')
        add('安装',f'平垫圈 {i+1}',ring(.98*m,.54*m,1.6),'gold',-10*f-.8,(0,0,140),x,y)

    if j<=4:
        # Demonstration of the first external mesh only. Not the ABB reduction ratio.
        mod=1.6*f
        distance=40*mod
        pinion=f'gear(20,m={mod},h={15*f},bore={7.1*f})'
        driven=f'gear(60,m={mod},h={15*f},bore={12.1*f})'
        for _,a,x,y in around(6,31*f):driven=bore(driven,8.5*f,45*f,x,y)
        add('传动','输入小齿轮',pinion,'gold',25*f,(0,0,209),ref=motor,source=motor_source,stage=1)
        add('传动','从动齿轮',turn(driven,pi/60),'zinc',25*f,(0,0,209),-distance,stage=2)
        add('传动','输出轴',cyl(12*f,69*f),'steel',47*f,(0,0,254),-distance,stage=3)
        add('传动','轮毂',ring(20*f,12.1*f,9*f),'steel',37*f,(0,0,232),-distance,stage=4)
        add('减速端','输出端轴承座',ring(41*f,12.3*f,14*f),'slate',51*f,(0,0,272),-distance)
        add('减速端','减速壳体示意' if j>2 else '共用箱体局部示意',ring(88*f,82*f,39*f),'ivory',36*f,(0,0,302),-35*f,ref=gearbox,source='PM 323 · SP 13/21' if j<=2 else 'PM 329 · SP 13' if j==3 else 'PM 329')
        # Concentric stepped cover, with an offset shaft opening.
        lid=bore(cyl(88*f,7*f),14*f,40,-29*f,0)
        for _,a,x,y in around(10,76*f):lid=bore(lid,3.4*f,20,x,y)
        add('减速端','减速端盖示意',lid,'ivory',62*f,(0,0,344),-35*f)
        add('减速端','输出端法兰',ring(32*f,12.1*f,10*f),'zinc',73*f,(0,0,369),-distance)
    else:
        # Distinct belt loops for J5 and J6. The pitch and centres are illustrative.
        spacing=64 if j==5 else 52
        rad=12
        for i,x in enumerate([0,-spacing]):
            add('传动',['电机带轮','从动带轮'][i],f'gear(22,m=1,h=9,bore={3.55 if not i else 5.1})','zinc',12.0,(0,0,238),x,stage=1+i)
            for sign in [-1,1]:
                add('传动','带轮侧挡圈',ring(13.45,3.55 if not i else 5.1,1.1),'slate',12+sign*5.1,(0,0,238+sign*13),x,stage=4+i)
        # The teeth and backing are one belt, rather than a collection of overlapping teeth.
        profile=caps(12.08,spacing)
        teeth=[(-t+dx,12.08-h) for t in range(6,spacing-4,4) for dx,h in [(1.3,0),(.7,1.1),(-.7,1.1),(-1.3,0)]]
        inner=profile[:41]+teeth+profile[41:]+[(-spacing-x,-y) for x,y in teeth]
        belt=f'extrude2d({caps(14.15,spacing)},-4,4,holes={[inner[::-1]]})'
        add('传动',f'J{j} 同步带',belt,'black',12,(0,0,238),ref=gearbox,source='PM 282 · SP 25' if j==5 else 'PM 306 · SP 25',stage=3)
        add('减速端','传动轴',cyl(5,40),'inox',24,(0,0,283),-spacing)
        add('减速端','轴承支座',ring(17,5.2,15),'steel',27,(0,0,307),-spacing)
        bracket=rounded(48,52,4,1)
        bracket=bore(bracket,17.4,20)
        for _,a,x,y in around(4,23,pi/4):bracket=bore(bracket,2.6,15,x,y)
        add('减速端','支架示意',bracket,'ivory',33,(0,0,346),-spacing,source=f'PM {p}')
    text='\n'.join(lines)+'\n'
    path=out/f'J{j}.sculta'
    path.write_text(text,encoding='utf8')
    res=subprocess.run([D.parents[1]/'sculta-0.4.7/sculta.exe','eval','--scene','--no-fs','--strict','--json','-o',out/f'J{j}.glb','-'],
                       input=text,encoding='utf8',capture_output=True)
    if res.returncode:raise ValueError((res.stderr+res.stdout)[:730])
    report=json.loads(res.stdout)
    assert not report['warnings'],report['warnings'][:1]
    assert len(report['parts'])==len(pieces)
    for d in pieces:
        data=report['parts'][d['id']]
        assert data['watertight'] and data['consistent_winding'] and data['volume']>0 and not any(data[k] for k in ['boundary_edges','non_manifold_edges','degenerate_faces','nan_verts'])
        d['min']=data['bbox_min'];d['max']=data['bbox_max']
        d['size']=data['size']
    print('Sculta strict',j,len(pieces),flush=True)
    return pieces
if __name__=='__main__':
    all_parts=sum([build(i) for i in range(1,7)],[])
    (out/'items.json').write_text(json.dumps(all_parts,ensure_ascii=False,indent=1),'utf8')
    with (out/'BOM.csv').open('w',encoding='utf-8-sig',newline='') as csvfile:
        w=csv.writer(csvfile)
        w.writerow(['项目编号','轴','分组','零件','资料级别','关联总成或备件','依据','已确认规格','模型X mm','模型Y mm','模型Z mm'])
        for d in all_parts:w.writerow([d['id'],d['axis'],d['group'],d['title'],d['grade'],d['ref'],d['source'],d['known'],*[round(v,3) for v in d['size']]])
    from service_guide import generate
    generate()
