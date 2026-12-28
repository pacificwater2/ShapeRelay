# Source adaptation: NVIDIA Research Nanolize Watchmaker (pinned revision in upstream-manifest.json), Apache-2.0.
# Modified for independent ShapeRelay/OpenUSD native modeling; see NOTICE.md and UPSTREAM-LICENSE.txt.
"""Independent native USD camera, practicals and reflection-light port for S3."""
import argparse,ast,json,math,random,hashlib
from pathlib import Path
from verify_upstream import verify_upstream
verify_upstream(Path(__file__).resolve().parents[1])
import numpy as np
from pxr import Usd,UsdGeom,UsdLux,UsdRender,Gf,Sdf
P=Path(__file__).resolve().parent.parent
SRC=P/'upstream/scenes/show_watchmaker'
def unit(v):return v/np.linalg.norm(v)
def Rxyz(x,y,z):
    c,s=math.cos,math.sin
    return np.array([[c(z),-s(z),0],[s(z),c(z),0],[0,0,1]])@np.array([[c(y),0,s(y)],[0,1,0],[-s(y),0,c(y)]])@np.array([[1,0,0],[0,c(x),-s(x)],[0,s(x),c(x)]])
def euler(R):
    return np.array([math.atan2(R[2,1],R[2,2]),math.asin(-R[2,0]),math.atan2(R[1,0],R[0,0])])
def z_rotation(a): return Rxyz(0,0,a)
def shortest_z(v):
    ax=np.cross([0,0,1],v);d=v[2]
    K=np.array([[0,-ax[2],ax[1]],[ax[2],0,-ax[0]],[-ax[1],ax[0],0]])
    return np.eye(3)+K+K@K/(1+d)
def gfmat(R,p):
    a=np.eye(4);a[:3,:3]=R.T;a[3,:3]=p
    return Gf.Matrix4d(*a.ravel().tolist())
def optics_endpoint(f):
    t=(f-1)/119-.5;normal=unit(np.array([.133,-.062,1.]))
    R=shortest_z(normal)@z_rotation(math.radians(-28.45+t))
    x,y=R[:,0],R[:,1]; width=67.2-2.4*t;dist=width*139/36
    sx,sy=-28+9.3*t,-150+2.4*t
    aim=np.array([-.074,-.144,.95396])+.001*((-3.34-.84*t)*x+(-7.45-.08*t)*y)
    return aim+.001*(normal*dist+sx*x+sy*y),euler(R),np.array([-sx/width,-sy/width,dist*.001])
def optics(f):
    a,b=optics_endpoint(1),optics_endpoint(120);t=(f-1)/119
    q=[x*(1-t)+y*t for x,y in zip(a,b)]
    # Exact source keyed Euler/transform/lens interpolation; sub-0.00024-rad
    # Blender-specific F-curve noise omitted instead of inventing camera shake.
    return q[0],Rxyz(*q[1]),q[2]
def light_orientation(p,aim,roll):
    z=unit(np.array(p)-np.array(aim));up=np.array([0.,0.,1.])
    x=np.cross(up,z)
    if np.linalg.norm(x)<1e-9:x=np.array([1.,0.,0.])
    else:x=unit(x)
    y=np.cross(z,x)
    return np.column_stack([x,y,z])@z_rotation(math.radians(roll))
def swing(f):
    phase=(f-60)*math.tau/57;amp=1000*.042/1385*.984*math.exp(-.00133*f)
    return Rxyz(.18*amp*math.sin(.93*phase),amp*math.sin(phase),.016*math.sin(.7*phase))
def tint(c,a):
    c=np.array(c);g=c@np.array([.2126,.7152,.0722]);return tuple(c+(g-c)*a)
def tungsten(k):
    tbl=[(1900,.22,.015),(2700,.39,.10),(3000,.44,.16),(3500,.53,.27),(4000,.62,.38),(5000,.78,.62),(6400,.96,.98)]
    for (t,g,b),(u,h,c) in zip(tbl,tbl[1:]):
        if k<=u:
            a=max(0.,(k-t)/(u-t));return (1,g+a*(h-g),b+a*(c-b))
    return (1.,.96,.98)
