"""Sculta transmission study. Parts are local to moving bearing frames, not ABB production geometry."""
from service_model import *
from transmission import wrist_frames,TRAIN
from motion import ik,HOME,usd
from service_check import read_meshes
import numpy as np
def xaxis(shape,x=0,y=0,z=0):
    return mv(shape+' | rot(0,90,0)',x,y,z)
def yaxis(shape,y):
    return mv(shape+' | rot(-90,0,0)',0,y,0)
def bevel():
    # A faceted 1:1 mitre gear. Matching pitch cones at 45 degrees. Sectioned trapezoid teeth.
    def profile(height):
        return [(round(r*height*cos((i+b)*2*pi/18),5),round(r*height*sin((i+b)*2*pi/18),5))
                for i in range(18) for b,r in [(-.39,.85),(-.14,1.074),(.14,1.074),(.39,.85)]]
    return f'loft({[(h,profile(h)) for h in (8.,14.)]}) | cut('+mv(cyl(3.15,26),0,0,11)+')'
def belt(side):
    def path(t):
        a=math.acos((24.07-12.035)/78)
        return [(round(side*(c+(r+t)*math.cos(q)),6),round((r+t)*math.sin(q),6))
              for c,r,lo,hi in [(78,12.035,-a,a),(0,24.07,a,2*pi-a)]
              for q in np.linspace(lo,hi,55)]
    return f'extrude2d({path(2.1)},-5,5,holes={[path(.12)[::-1]]}) | rot(90,0,90)'
def generate():
    lines=['# Kinematic study only. Each part in millimetres in its group frame.','units("mm")']
    items={}
    def add(group,n,shape,color):
        k=group+'_'+str(len(items)+1).zfill(3)
        a,b,c=palette[color]
        lines.append(f'{k} = {shape} | smooth(26) | mat("svc_{color}",color=({a}),metallic={b},roughness={c})')
        items[k]={'group':group,'name':n}
    for side,key,x,at,base,color in [(-1,'5',145,443,11,'gold'),(1,'6',105,476,5,'teal')]:
        sh='Tube' if key=='5' else 'Core'
        motor='M'+key
        case='Case'+key
        add(case,'电机后端盖',xaxis(ring(29,6,7),-96),'slate')
        add(case,'电机座',xaxis(ring(31,6,5),-14),'steel')
        for i,a,y,z in around(8,22):
            if z>6:continue
            add(case,'铜绕组',xaxis(ring(6,3.6,68),-54,y,z),'copper')
        add(motor,'转子',xaxis(cyl(14,64),-55),'steel')
        add(motor,'电机轴',xaxis(cyl(5.6,109),-46),'zinc')
        for i,a,y,z in around(4,14.3):
            add(motor,'磁极标记',mv('box(59,1.2,7) | rot('+str(i*90)+',0,0)',-55,y,z),'blue' if i%2 else 'red')
        add(motor,'主动带轮',xaxis(ring(12.035,5.68,12)),'zinc')
        add(motor,'转向标记',mv('box(.3,5,2)',6.16,9,0),'gold')
        add('Belt'+key,'同步带包络',belt(side),'black')
        add('Index'+key,'带面运动标记','box(9,.18,2.5)',color)
        add(sh,'从动带轮',xaxis(ring(24.07,base+.15,12),x),color)
        add(sh,'转向标记',mv('box(.3,10,2)',x+6.16,18,0),'ivory')
        add(sh,'同轴外套管' if key=='5' else '内传动轴',xaxis(ring(base,7 if key=='5' else 2,at-x+12),(x+at)/2),color)
        for u in (x+16,at-18):
            add(sh,'轴环',xaxis(ring(base+2,base+.1,6),u),'zinc')
        gear=lambda bore:f'gear(24,m={34/24},h=9,bore={bore})'
        add(sh,'接口齿轮',xaxis(gear(base+.15),at),color)
        length=600-at
        k='Counter'+key
        add(k,'平行轴输入齿轮',xaxis(turn(gear(4.6),pi/24)),'zinc')
        add(k,'平行轴',xaxis(cyl(4.45,length-10),(length-22)/2),color)
        for u in (13,length-25):
            add(k,'轴套',xaxis(ring(7,4.55,7),u),'slate')
            add('Carrier','支承外环',xaxis(ring(10,7.2,8),at+u,side*34,0),'steel')
        add(k,'轴端销',xaxis(cyl(3,9),length-11.5),'steel')
        add(k,'转向锥齿轮',mv(bevel()+' | rot(0,-90,0)',length),color)
        add('Bevel'+key,'横轴锥齿轮',bevel()+' | rot(90,0,0)','zinc')
        if key=='5':
            add('Bevel5','摆动输入轴',yaxis(cyl(3,21),-17),color)
            add('Carrier','摆动等效减速级',mv(yaxis(ring(23,3.3,11),-25),600,-34,0),'slate')
            add('Pitch','J5 摆动输出',yaxis(cyl(20,6),-68),color)
            add('Pitch','摆动指示臂',mv('box(46,4,6)',21,-72,0),'gold')
            add('Pitch','摆动支臂',mv('box(7,52,6)',39,-46,0),'gold')
            add('Pitch','支臂末端环',xaxis(ring(22,17.1,6),39),'gold')
        else:
            add('Bevel6','穿过摆动轴的横轴',yaxis(cyl(3,20),-17),color)
    add('Cross','末级主动锥齿轮',bevel()+' | rot(-90,0,0)','teal')
    add('Final','末级从动锥齿轮',bevel()+' | rot(0,90,0)','zinc')
    add('Final','末级输入轴',xaxis(cyl(3,28),21),'steel')
    add('Pitch','工具等效减速级',xaxis(ring(17,3.3,13),36),'slate')
    add('Tool','工具输出轴',xaxis(cyl(10,15),51),'teal')
    add('Tool','工具法兰',xaxis(cyl(24,6),62),'zinc')
    add('Tool','法兰标记',mv('box(1,13,3)',65.52,15,0),'gold')
    for i,x in enumerate((206,304,388)):
        add('Carrier','J4 管轴支承',xaxis(ring(22,14,9),x),'steel')
        add('Carrier','支承标记',mv('box(8,2,6)',x,22,0),'gold')
    add('Carrier','J4 管轴剖面',xaxis(ring(19,15,149)+' | cut('+mv('box(52,30,160)',0,13,0)+')',124+180),'slate')
    text='\n'.join(lines)+'\n'
    (out/'Wrist.sculta').write_text(text,'utf8')
    res=subprocess.run([D.parents[1]/'sculta-0.4.7/sculta.exe','eval','--scene','--no-fs','--strict','--json','-o',out/'Wrist.glb','-'],input=text,encoding='utf8',capture_output=True)
    if res.returncode:raise RuntimeError(res.stderr[:1100]+res.stdout[:150])
    data=json.loads(res.stdout)
    assert set(data['parts'])==set(items) and not data['warnings']
    assert all(d['watertight'] and d['consistent_winding'] and d['volume']>0 for d in data['parts'].values())
    (out/'wrist.json').write_text(json.dumps(items,ensure_ascii=False,indent=1),'utf8')
    print('Sculta wrist components',len(items))
