"""Generate the editable Sculta-Pipe assembly in local frames."""
from motion import *
from pathlib import Path
import json, subprocess
D=Path(__file__).resolve().parent
palette={
'iron':('.28,.335,.39',.74,.33), 'gun':('.16,.20,.25',.65,.31),
'steel':('.69,.75,.81',.82,.26), 'bright':('.89,.92,.96',.86,.21),
'alu':('.76,.8,.84',.63,.32), 'brass':('.95,.58,.23',.73,.25),
'rod':('.92,.46,.16',.68,.32), 'black':('.075,.09,.12',.3,.42),
'cut':('.97,.23,.065',.38,.31), 'blue':('.035,.55,.8',.46,.28),
'navy':('.095,.19,.26',.55,.3), 'ivory':('.89,.87,.76',.2,.33)}
lines=['# IRB 1600 workstation  |  Local link frames. Rig with assemble.py.','units("mm")']
groups={}
def add(group,name,shape,mat,smooth=36):
    tag=group+'_'+name
    rgb,m,r=palette[mat]
    lines.append(f'{tag} = {shape} | smooth({smooth}) | mat("{mat}",color=({rgb}),metallic={m},roughness={r})')
    groups[tag]=group
def at(shape,x,y,z):
    return f'{shape} | move({x:.6f},{y:.6f},{z:.6f})'
def cylinder(r,h,x,y,z,axis='z',segments=64,b=0):
    shape=f'cyl({r},{h},segs={segments})'
    if b: shape+=f' | bevel(outer_rim,{b},segs=3)'
    return at(shape+{'x':' | rot(0,90,0)','y':' | rot(90,0,0)','z':''}[axis],x,y,z)
def pipe(r,ri,h,x,y,z,axis='z'):
    return at(f'pipe({r},{ri},{h},segs=64)'+{'x':' | rot(0,90,0)','y':' | rot(90,0,0)','z':''}[axis],x,y,z)
def box(a,b,c,x,y,z,v=0):
    return at(f'box({a},{b},{c})'+(f' | bevel(all,{v},segs=2)' if v else ''),x,y,z)

palette.update(orange=('.99,.375,.042',.28,.28), ink=('.058,.084,.108',.43,.34),
               ice=('.018,.82,.82',.45,.24), white=('.91,.94,.96',.26,.34),
               deck=('.3,.365,.42',.66,.46),yellow=('.99,.76,.21',.31,.29))
def part(g,n,shape,m='orange'): add(g,n,shape,m)
def label(g,n,string,size,x,y,z,m,front=False):
    direction=' | rot(90,0,0)' if front else ''
    shape=f'text3d("{string}",height={size},depth=0.8) | align(x,center,0) | align(y,center,0)'+direction
    part(g,n,at(shape,x,y,z),m)
def bolt(g,n,x,y,z,r=5,axis='z'):
    part(g,n,cylinder(r,4,x,y,z,axis,6,.55),'bright')
def disk(g,n,r,length,x,y,z,axis,m,b=1):
    part(g,n,cylinder(r,length,x,y,z,axis,64,b),m)
def arm(g,n,contour,w,center,material,bevel):
    shape=f'extrude2d({contour},{-w/2},{w/2}) | bevel(all,{bevel},segs=3) | rot(90,0,0)'
    part(g,n,at(shape,0,center,0),material)
def cable(g,n,pts,r=7,m='ink'):
    part(g,n,f'tube({pts},r={r})',m)


palette.update(red=('.89,.06,.055',.24,.3),pearl=('.91,.91,.90',.21,.27), anthracite=('.17,.205,.237',.58,.35),teal=('.04,.72,.72',.48,.31))
def cap(g,n,x,y,z,r,ax='z',sign=1):
    disk(g,n+'Rim',r,5,x,y,z,ax,'steel',.7)
    pt=np.array([x,y,z])+np.eye(3)['xyz'.index(ax)]*sign*2.4
    part(g,n+'Hex',cylinder(r*.52,1.0,*pt,ax,6,.15),'ink')
g='Bench'
part(g,'Slab',box(2050,1880,96,0,0,-54,24),'gun')
part(g,'Edge',box(2046,1876,9,0,0,-20,4),'steel')
part(g,'Surface',box(2050,1880,22,0,0,-11,9),'deck')
for i in range(-6,7):
    part(g,'Track'+str(i+6),box(10,1840,1,i*150,0,0),'ink')
    part(g,'Rail'+str(i+6),box(2,1840,1.1,i*150+6,0,0),'steel')
for i in range(14):
    for j in range(6):
        x,y=142*i-923.,j*340-850
        disk(g,f'Bush{i}_{j}',12,.8,x,y,0,'z','steel',.25)
        disk(g,f'Hole{i}_{j}',8,1.2,x,y,0,'z','ink',.25)