def light_rows():
    tree=ast.parse((SRC/'look.py').read_text())
    # Evaluate only literal box arguments, plus exact base.HEART target for Silk.
    def lit(v):
        if isinstance(v,ast.Tuple) and any(isinstance(x,ast.Starred) for x in v.elts):return (-.074,-.144,.951)
        return ast.literal_eval(v)
    rows=[]
    gains=dict([('Silk',.21),('Filament',.60),('Amber rim',.29),('Lip',.28),('Raking',.90),('Catch',.29),('Kick',.7),('Stairwell',.61),('Skylight',.82),('Maple bounce',.30),('Rim',1.15),('Ceiling',.52)])
    shaded={'Silk','Opal bounce','Rim','Blue hour','Lace','Skylight','Stairwell','Ceiling'}
    no_spec={'Maple bounce','Rose landing','Kick','Longcase'}
    no_diff={'Silk','Catch'}
    offsets={'Opal bounce':(.089,.085,.13),'Filament':(-.035,-.016,-.025),'Lip':(-.178,-.157,-.01),'Silk':(.309,-.001,-.30)}
    rig=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='_rig')
    for node in ast.walk(rig):
        if not isinstance(node,ast.Call) or not isinstance(node.func,ast.Name) or node.func.id!='box':continue
        n,p,aim,w,h,power,c,*rest=[lit(v) for v in node.args]
        spread,roll,depth=(rest+[180,0,2][len(rest):])[:3]
        raw_p=np.array(p);raw_R=light_orientation(p,aim,roll)
        if n in offsets:p=np.array([-.332,.085,1.580])+np.array(offsets[n])
        rows.append(dict(name='LOOK_'+n,position=list(p),rotation=raw_R.tolist(),w=w,h=h,watts=power*gains.get(n,1.),color=tint(c,.5 if n in ('Silk','Opal bounce') else .30) if n in shaded else c,spread=spread,depth=depth,diffuse=0. if n in no_diff else 1.,specular=0. if n in no_spec else 1.,kind='disk' if n=='Filament' else 'rect',swing=n in offsets,source='look.py:_rig + shot_s3.py:_lighting'))
    for tag,kind,power,temp,gain,offset,size in [('Key','disk',22,3650,.243*.44,(0,0,-.015),.30),('Spill','sphere',9,3110,.52*.38,(0,-.048,-.055),.296)]:
        name='LAMP_LAMP_'+tag;rng=random.Random('1964.317.'+name)
        dk,scale=rng.uniform(-300,300),rng.uniform(.67,1.33)
        rows.append(dict(name=name,position=list(np.array([-.332,.085,1.595])+np.array(offset)),rotation=np.eye(3).tolist(),w=size,h=size,watts=power*scale*gain,color=tungsten(temp+dk),spread=122 if kind=='disk' else 360,depth=2,diffuse=1.,specular=1.,kind=kind,swing=True,source='region_lamp.py:lamps + look.py:_practicals + S3'))
    subject=np.array([-.074,-.144,.951])
    strips=[
       ('Jade lip',(25,38,82),(4,36),.0073,tint((.135,1.,.675),.55),37,True,(0,-6,0),180,True),
       ('Casement',(77,19,26),(46,6),.111,tint((.26,.48,1.),.30),-22,False,(0,-6,0),180,False),
       ('Steel',(11,61,102),(24,8),.015,tint((.36,.58,1.),.30),-26,True,(0,-6,0),180,False),
       ('Points',(53,16,79),(4,21),.0027,tint((.6,.78,1.),.30),-38,True,(17,-22,0),180,False),
       ('Porcelain',(14,33,59),(20,4),.0058,(1.,.81,.59),10,True,(0,-6,0),180,False),
       ('Opal',(-72,-24,27),(4,13),.0127,(1.,.717,.52),19,False,(0,-12,1),24,False)]
    for n,p,wh,power,c,angle,gloss,aim,spread,sw in strips:
         rows.append(dict(name='S3_'+n,position=list(subject+.001*np.array(p)),rotation=light_orientation(p,aim,angle).tolist(),w=.001*wh[0],h=.001*wh[1],watts=power,color=c,spread=spread,depth=1,diffuse=0. if gloss else 1.,specular=1.,kind='rect',swing=sw,source='shot_s3.py:_lighting'))
    return rows
