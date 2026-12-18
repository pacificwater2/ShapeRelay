"""Illustrative drives in the local coordinates of their supporting castings. mm / degrees."""
from motion import *
from transmission import A as motor_map,TRAIN,wrist_frames
import json
I=np.eye(3)
Z=np.zeros(3)
records=json.loads((D/'service/items.json').read_text('utf8'))
parts={j:[d for d in records if d['axis']==j] for j in range(1,7)}
viewvec={1:[-.89,-.78,-.38],2:[-.92,.36,-.56],3:[.87,.33,-.45],
         4:[1.,.55,.38],5:[1.,.68,.45],6:[1.,-.72,.48]}
# Host, motor flange origin, basis of the Sculta motor, visual scale, driven rotation relative to the host.
# The output line of the first four drives coincides with the joint axis.
def coaxial(origin,r,scale,dist,sign,host):
    return host,np.array(origin)+r[:,0]*dist*scale,r,scale,sign
mounts={
 1:coaxial([0,0,249],Rx(180),1.0,64,1,1),
 2:coaxial([150,-44,486.5],Rx(90)@Rz(180),.87,64,-1,1),
 3:coaxial([0,-37,0],Rx(90)@Rz(180),.78,64*.94,1,3),
 4:coaxial([233,0,0],Ry(90)@Rz(90),.67,64*.59,1,3),
 5:(3,np.array([103,81,48]),Ry(90)@Rz(90),.76,1),
 6:(3,np.array([103,81,-59]),Ry(90)@Rz(90),.76,1)}
def spacing(j):
    return [64.,64.,64*.94,64*.59,64.,52.][j-1]
def point(j):
    return np.array([-spacing(j),0.,0.])
def drivepath(j):
    return '/World/Model/J%d/Drive%d'%(mounts[j][0],j)

def size_factor(j):return (1,1,.94,.59,.5,.5)[j-1]
def group(d):
    g,n=d['group'],d['title']
    if g in ('前轴承','后轴承'):
        a='Front' if g=='前轴承' else 'Rear'
        return a+('Ball'+n[-2:] if n.startswith('滚珠') else 'Cage' if n.startswith('保持架') else 'Inner' if '内' in n else 'Outer')
    if g=='安装':return 'Plate'
    if g=='后盖':return 'Encoder' if n=='反馈转子' else 'Cap'
    if g=='壳体':return 'Barrel'
    if g=='定子':
        if n=='叠片背铁':return 'Iron'
        direction=Rz((int(n[-2:])-1)*30)[:2,0]
        return 'BackCoils' if direction@viewvec[d['axis']][:2]<-.35 else 'Windings'
    if g=='转子':return 'Rotor'
    if g=='传动':
        if '同步带' in n:return 'Belt'
        if d['stage']==1 or (d['axis']>=5 and d['stage']==4):return 'Input'
        return 'Output'
    if n in ('输出端法兰','传动轴'):return 'Coupling'
    return 'Box'
def angles(j,q):
    motor=float(motor_map[j-1]@q)
    output=-motor/3 if j<=4 else motor
    cage=motor*(14-3)/(2*14)
    return motor,output,cage
def bearing_ball(k,f,cage):
    # Pure rolling at illustrative 11 / 17 mm race contacts. Outer ring fixed.
    a=(k-1)*30
    p=Rz(a)[:,0]*(14*f)
    r=Rz(-14/3*cage)
    return Rz(cage)@p-r@p,r
def marker(j,degrees):
    # A painted stripe travels continuously around the closed belt.
    length=spacing(j);r=14.16
    arc=math.pi*r
    t=(degrees*math.pi/180*r)%(2*(length+arc))
    if t<length:return np.array([-t,r,20]),I
    t-=length
    if t<arc:
        rot=Rz(math.degrees(t/r))
        return point(j)+r*rot[:,1]+[0,0,20],rot
    t-=arc
    if t<length:return np.array([t-length,-r,20]),Rz(180)
    rot=Rz(180+math.degrees((t-length)/r))
    return r*rot[:,1]+[0,0,20],rot