for i in range(4):
    disk(g,'Foot'+str(i),76,45,900*(-1)**i,795*(-1)**(i//2),-119,'z','ink',6)
part(g,'ID',box(610,6,60,0,-941,-61,2),'ink')
label(g,'Station','OV   -   CELL     16',34,0,-944.1,-61,'white',True)
for i in range(2):
    u=(-1)**i
    for j in range(7):
        part(g,f'Mark{i}_{j}',at('box(29,4,44) | rot(0,30,0)',u*(540+58*j),-939,-58),'yellow')
for j,site in enumerate(STATIONS):
    x,y=site[:2]
    n='AB'[j];clr=('ice','yellow')[j]
    for k,(w,h,z,b,m) in enumerate([(330,296,17,34,'ink'),(324,290,36,5,clr),(324,290,57,38,'iron'),(82,154,107,58,'alu')]):
        part(g,n+'Layer'+str(k),box(w,h,b,x,y,z,min(7,b*.25)),m)
    part(g,n+'Cover',box(322,288,2,x,y,77,0.6),'anthracite')
    for k in range(4):
        cap(g,n+'Anchor'+str(k),x+129*(-1)**k,y+110*(-1)**(k//2),80,11)
    for u in (-1,1):
        part(g,n+'Rail'+str(u+1),box(13,154,2,x+117*u,y,79,.7),clr)
    part(g,n+'Tag',box(131,96,3,x,y-223,1,1),'ink')
    label(g,n,n,60,x,y-223,2.5,clr)
    for k in range(2):
        part(g,n+'TagBar'+str(k),box(5,72,3,x+55*(-1)**k,y-223,2,1),clr)
# Custom sensor test block
g='Load'
part(g,'Billet',box(128,128,128,0,0,0,7),'teal')
part(g,'Plate',box(90,1.5,53,0,-64,0,.5),'ink')
label(g,'Serial','A-16',26,0,-65,0,'white',True)
for j in range(4):
    cap(g,'Bolt'+str(j),46*(-1)**j,46*(-1)**(j//2),65,6)
for j,(r,z,m) in enumerate([(39,64,'gun'),(32,66,'steel'),(26,68,'ink'),(15,70,'brass'),(10,72,'gun')]):
    disk(g,'Socket'+str(j),r,3,0,0,z,'z',m,.8)
for i in range(3):
    part(g,'Slot'+str(i),box(83,2,3,0,-63.7,36+7*i,0.6),'iron')
# ISO flange adapter and parallel tooling, X along tool
g='J6'
for k,(r,h,x,m) in enumerate([(31,9,4.5,'steel'),(39,13,15,'ink'),(40,5,24,'iron'),(39,14,33,'steel'),(45,9,43,'gun')]):
    disk(g,'Coupler'+str(k),r,h,x,0,0,'x',m,1.2)
part(g,'Module',box(72,88,286,81,0,0,12),'ink')
part(g,'Rail',box(12,85,282,121,0,0,3),'steel')
part(g,'Rack',box(9,42,278,131,0,0,2),'gun')
for i in range(2):
    u=(-1)**i
    part(g,'Panel'+str(i),box(50,4,185,80,44*u,0,1.8),'iron')
    for j in range(4):
        cap(g,f'Bolt{i}_{j}',65+30*(j%2),47*u,82*(-1)**(j//2),5,'y',u)
    part(g,'Status'+str(i),box(9,4,70,79,47*u,0,1.5),'ice')
    for j in range(6):
        part(g,f'Vent{i}_{j}',box(29,2,4,80,-46.4,u*(43+6*j),.7),'ink')
    disk(g,'Socket'+str(i),8,20,40,0,u*85,'x','brass',1)
    cable(g,'Tube'+str(i),[(38,0,u*85),(23,0,u*85),(12,-14,u*70),(16,-22,u*45),(20,-15,u*30)],4,'ink')
for g,u in [('Left',-1),('Right',1)]:
    part(g,'Slide',box(29,69,35,-96,0,u*9,4),'iron')
    part(g,'Arm',box(168,67,18,-16,0,u*9,3),'gun')
    part(g,'Tip',box(12,67,18,73,0,-u*9,1.5),'brass')
    part(g,'Mark',box(11,67,18,53,0,u*9,1),'yellow')
    for j in range(3):
        cap(g,'Bolt'+str(j),-80+j*23,-33,u*9,5,'y',-1)
    for j in range(6):
        part(g,'Rib'+str(j),box(3,48,1,-13+j*10,0,18*u,.35),'steel')
# Only the workcell, load and tooling are from Sculta. The robot is from original STEP solids.
if __name__=='__main__':
    script='\n'.join(lines)+'\n'
    (D/'cell.sculta').write_text(script,encoding='utf8')
    (D/'groups.json').write_text(json.dumps(groups,indent=2))
    result=subprocess.run([D.parents[1]/'sculta-0.4.7/sculta.exe','eval','--scene','--no-fs','--strict','--json','-o',D/'cell.glb','-'],input=script,encoding='utf-8',capture_output=True)
    if result.returncode: raise SystemExit((result.stderr+result.stdout)[:1400])
    data=json.loads(result.stdout)
    (D/'sculta-check.json').write_text(result.stdout,encoding='utf8')
    print(len(groups),len(data['parts']),data['warnings'][:5])
    assert set(groups)==set(data['parts'])