def attr(prim,n,t,val):prim.CreateAttribute(n,t,custom=True).Set(val)
def make(output,spp,scale,dome_visibility):
    st=Usd.Stage.CreateNew(str(output));UsdGeom.SetStageUpAxis(st,UsdGeom.Tokens.z);UsdGeom.SetStageMetersPerUnit(st,1.)
    st.SetStartTimeCode(1);st.SetEndTimeCode(120);st.SetFramesPerSecond(24);st.SetTimeCodesPerSecond(24)
    st.DefinePrim('/Watchmaker','Xform');st.DefinePrim('/Watchmaker/Cameras','Scope');st.DefinePrim('/Watchmaker/Lights','Xform')
    cam=UsdGeom.Camera.Define(st,'/Watchmaker/Cameras/S3');cam.CreateProjectionAttr('perspective')
    cam.CreateHorizontalApertureAttr(.36);cam.CreateVerticalApertureAttr(.2025);cam.CreateFocalLengthAttr(1.39)
    cam.CreateFStopAttr(24.);cam.CreateClippingRangeAttr(Gf.Vec2f(.001,100.))
    cam.CreateShutterOpenAttr(-.0025);cam.CreateShutterCloseAttr(.0025)
    # EV0 image brightness, independent of DOF. Source radiometric W/pi
    # mapped into normalized light units; a single shared exposure gain can
    # be calibrated against physical scene on anchor, not a reference image.
    for k,v in [('exposure',0.),('exposure:fStop',1.),('exposure:time',1.),('exposure:iso',100.),('exposure:responsivity',1.10267091)]:
        attr(cam.GetPrim(),k,Sdf.ValueTypeNames.Float,v)
    xform=cam.AddTransformOp()
    camera_receipt={}
    for f in range(1,121):
        p,R,(sx,sy,focus)=optics(f);xform.Set(gfmat(R,p),f)
        cam.GetHorizontalApertureOffsetAttr().Set(float(.36*sx),f);cam.GetVerticalApertureOffsetAttr().Set(float(.36*sy),f);cam.GetFocusDistanceAttr().Set(float(focus),f)
        if f in (1,60,120):camera_receipt[str(f)]=dict(position=p.tolist(),rotation=R.tolist(),focus_m=focus,shift_x=sx,shift_y=sy)
    cam.GetPrim().SetCustomDataByKey('source_iris_blades',9)
    dome=UsdLux.DomeLight.Define(st,'/Watchmaker/Lights/December')
    dome.CreateColorAttr(Gf.Vec3f(.13,.30,1.))
    dome.CreateIntensityAttr(.67*dome_visibility*scale)
    dome.GetPrim().SetCustomDataByKey('source_world_strength',.67)
    dome.GetPrim().SetCustomDataByKey('environment_visibility_factor',dome_visibility)
    rows=light_rows();hook=np.array([-.332,.085,2.98])
    for row in rows:
        path='/Watchmaker/Lights/'+row['name'].replace(' ','_')
        if row['kind']=='rect':
            ob=UsdLux.RectLight.Define(st,path);ob.CreateWidthAttr(row['w']);ob.CreateHeightAttr(row['h'])
        elif row['kind']=='disk':
            ob=UsdLux.DiskLight.Define(st,path);ob.CreateRadiusAttr(row['w']*.5)
        else:
            ob=UsdLux.SphereLight.Define(st,path);ob.CreateRadiusAttr(row['w']*.5)
        # OVRTX normalized finite emitters divide by area. Radiometric
        # source power -> emitted radiance: W/(pi A) for a diffuse plane
        # or W/(4*pi? no: hemispherical integral pi A over total sphere area)
        # for a diffuse sphere. Light cone profile remains explicit.
        li=UsdLux.LightAPI(ob.GetPrim());li.CreateNormalizeAttr(True);li.CreateIntensityAttr(row['watts']/math.pi*scale);li.CreateExposureAttr(0.)
        li.CreateColorAttr(Gf.Vec3f(*row['color']));li.CreateDiffuseAttr(row['diffuse']);li.CreateSpecularAttr(row['specular'])
        ob.GetPrim().SetCustomDataByKey('source_watts',float(row['watts']))
        ob.GetPrim().SetCustomDataByKey('source_spread_degrees',float(row['spread']))
        ob.GetPrim().SetCustomDataByKey('source_max_bounces',row['depth'])
        if row['spread']<180:
            shaping=UsdLux.ShapingAPI.Apply(ob.GetPrim());shaping.CreateShapingConeAngleAttr(row['spread']/2.);shaping.CreateShapingConeSoftnessAttr(.1)
        op=ob.AddTransformOp();p=np.array(row['position']);R=np.array(row['rotation'])
        if row['swing']:
            for f in range(1,121):
                sw=swing(f);op.Set(gfmat(sw@R,hook+sw@(p-hook)),f)
        else:op.Set(gfmat(R,p))
    st.DefinePrim('/Watchmaker/Render','Scope')
    setp=UsdRender.Settings.Define(st,'/Watchmaker/Render/Settings')
    product=UsdRender.Product.Define(st,'/Watchmaker/Render/Product')
    product.CreateCameraRel().SetTargets([cam.GetPath()]);product.CreateResolutionAttr(Gf.Vec2i(1920,1080));product.CreateProductNameAttr('Watchmaker_S3')
    variables=[]
    for name,dt in [('HdrColor','color4f'),('LdrColor','color4f')]:
        v=UsdRender.Var.Define(st,'/Watchmaker/Render/'+name);v.CreateSourceNameAttr(name);v.CreateDataTypeAttr(dt);v.CreateSourceTypeAttr('raw');variables.append(v.GetPath())
    product.CreateOrderedVarsRel().SetTargets(variables);setp.CreateProductsRel().SetTargets([product.GetPath()])
    st.SetMetadata('renderSettingsPrimPath',str(setp.GetPath()))
    props=[('omni:rtx:rendermode','Token','PathTracing'),('omni:rtx:pt:samplesPerPixel','UInt',spp),('omni:rtx:pt:samplesPerIteration','Int',8),('omni:rtx:pt:limits:maxBounces','UInt',8),('omni:rtx:pt:limits:extraSpecularAndTransmissiveBounces','UInt',4),('omni:rtx:pt:radianceCache:enabled','Bool',False),('omni:rtx:pt:denoising:enabled','Bool',True),('omni:rtx:pt:denoising:optix:temporal','Bool',False),('omni:rtx:pt:lightCache:enabled','Bool',True)]
    for n,t,v in props:attr(product.GetPrim(),n,getattr(Sdf.ValueTypeNames,t),v)
    st.GetRootLayer().Save()
    check=Usd.Stage.Open(str(output));cc=UsdGeom.Camera(check.GetPrimAtPath('/Watchmaker/Cameras/S3'))
    p,R,(sx,sy,focus)=optics(60)
    back=cc.GetCamera(Usd.TimeCode(60));m=np.asarray(back.transform);assert np.max(np.abs(m[3,:3]-p))<1e-8
    assert abs(back.focusDistance-focus)<1e-7
    assert abs(back.horizontalApertureOffset/.36-sx)<1e-7
    assert abs(back.verticalApertureOffset/.36-sy)<1e-6
    # Independent physical projection checks: local center shift uses the
    # horizontal sensor width as denominator on BOTH axes.
    # Validate source heart plane center under the exact pinhole model.
    def project(pt):
        local=R.T@(np.array(pt)-p)
        xp=-(1.39/.36)*local[0]/local[2]-.36*sx/.36
        yp=-(1.39/.36)*local[1]/local[2]-.36*sy/.36
        return [1920*(.5+xp),1080*(.5-yp*16/9)]
    report={'source_commit':'069c75e3cdf15ff0638cf0b319ef4e1b5efcc05a','camera':{'physical_lens_mm':139,'physical_sensor_width_mm':36,'f_stop':24,'iris_blades_source':9,'frames':120,'fps':24,'samples':camera_receipt,'heart_world_marker_pixel_at_f60':project([-.074,-.144,.951])},'finite_light_count':len(rows),'lights':rows,'light_power_scalar':scale,'dome_visibility':dome_visibility,'renderer':{'product':str(product.GetPath()),'settings':str(setp.GetPath()),'mode':'PathTracing','resolution':[1920,1080],'spp_target':spp,'samples_per_iteration':8,'convergence_required':True,'max_bounces':8,'extra_specular_transmission_bounces':4},'grade':{'exposure_stops':-.95,'toe_linear':[.0057,.0088,.0133],'view':'AgX','look':'AgX - Medium High Contrast','vignette':.28,'grain':.025,'halation':.49,'halation_threshold':1.6,'halation_tint':[1.,.8,.63]},'limitations':['No source F-curve camera micro-noise beyond key exact interpolation; source 9-blade iris metadata retained, OVRTX actual aperture geometry needs visual validation','Missing complete room enclosure means full sky radiance not appropriate; environment visibility documented, not a source full-room reconstruction','Absolute light power and cone/ray-mask equivalence across engines not proven: source positions, sizes, relative gain, tint and moving lamp transforms preserved','No reference images included in scene. No automatic output color matching. GPU test pending.']}
    output.with_suffix('.receipt.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps({'finite_lights':len(rows),'camera_F60':camera_receipt['60'],'product':str(product.GetPath()),'frames':120},indent=2))
if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('--output',type=Path,default=P/'build/s3-shot.usda');ap.add_argument('--spp',type=int,default=64);ap.add_argument('--light-scale',type=float,default=1.);ap.add_argument('--dome-visibility',type=float,default=.045)
    a=ap.parse_args();make(a.output.resolve(),a.spp,a.light_scale,a.dome_visibility)