groups={j:sorted(set(group(d) for d in parts[j])|({'Stripe'} if j>=5 else set())) for j in parts}
# A spread is a display transform only, added after rotation around the seated shaft axis.
shifts={'Cap':-174,'Encoder':-174,'Barrel':-93,'Iron':-18,'Windings':-18,'BackCoils':-18,'Rotor':52,'Plate':126,
        'Input':179,'Output':179,'Box':257,'Coupling':302,'Belt':179,'Stripe':179}
def group_pose(j,key,phase,mode='closed',spread=0.,joint=None):
    motor,out,cage=phase
    f=size_factor(j)
    if mode=='section' and key in ('Barrel','Iron','Windings','Box','Plate','RearOuter','FrontOuter','Cap'):
        return np.array([0,0,-120000.]),I
    if mode=='bearing' and not key.startswith('Front') or mode=='gear' and key not in ('Input','Output','Belt','Stripe'):
        return np.array([0,0,-120000.]),I
    p,r=Z,I
    if key in ('Rotor','Encoder','Input','RearInner','FrontInner'):r=Rz(motor)
    if key in ('Output','Coupling'):
        angle=mounts[j][4]*joint if joint is not None and key=='Coupling' and j<=4 else out
        r=Rz(angle);p=point(j)-r@point(j)
    if key.endswith('Cage'):r=Rz(cage)
    if 'Ball' in key:p,r=bearing_ball(int(key[-2:]),f,cage)
    if key=='Stripe':p,r=marker(j,motor)
    if mode=='spread' or mode=='bearing':
        dz=shifts.get(key,(-135 if key.startswith('Rear') else 90))-230
        if mode=='bearing':dz= -32 if key.endswith('Outer') else 32 if key.endswith('Inner') else 0
        p=p+[0.,0.,dz*f*spread]
    return p,r
def casing(h):return '/World/Model/J%d/Casting'%h
def updates(q,selected=0,mode='section',spread=0.,detail=False,layer=None):
    host=mounts[selected][0] if selected else None
    parked=np.array([0.,0.,-120000.])
    inside=layer=='inside'
    shell=layer=='shell'
    shaft=(mode in ('shaft','tip','belts') and selected>0) or (inside and not selected)
    if layer is not None:
        for name in ('Bench','J1','J3'):
            yield '/World/Model/'+name+'/Casting',(parked if inside else Z,I)
    yield TRAIN,(Z if shaft and not shell else parked,I)
    for name,pair in wrist_frames(q):yield TRAIN+'/'+name,pair
    for h in [2,4,5,6]:
        clear=(detail and mode in ('gear','bearing','spread') and h in (2,4)) or (shaft and h in (4,5,6))
        yield casing(h),(parked if (inside if layer else clear) else Z,I)
    for h in [1,3]:
        # Remove only the foreground casting, retaining a rear section in wide views.
        yield casing(h)+'/Body',(parked if not layer and h==host else Z,I)
        yield casing(h)+'/Cut',(Z if not layer and h==host and not shaft and (not detail or mode in ('open','section')) else parked,I)
    for j,(h,p,r,scale,sign) in mounts.items():
        path=drivepath(j)
        hide=shell or (h==host and selected!=j and detail) or (shaft and h==3 and (j>=5 or detail))
        yield path,(parked if hide else p,r*scale)
        phase=angles(j,q)
        style=mode if j==selected else ('section' if inside else 'closed')
        for key in groups[j]:
            yield path+'/'+key,group_pose(j,key,phase,style,spread,q[j-1])
def frame(j,frames):
    h,p,r,scale,_=mounts[j]
    base,rot=frames['J'+str(h)]
    return base+rot@p,rot@r,scale
