# Source adaptation: NVIDIA Research Nanolize Watchmaker (pinned revision in upstream-manifest.json), Apache-2.0.
# Modified for independent ShapeRelay/OpenUSD native modeling; see NOTICE.md and UPSTREAM-LICENSE.txt.
"""Watchmaker S3 native motion author (Apache-2.0 derived from NVIDIA Nanolize).
No imports/execution of Blender or mathutils. Exact source kinetic phase functions
and solved spring poses are authored as OpenUSD rotation and time-sampled mesh data.
Input: independent native heart geometry USD with source-named arbor Xforms.
"""
from pathlib import Path
from verify_upstream import verify_upstream
verify_upstream(Path(__file__).resolve().parents[1])
import argparse,ast,hashlib,math,json,re,time,sys
import numpy as np
from pxr import Usd,UsdGeom,Sdf,Vt,Gf
TF=Sdf.ValueTypeNames
F=np.float32; A=np.asarray
# Source constants: base.py + region_heart.py from public source.
FPS,FRAMES,BEAT_ZERO,BEAT_FRAMES=24,120,1,6
ANGLE=-.27
HEART=(-.074,-.144,.940);BALANCE=(-.084,-.148,.953);BZ=round((BALANCE[2]-HEART[2])*1000,6)
dx,dy=BALANCE[0]-HEART[0],BALANCE[1]-HEART[1]
B=(round(1000*(dx*math.cos(ANGLE)+dy*math.sin(ANGLE)),6),round(1000*(-dx*math.sin(ANGLE)+dy*math.cos(ANGLE)),6))
O=(0.,0.);BARREL=(-7.4,10.);THIRD=(10.2,3.9);FOURTH=(15.,-4.6);ESC=(8.5,-10.7);FORK=(-1.12,-8.35)
TURNS,TEETH=10,15
CENTRE_N,THIRD_N,FOURTH_N=80,75,64
THIRD_P,FOURTH_P,ESC_P=10,10,8
BAL_AMP=math.radians(192)
COIL_SAMPLES, COIL_POSES=1120,24
SPRING_R0,SPRING_R1,ANCHOR=1.,8.2,2.18
SOURCE_SHA={'region_heart.py':'f31a7d2afaeda57f9714fb3bbe7a66279627f38ad63b1412625cd2a92b33be76','base.py':'bd6d38227deffd89d3c3283d4faed278344eab15492560d5032e59569a930408'}
def hashfile(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def source_spiral(src):
    # Execute only the published pure numerical function declaration, not any
    # construction/import/runtime code around it. Its exact pinned bytes, SHA
    # and constants are checked. Attribution and license in upstream/LICENSE.
    for n,h in SOURCE_SHA.items():assert hashfile(src/n)==h, ('upstream revision differs',n,hashfile(src/n))
    src_ast=ast.parse((src/'region_heart.py').read_text(encoding='utf-8'))
    fn=next(x for x in src_ast.body if isinstance(x,ast.FunctionDef) and x.name=='spiral_points')
    md=ast.Module(body=[fn],type_ignores=[]);ast.fix_missing_locations(md)
    ns=dict(**globals(),tau=math.tau,pi=math.pi);exec(compile(md,'<Apache2 NVlabs source spiral_points>','exec'),ns)
    return ns['spiral_points']
def indexed(step,lever=False):
    # Original region_heart.index keys and overshoot exactly, radians -> degree.
    ds=[(-.75,0.),(-.38,-.067),(0.,.59),(.34,1.107),(.74,.977),(1.2,1.)]
    return [(BEAT_ZERO+BEAT_FRAMES*n+d,math.degrees(step*((-1)**n*(2*v-1) if lever else n+v))) for n in range(-2,23) for d,v in ds]
def oscillator():
    # Source half-frame values exact; quarter-frame analytic phase between the
    # half keys (source Blender default Bezier interpolation not claimed exact).
    return [(i*.25,192.*math.sin(math.pi*(i*.25-BEAT_ZERO)/BEAT_FRAMES)) for i in range(-8,FRAMES*4+12)]
def all_motion():
    se=-math.pi/TEETH;sf=-se*ESC_P/FOURTH_N;st=-sf*FOURTH_P/THIRD_N;sc=-st*THIRD_P/CENTRE_N;sb=-sc*12/76
    return [
      ('Barillet',BARREL,indexed(sb),'barrel',sb),
      ('Grande_moyenne',O,indexed(sc),'centre',sc),
      ('Petite_moyenne',THIRD,indexed(st),'third',st),
      ('Secondes',FOURTH,indexed(sf),'fourth',sf),
      ('Echappement',ESC,indexed(se),'escape',se),
      ('Pivot_poli',ESC,indexed(se),'escape-pivot',se),
      ('Pivot_poli',FOURTH,indexed(sf),'fourth-pivot',sf),
      ('Pivot_poli',THIRD,indexed(st),'third-pivot',st),
      ('Ancre',FORK,indexed(math.radians(4.15),True),'pallet',math.radians(4.15)),
      ('Plateau',B,oscillator(),'roller',BAL_AMP),
      ('Balancier_compense',B,oscillator(),'balance',BAL_AMP),
    ]
def posegrid(fn):
    grid=np.arange(-COIL_POSES,COIL_POSES+1);poses=grid/COIL_POSES
    for i in range(2*BEAT_FRAMES):
        s=math.sin(i*math.pi/BEAT_FRAMES);poses[COIL_POSES+round(COIL_POSES*s)]=s
    assert np.all(np.diff(poses)>0)
    # Source shape-key coords in metres are float32 prior multiplication .001.
    solved=np.stack([A(fn(BAL_AMP*s),dtype=F)*F(.001) for s in poses])
    assert solved.shape==(49,6726,3)
    assert np.all(solved[:,-6:]==solved[24,-6:]),'source fixed outer stud differs'
    # Source Basis was mesh.from_pydata in metres BEFORE float32 storage,
    # non-neutral shape keys used cast32 prior scaling. Preserve actual Basis
    # exactly and pin mathematically identical fixed stud against sub-nm casts.
    solved[24]=np.asarray(np.asarray(fn(0.),dtype=np.float64)*.001,dtype=F)
    solved[:,-6:]=solved[24,-6:]
    return grid,poses,solved
def spring_at(f,gr,poses,coords):
    s=math.sin(math.pi*(f-BEAT_ZERO)/BEAT_FRAMES)
    x=float(np.interp(s,poses,gr));i0=int(math.floor(x));i1=min(24,i0+1);q=x-i0
    # Source relative shape-key interpolation: equivalent adjacent shape weights.
    v=np.ascontiguousarray(coords[i0+24]*(1-q)+coords[i1+24]*q,F)
    # All 49 source poses give the identical fixed outer stud. Avoid a
    # one-float-ULP rounding movement from blending the same endpoint.
    v[-6:]=coords[24,-6:]
    return v
def centreline(v):return A(v,dtype=np.float64).reshape(-1,6,3).mean(1)
def striplen(v):return float(np.linalg.norm(np.diff(centreline(v),axis=0),axis=1).sum())
def proof(fn,gr,poses,coords):
    phases={};length=striplen(coords[24]);mxl=0.;outer=coords[24].reshape(-1,6,3)[-1];err=0.;innererr=0.;anchor_ref=math.atan2(*centreline(coords[24])[0,:2][::-1])
    # All actual quarter-frame keys. Exact phase checkpoints, fixed endpoint,
    # numerically constant arc length (source uses three correction iterations).
    for f in np.arange(1,120.00001,.25):
        v=spring_at(f,gr,poses,coords);l=striplen(v);mxl=max(mxl,abs(l/length-1))
        err=max(err,float(np.max(np.linalg.norm(v.reshape(-1,6,3)[-1]-outer,axis=1))))
        theta=math.atan2(*centreline(v)[0,:2][::-1]);target=anchor_ref+BAL_AMP*math.sin((f-BEAT_ZERO)*math.pi/BEAT_FRAMES)
        e=abs(math.atan2(math.sin(theta-target),math.cos(theta-target)));innererr=max(innererr,e)
        if f in (1,4,7,10,13,60,120):
            phases[int(f)]={'balance_deg':192*math.sin((f-BEAT_ZERO)*math.pi/BEAT_FRAMES),'spring_length_mm':l*1000,'inner_angle_error_deg':math.degrees(e),'outer_max_displacement_mm':err*1000}
    # Gear lever keys exact. Source pitch radii sum to center spacing; this is
    # gear ratio and fixed-arbor check, not a full solid collision simulation.
    pairs=[('barrel-centre',BARREL,O,76,12),('centre-third',O,THIRD,80,10),('third-fourth',THIRD,FOURTH,75,10),('fourth-escape',FOURTH,ESC,64,8)]
    pitch=[dict(pair=name,centre_distance_mm=math.dist(p,q),pitch_radius_a_mm=math.dist(p,q)*n/(n+m),pitch_radius_b_mm=math.dist(p,q)*m/(n+m)) for name,p,q,n,m in pairs]
    by={item[3]:item for item in all_motion()}
    for name,step in [('centre-third',(80,10,'centre','third')),('third-fourth',(75,10,'third','fourth')),('fourth-escape',(64,8,'fourth','escape')),('barrel-centre',(76,12,'barrel','centre'))]:
        na,nb,a,b=step;assert abs(by[a][4]*na+by[b][4]*nb)<1e-12
    assert abs(by['fourth'][4]*4*60/math.tau-1)<1e-12
    assert mxl<.006 and err<1e-10 and innererr<math.radians(.3), (mxl,err,innererr)
    return {'source_frame_range':[1,120],'film_frame_range':[241,360],'fps':FPS,'beats_per_second':FPS/BEAT_FRAMES,'balance_peak_degrees':192,'balance_cycle_frames':12,'escape_tooth_count':15,'fourth_turns_per_minute':1.,'spiral_cross_sections':1121,'spiral_vertices':6726,'spiral_shape_count_including_neutral':49,'spiral_quarter_keys_1_to_120':477,'spring_neutral_length_mm':length*1000,'max_relative_length_error_pct':mxl*100,'outer_max_displacement_mm':err*1000,'inner_max_angle_error_deg':math.degrees(innererr),'key_anchors':phases,'gear_ratios':{role:math.degrees(step) for _,_,_,role,step in all_motion() if role not in ('pallet','roller','balance')},'pitch_pairs':pitch,'limits':['Source shape-key linear blending and three-step length solver, not an exactly rigid material simulation.','No tooth-solid contact or final render visual claim; source timing and gear pitch radius/ratios verified.']}
def match(stage,name,p):
    pat=re.compile(r'^(?:HEART_)?'+re.escape(name)+r'(?:_?\d+)?$')
    cand=[]
    for prim in stage.Traverse():
        if not pat.fullmatch(prim.GetName()) or not UsdGeom.Xformable(prim):continue
        xf=UsdGeom.Xformable(prim);m=xf.GetLocalTransformation();ml=m.ExtractTranslation();dist=math.dist((ml[0]*1e3,ml[1]*1e3),p)
        if dist<1e-3:cand.append((dist,prim))
    assert len(cand)==1,(name,p,[str(z[1].GetPath()) for z in cand])
    return cand[0][1]
def geometry_mesh(obj):
    if obj.IsA(UsdGeom.Mesh):return UsdGeom.Mesh(obj)
    c=[UsdGeom.Mesh(p) for p in obj.GetChildren() if p.IsA(UsdGeom.Mesh)]
    assert len(c)==1,(obj.GetPath(),[str(m.GetPath())for m in c])
    return c[0]
def author_rotation(out,prim,keys):
    xp=UsdGeom.Xformable(prim);ops=xp.GetOrderedXformOps()
    # Keep source arbor translations exactly; scalar Euler rotation avoids
    # quaternion shortest-arc jumps through ±192°.
    rotate=[o for o in ops if o.GetOpType() in (UsdGeom.XformOp.TypeRotateZ,UsdGeom.XformOp.TypeRotateXYZ)]
    over=out.OverridePrim(prim.GetPath())
    if not rotate:
        assert all(o.GetOpType()==UsdGeom.XformOp.TypeTranslate for o in ops),(prim.GetPath(),[o.GetOpName()for o in ops])
        attr=over.CreateAttribute('xformOp:rotateZ',TF.Double)
        order=list(prim.GetAttribute('xformOpOrder').Get() or []);order.append('xformOp:rotateZ')
        over.CreateAttribute('xformOpOrder',TF.TokenArray).Set(order)
        make=lambda v:float(v)
    else:
        assert len(rotate)==1,(prim.GetPath(),[o.GetOpName()for o in ops])
        op=rotate[0];name=op.GetOpName();orig=prim.GetAttribute(name);attr=over.CreateAttribute(name,orig.GetTypeName())
        if op.GetOpType()==UsdGeom.XformOp.TypeRotateZ:make=lambda v:float(v)
        else:
            old=orig.Get() or Gf.Vec3f(0); assert abs(old[0])+abs(old[1])<1e-9
            shape=Gf.Vec3d if orig.GetTypeName()==TF.Double3 else Gf.Vec3f
            make=lambda v:shape(float(old[0]),float(old[1]),float(v))
    for f,value in keys:attr.Set(make(value),Usd.TimeCode(f))
    return str(attr.GetName())
def spring_normals(v,counts,indices):
    # Actual source faces: remaining four facets/caps flat; only side s=1,5
    # smooth along coil. Dynamically update explicit face-varying normals.
    p=A(v,dtype=np.float64);faceCounts=A(counts,dtype=np.int64);idx=A(indices,dtype=np.int64)
    off=np.r_[0,np.cumsum(faceCounts[:-1])];norm=np.zeros((len(idx),3),np.float64);sums=np.zeros_like(p);smoothInfo=[]
    for n in np.unique(faceCounts):
        starts=off[faceCounts==n];loops=starts[:,None]+np.arange(n);ids=idx[loops];pts=p[ids];q=np.cross(pts,np.roll(pts,-1,axis=1)).sum(1);q/=np.maximum(np.linalg.norm(q,axis=1,keepdims=True),1e-24)
        norm[loops]=q[:,None,:]
        # profile side index persists across any triangle split; both sides
        # 1→2 and 5→0 contribute only to their respective smooth strip.
        pr=ids%6;sm=(np.isin(pr,[1,2]).all(1)|np.isin(pr,[5,0]).all(1))&(np.ptp(ids//6,axis=1)>0)
        if np.any(sm):
            ps=pts[sm];ii=ids[sm];nn=q[sm]
            for j in range(n):
                a=ps[:,j-1]-ps[:,j];b=ps[:,(j+1)%n]-ps[:,j];ang=np.arctan2(np.linalg.norm(np.cross(a,b),axis=1),(a*b).sum(1));np.add.at(sums,ii[:,j],nn*ang[:,None])
            smoothInfo.append((loops[sm],ii))
    sums/=np.maximum(np.linalg.norm(sums,axis=1,keepdims=True),1e-24)
    for loops,ii in smoothInfo:norm[loops]=sums[ii]
    assert np.isfinite(norm).all()
    return np.ascontiguousarray(norm,F)
def mka(a):return Vt.Vec3fArray.FromNumpy(np.ascontiguousarray(a,F))
def extent(a):return Vt.Vec3fArray([Gf.Vec3f(*a.min(0).tolist()),Gf.Vec3f(*a.max(0).tolist())])
def paper_motion(out,stage):
    # Optional ancillary material, actual source: folded paper corner raised.
    matchp=[p for p in stage.Traverse() if p.GetName()=='HEART_Papier_de_soie']
    if not matchp:return {'included':False,'reason':'source geometry object not present in S3 build; no invented substitute'}
    assert len(matchp)==1
    obj=geometry_mesh(matchp[0]);rest=A(obj.GetPointsAttr().Get(),F);assert rest.shape==(9794,3),rest.shape
    import random
    rng=random.Random(1964317+412);amount=[]
    for j in range(83):
      for i in range(59):
        u=i/58;v=j/82;x=(u-.5)*14.86;y=(v-.5)*20.32;edge=(abs(u-.5)*2)**18+(abs(v-.5)*2)**19;x+=edge*(rng.random()-.5)*.318;y+=edge*(rng.random()-.5)*.516
        amount.append(max(0,(-x+y-9.94)*.147)**2)
    d=np.array([amount+amount]*3,F).T;d[:,0]=0;d[:,1]*=F(-.000232);d[:,2]*=F(.000716)
    kv=np.array([(1,.14),(24,.36),(31,.142),(41,.839),(51,.566),(68,.21),(79,.292),(96,.088),(120,.193)])
    # Source default eased Blender Bezier keys; smoothstep segment approximation
    # preserves called values and avoids claiming unverified handle behavior.
    p=UsdGeom.Mesh(out.OverridePrim(obj.GetPath()))
    pv=UsdGeom.PrimvarsAPI(obj.GetPrim());pinch=pv.GetPrimvar('watchmakerPaperPinch')
    if pinch and pinch.HasValue():assert np.allclose(A(pinch.Get()),A(amount+amount,F),rtol=1e-6,atol=1e-9), 'actual source paper pinch mismatch'
    sm=pv.GetPrimvar('watchmakerSmoothFace');counts=A(obj.GetFaceVertexCountsAttr().Get(),np.int64);indices=A(obj.GetFaceVertexIndicesAttr().Get(),np.int64)
    sf=A(sm.Get(),np.bool_) if sm and sm.HasValue() else np.ones(len(counts),bool)
    from native_normals import normals as source_normals
    p.CreateNormalsAttr();p.SetNormalsInterpolation(UsdGeom.Tokens.faceVarying)
    for f in range(1,121):
        i=min(len(kv)-2,max(0,np.searchsorted(kv[:,0],f,side='right')-1));s=(f-kv[i,0])/(kv[i+1,0]-kv[i,0]);s=s*s*(3-2*s);amount=kv[i,1]*(1-s)+kv[i+1,1]*s
        v=rest+d*F(amount);tc=Usd.TimeCode(f);p.CreatePointsAttr().Set(mka(v),tc);p.CreateExtentAttr().Set(extent(v),tc);p.CreateNormalsAttr().Set(mka(source_normals(v,counts,indices,sf,.187)),tc)
    return {'included':True,'prim':str(obj.GetPath()),'vertices':len(rest),'source_keyframes':kv.tolist(),'samples':120,'animated_facevarying_normals_and_extent':True,'interpolation':'source key values exact; smoothstep between source default Bezier handles approximation; ancillary paper may be cropped'}
def write_animation(up,geo_path,out_path,rec_path,proof_only=False):
    fn=source_spiral(up);gr,poses,coords=posegrid(fn);q=proof(fn,gr,poses,coords);q['source_sha256']=SOURCE_SHA;q['source_project']='NVlabs/nanolize code2video-watchmaker (Apache-2.0)';q['origin_balance_local_mm']=list(B)
    if proof_only:
        rec_path.write_text(json.dumps(q,indent=2));print(json.dumps(q,indent=2));return
    assert geo_path.is_file() and not out_path.exists() and not rec_path.exists()
    start=time.perf_counter();geo=Usd.Stage.Open(str(geo_path.resolve()));out=Usd.Stage.CreateNew(str(out_path.resolve()));out.SetStartTimeCode(1);out.SetEndTimeCode(120);out.SetFramesPerSecond(24);out.SetTimeCodesPerSecond(24);UsdGeom.SetStageUpAxis(out,'Z');UsdGeom.SetStageMetersPerUnit(out,1.)
    paths=[];cache=UsdGeom.XformCache(1)
    for name,p,keys,role,step in all_motion():
        ob=match(geo,name,p);attr=author_rotation(out,ob,keys);paths.append({'part':name,'role':role,'prim':str(ob.GetPath()),'attribute':attr,'local_pivot_mm':list(p),'source_keys':len(keys),'step_deg':math.degrees(step)})
    target=match(geo,'Spiral_bleui',B);mesh=geometry_mesh(target);pa=mesh.GetPointsAttr().Get();rest=A(pa,F);assert rest.shape==(6726,3)
    mdiff=float(np.max(np.abs(rest-coords[24])));assert mdiff<2e-8,('static shape not source neutral',mdiff)
    counts=A(mesh.GetFaceVertexCountsAttr().Get(),np.int64);indices=A(mesh.GetFaceVertexIndicesAttr().Get(),np.int64)
    outmesh=UsdGeom.Mesh(out.OverridePrim(mesh.GetPath()));pts=outmesh.CreatePointsAttr();normal=outmesh.CreateNormalsAttr();outmesh.SetNormalsInterpolation(UsdGeom.Tokens.faceVarying)
    ext=outmesh.CreateExtentAttr();sm=UsdGeom.PrimvarsAPI(mesh.GetPrim()).GetPrimvar('watchmakerSmoothFace');sf=A(sm.Get(),np.bool_) if sm and sm.HasValue() else None
    if sf is not None:
        from native_normals import normals as source_normals
        assert len(sf)==len(counts)
    # Preserve original .25f key times including source shutter handles.
    times=np.arange(-1.5,121.75+.001,.25);samples=0;cache_norm={}
    for f in times:
        v=spring_at(float(f),gr,poses,coords);tc=Usd.TimeCode(float(f));pts.Set(mka(v),tc);ext.Set(extent(v),tc)
        key=hashlib.sha256(v.tobytes()).digest();n=cache_norm.get(key)
        if n is None:
            n=source_normals(v,counts,indices,sf,None) if sf is not None else spring_normals(v,counts,indices);cache_norm[key]=n
        normal.Set(mka(n),Usd.TimeCode(float(f)));samples+=1
    q['paper']=paper_motion(out,geo);out.GetRootLayer().Save();del out
    # Open actual two layers as independent composed native USD. Validate pivot
    # translation, exactly authored Euler trajectories, shape samples and normals.
    s=Sdf.Layer.CreateAnonymous();s.subLayerPaths=[str(out_path.resolve()),str(geo_path.resolve())];check=Usd.Stage.Open(s);cf=UsdGeom.Mesh.Get(check,mesh.GetPath());frames=range(1,121)
    motion_map={m[3]:np.array(m[2],np.float64) for m in all_motion()};angle_err=0.;pivot_err=0.
    for r in paths:
        cp=check.GetPrimAtPath(r['prim']);a=cp.GetAttribute(r['attribute']);orig=geo.GetPrimAtPath(r['prim']);expected=UsdGeom.Xformable(orig).GetLocalTransformation().ExtractTranslation()
        for f in frames:
            c=UsdGeom.Xformable(cp).GetLocalTransformation(f).ExtractTranslation();d=(c-expected).GetLength();pivot_err=max(pivot_err,d);assert d<1e-8,('arbor translates',r,f)
            v=a.Get(f);assert v is not None
            value=float(v[2]) if r['attribute']=='xformOp:rotateXYZ' else float(v);k=motion_map[r['role']];err=abs(value-float(np.interp(f,k[:,0],k[:,1])));angle_err=max(angle_err,err);assert err<1e-4,(r,f,err)
    for f in frames:
        v=A(cf.GetPointsAttr().Get(f));exp=spring_at(f,gr,poses,coords)
        assert np.array_equal(v,exp) and len(cf.GetNormalsAttr().Get(f))==len(indices)
        ext0=A(cf.GetExtentAttr().Get(f));assert np.all(v>=ext0[0]-1e-12) and np.all(v<=ext0[1]+1e-12)
    q.update({'rigid_parts':paths,'spring_prim':str(mesh.GetPath()),'spring_samples_with_handles':samples,'spring_normals_facevarying_count':len(indices),'spring_static_neutral_max_difference_m':mdiff,'integer_frame_readbacks':120,'rigid_max_pivot_error_m':pivot_err,'rigid_max_angle_error_deg':angle_err,'dynamic_extent_bounds_readback':True,'native_animation_bytes':out_path.stat().st_size,'native_animation_sha256':hashfile(out_path),'elapsed_seconds':time.perf_counter()-start,'verified_on':'independent actual OpenUSD geometry and animation composition, no Blender/GPU'})
    rec_path.write_text(json.dumps(q,indent=2));print('VERIFIED native source motion',len(paths),'rigid parts,',samples,'spring key samples, 120/120 source frame readbacks,',out_path.stat().st_size,'bytes',flush=True)
def main():
    ap=argparse.ArgumentParser();ap.add_argument('--upstream',type=Path,required=True);ap.add_argument('--geometry',type=Path);ap.add_argument('--out',type=Path);ap.add_argument('--receipt',type=Path,required=True);ap.add_argument('--proof-only',action='store_true');a=ap.parse_args()
    assert a.proof_only or a.geometry and a.out
    assert not a.receipt.exists();write_animation(a.upstream,a.geometry,a.out,a.receipt,a.proof_only)
if __name__=='__main__':main()