def author(s,standalone=False):
    from wrist_scene import mesh,material,Gf,UsdGeom,Vt
    from pxr import UsdShade
    from wrist_scene import xform
    import numpy as np
    root='/World/Wrist' if standalone else TRAIN
    xform(s,root,(np.zeros(3) if standalone else np.array([0.,0.,-120000.]),np.eye(3)))
    frames=dict(wrist_frames(np.zeros(6) if standalone else ik(HOME)))
    for k,v in frames.items():xform(s,root+'/'+k,v)
    items=json.loads((out/'wrist.json').read_text('utf8'))
    for key,v,norm,t,mat in read_meshes('Wrist',True):
        d=items[key];m='/World/Looks/'+mat['name']
        shade=UsdShade.Material.Get(s,m)
        if not shade:
            pbr=mat['pbrMetallicRoughness']
            shade=material(s,m,pbr['baseColorFactor'],pbr['metallicFactor'],pbr['roughnessFactor'])
        obj=mesh(s,root+'/'+d['group']+'/'+key,v,t.ravel(),shade)
        obj.CreateNormalsAttr(Vt.Vec3fArray.FromNumpy(np.ascontiguousarray(norm,dtype=np.float32)))
        obj.SetNormalsInterpolation('vertex')
        obj.GetPrim().SetDisplayName(d['name'])
        obj.GetPrim().SetCustomDataByKey('evidence','Illustrative transmission. Not ABB CAD.')
if __name__=='__main__':
    import numpy as np
    generate()
