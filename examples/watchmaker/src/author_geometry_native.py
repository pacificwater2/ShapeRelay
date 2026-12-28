# Source adaptation: NVIDIA Research Nanolize Watchmaker (pinned revision in upstream-manifest.json), Apache-2.0.
# Modified for independent ShapeRelay/OpenUSD native modeling; see NOTICE.md and UPSTREAM-LICENSE.txt.
"""ShapeRelay Watchmaker project-local native procedural modeling extension.
Adapted numerical geometry from NVIDIA Research Nanolize code2video-watchmaker,
commit 069c75e3cdf15ff0638cf0b319ef4e1b5efcc05a, Apache-2.0.
No execution of Blender, bpy, mathutils, import of prebuilt mesh, or image geometry.
Original Part operations are compiled only after explicit AST exclusion of DCC
material/render/UI code. Native OpenUSD authoring with GEOS CDT for engravings,
actual Sculta winding-wheel lathe parts integrated as a separate source-generated
layer by integrate_stock.py.
"""
from __future__ import annotations
import argparse, ast, collections, hashlib, json, math, re, sys, time, types
from pathlib import Path
from verify_upstream import verify_upstream
verify_upstream(Path(__file__).resolve().parents[1])
import numpy as np
from PIL import Image
from pxr import Gf,Sdf,Tf,Usd,UsdGeom,UsdShade,Vt
from native_normals import normals,mesh_face_normals
from native_cdt import section
PROJECT=Path(__file__).resolve().parents[1]
UP=PROJECT/'upstream/scenes/show_watchmaker'
EXPECTED='f31a7d2afaeda57f9714fb3bbe7a66279627f38ad63b1412625cd2a92b33be76'
BASE_EXPECTED='bd6d38227deffd89d3c3283d4faed278344eab15492560d5032e59569a930408'
SPECIAL={'Spiral_bleui','Perlage','Rinceaux','Rinceaux_sur_coq','Derages','Traces_de_couteau','Huile_fine'}
REV='069c75e3cdf15ff0638cf0b319ef4e1b5efcc05a'
S3_POLISH=[
 ('Rochet','blue',68,.76),('Cliquet','storm',314,1.17),
 ('Pont_du_barillet','plum',137,.94),('Coq_ajoure','indigo',201,1.24),
 ('Coq_ajoure','steel',102,.85),('Pont_de_minuterie','blue',283,.89),
 ('Pont_de_minuterie','plum',35,1.15),('Pont_des_secondes','storm',164,.80),
 ('Pont_des_secondes','straw',78,1.1),('Pont_dechappement','steel',243,1.21),
 ('Pont_dechappement','blue',345,.83),('Sautoir','storm',114,1.14),
 ('Sautoir','blue',227,.78)]
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def valid_name(n):return Tf.MakeValidIdentifier(n)
class Vector:
    """Tiny independent Euclidean vector used only by source cord sweep."""
    __slots__=('v',)
    def __init__(self,v):self.v=tuple(float(x) for x in v)
    def __iter__(self):return iter(self.v)
    @property
    def z(self):return self.v[2]
    def __add__(self,o):return Vector(a+b for a,b in zip(self.v,o.v))
    def __sub__(self,o):return Vector(a-b for a,b in zip(self.v,o.v))
    def __mul__(self,s):return Vector(s*a for a in self.v)
    __rmul__=__mul__
    def dot(self,o):return sum(a*b for a,b in zip(self.v,o.v))
    def cross(self,o):
        a,b,c=self.v;d,e,f=o.v;return Vector((b*f-c*e,c*d-a*f,a*e-b*d))
    def normalized(self):
        n=math.sqrt(self.dot(self))
        return self*(1/n if n else 0.)
class Vec:
    def __init__(self,v=(0,0,0)):self.x,self.y,self.z=[float(a) for a in v]
    def __iter__(self):return iter((self.x,self.y,self.z))
class Object:
    def __init__(self,name,path,source_p,parent=None):
        self.name=name;self.path=path;self.source_p=tuple(source_p);self.parent=parent
        self._location=Vec((source_p[0]*.001,source_p[1]*.001,0));self._rotation=Vec();self.motion=None
        self.manifest=None;self.mesh=None
    @property
    def location(self):return self._location
    @location.setter
    def location(self,v):self._location=Vec(v)
    @property
    def rotation_euler(self):return self._rotation
    @rotation_euler.setter
    def rotation_euler(self,v):self._rotation=Vec(v)
def pin_source(path,digest):
    actual=sha(path)
    if actual!=digest:raise RuntimeError(f'pinned source SHA mismatch {path}: {actual}')
    return ast.parse(path.read_text(encoding='utf-8'),filename=str(path))
def base_namespace():
    tree=pin_source(UP/'base.py',BASE_EXPECTED)
    lines=[]
    for node in tree.body:
        if isinstance(node,ast.FunctionDef):break
        if isinstance(node,(ast.Assign,ast.AnnAssign)):lines.append(node)
    scope={'math':math}
    exec(compile(ast.fix_missing_locations(ast.Module(lines,type_ignores=[])),str(UP/'base.py'),'exec'),scope)
    return types.SimpleNamespace(**{k:v for k,v in scope.items() if not k.startswith('__')})
def ast_stmt(s):return ast.parse(s).body
def recompile_source(namespace):
    tree=pin_source(UP/'region_heart.py',EXPECTED)
    remove={'new_obj','metal','metallurgy','build','index','rotate_balance','turned_finish','satin','use_mask'}
    out=[]
    for node in tree.body:
        if isinstance(node,(ast.Import,ast.ImportFrom)):
            # Neither imported bpy nor mathutils is ever executed.
            if isinstance(node,ast.ImportFrom) and node.module=='math':out.append(node)
            continue
        if isinstance(node,ast.ClassDef) and node.name=='Part':
            node.body=[n for n in node.body if not isinstance(n,ast.FunctionDef) or n.name not in {'finish','sink','incise'}]
        if isinstance(node,ast.FunctionDef):
            name=node.name
            if name in remove:continue
            if name=='hairspring':
                keep=[]
                for n in node.body:
                    keep.append(n)
                    if isinstance(n,ast.Assign) and ast.unparse(n.targets[0])=='ob': break
                node.body=keep+ast_stmt("ob.motion={'kind':'source_spring'}")
            if name=='pearlwork':
                node.body=[n for n in node.body if 'ob.data.attributes.new' not in ast.unparse(n) and 'coords.data.foreach_set' not in ast.unparse(n)]
                pos=next(i for i,n in enumerate(node.body) if isinstance(n,ast.Assign) and ast.unparse(n.targets[0])=='ob')+1
                node.body[pos:pos]=ast_stmt('record_perlage(ob,uv)')
            if name=='tissue_spares':
                keep=[];cut=False
                for n in node.body:
                    code=ast.unparse(n)
                    if not cut and code=='ob = k.finish()' and not any('register_paper' in ast.unparse(x) for x in keep):
                        keep.append(n);keep+=ast_stmt('register_paper(ob,motion)');cut=True;continue
                    if cut:
                        if code.startswith("k = Part('Roue_deposee'"):cut=False
                        else:continue
                    keep.append(n)
                node.body=keep
            if name=='patina_map':
                keep=[]
                for n in node.body:
                    if 'bpy.data.images.new' in ast.unparse(n):break
                    keep.append(n)
                node.body=keep+ast_stmt('return np.clip(pixels,0,1)')
            if name=='silver_oxide':
                keep=[]
                for n in node.body:
                    c=ast.unparse(n)
                    if 'bpy.data.images.new' in c:break
                    if 'img.pixels.foreach_get' in c:keep+=ast_stmt('np.copyto(b,img)')
                    else:keep.append(n)
                node.body=keep+ast_stmt('return np.clip(b,0,1)')
            if name=='patina':
                node.body=[n for n in node.body if 'use_mask(' not in ast.unparse(n)]
                ix=next(i for i,n in enumerate(node.body) if ast.unparse(n).startswith('pat = silver_oxide'))+1
                node.body[ix:ix]=ast_stmt('save_masks(img,pat)')
        out.append(node)
    mod=ast.fix_missing_locations(ast.Module(out,type_ignores=[]))
    # Static proof: no residual DCC code can execute.
    bad=[ast.unparse(n) for n in ast.walk(mod) if (isinstance(n,ast.Name) and n.id in ('bpy','mathutils')) or (isinstance(n,(ast.Import,ast.ImportFrom)) and ('bpy' in ast.unparse(n) or 'mathutils' in ast.unparse(n)))]
    if bad:raise RuntimeError(f'DCC dependency in executable AST: {bad[:4]}')
    exec(compile(mod,str(UP/'region_heart.py'),'exec'),namespace)
    return hashlib.sha256(ast.unparse(mod).encode()).hexdigest()
class Author:
    def __init__(self,out,materials,stock=True):
        self.out=out;self.matdir=materials;self.stock=stock
        self.stage=Usd.Stage.CreateNew(str(out))
        self.stage.SetDefaultPrim(UsdGeom.Xform.Define(self.stage,'/Watchmaker').GetPrim())
        UsdGeom.SetStageUpAxis(self.stage,UsdGeom.Tokens.z);UsdGeom.SetStageMetersPerUnit(self.stage,1.0)
        self.stage.SetTimeCodesPerSecond(24);self.stage.SetFramesPerSecond(24);self.stage.SetStartTimeCode(1);self.stage.SetEndTimeCode(120)
        UsdGeom.Scope.Define(self.stage,'/Watchmaker/Heart')
        UsdGeom.Scope.Define(self.stage,'/Watchmaker/Looks')
        self.registry=[];self.names=collections.Counter();self.mesh_names=[];self.cdt=[];self.stock_slots=[];self.masks={};self.polishes=[]
        self.g={};self.ts=time.perf_counter()
    def object(self,n,source_p,parent=None):
        idx=self.names[n];self.names[n]+=1
        unique='HEART_'+valid_name(n)+(f'_{idx:03d}' if idx else '')
        path=(parent.path if parent else '/Watchmaker/Heart')+'/'+unique
        o=Object(n,path,source_p,parent)
        UsdGeom.Xform.Define(self.stage,path)
        self.registry.append(o)
        return o
    def material(self,key):
        n=key if key.startswith('S3_Polish_') else 'HEART_'+key
        return UsdShade.Material.Define(self.stage,'/Watchmaker/Looks/'+valid_name(n))
    def set_bindings(self,mesh,materials):
        fam='materialBind'
        binding=UsdShade.MaterialBindingAPI.Apply(mesh.GetPrim())
        groups=collections.defaultdict(list)
        for i,k in enumerate(materials):groups[k].append(i)
        if len(groups)==1:binding.Bind(self.material(next(iter(groups))))
        else:
            for k,inds in sorted(groups.items()):
                subset=binding.CreateMaterialBindSubset(valid_name(k),Vt.IntArray(inds))
                UsdShade.MaterialBindingAPI.Apply(subset.GetPrim()).Bind(self.material(k))
            binding.SetMaterialBindSubsetsFamilyType(UsdGeom.Tokens.partition)
        return {k:len(v) for k,v in groups.items()}
    def mat_remap(self,part,pts,counts,inds):
        keys=list(part.mats);m=np.asarray([keys[j] for j in part.mi],dtype=object)
        if part.name=='Ancre':m[m=='peacock']='steel'
        n,nxt,starts,ends=mesh_face_normals(pts,counts,inds)
        for name,finish,deg,pitch in S3_POLISH:
            if part.name!=name:continue
            sel=np.where((m==finish)&np.isin(counts,[57,72])&(n[:,2]>.999))[0]
            if len(sel)!=2:
                self.polishes.append({'part':name,'finish':finish,'cheeks':int(len(sel)),'applied':False});continue
            key=f'S3_Polish_{name}_{finish}'
            rim=pts[np.concatenate([inds[starts[x]:ends[x]+1] for x in sel])]
            cx,cy=(rim[:,:2].min(0)+rim[:,:2].max(0))*.5;z=rim[0,2]
            r2=np.max((rim[:,0]-cx)**2+(rim[:,1]-cy)**2)
            centers=np.add.reduceat(pts[inds],starts,axis=0)/counts[:,None]
            dx=centers[:,0]-cx;dy=centers[:,1]-cy
            phase=math.radians(deg)
            facets=(counts==4)&((centers[:,2]-z)>5e-7)&((centers[:,2]-z)<7e-6)&((dx*dx+dy*dy)<r2)&((np.sin(3580*dx+phase)+np.cos(5140*dy-phase))>.35+2*(pitch-1))
            m[sel]=key;m[facets]=key
            self.polishes.append({'part':name,'finish':finish,'cheeks':2,'facets':int(facets.sum()),'applied':True})
        return m
    def save_part(self,part):
        cuts=self.g['LETTERS'].get(getattr(part,'top_z',0))
        if cuts or getattr(part,'bores',[]):
            c=section(part,cuts,self.g['arc'],self.g['tau']);self.cdt.append(c)
        o=self.object(part.name,part.p,part.parent or self.g['ROOT'])
        mesh=UsdGeom.Mesh.Define(self.stage,o.path+'/Mesh')
        o.mesh=mesh
        p=np.asarray(part.v,dtype=np.float64)*.001
        counts=np.asarray([len(x) for x in part.f],np.int64)
        inds=np.fromiter((i for f in part.f for i in f),dtype=np.int64)
        assert len(p)>0 and len(counts)>0 and len(inds)==counts.sum()
        assert np.isfinite(p).all() and min(inds)>=0 and max(inds)<len(p) and counts.min()>=3
        sm=np.asarray(part.sm,np.bool_) if part.name in SPECIAL else np.ones(len(counts),np.bool_)
        crease=None if part.name in SPECIAL else .187
        material=self.mat_remap(part,p,counts,inds)
        # Preserve exact numeric source counts/hashes BEFORE native stock replacement.
        src_hash=hashlib.sha256(np.asarray(p,np.float32).tobytes()+np.asarray(counts,np.int32).tobytes()+np.asarray(inds,np.int32).tobytes()).hexdigest()
        src_stats=(len(p),len(counts),len(inds))
        slots=getattr(part,'stock_slots',[])
        if slots and self.stock:
            keep=np.ones(len(counts),np.bool_)
            for slot in slots:
                assert keep[slot['first_face']:slot['last_face']].all()
                keep[slot['first_face']:slot['last_face']]=False
                slot={**slot,'part_path':o.path,'slot_path':o.path+'/'+slot['placement'],'source_materials':slot['materials']}
                self.stock_slots.append(slot)
                UsdGeom.Xform.Define(self.stage,slot['slot_path'])
            ki=np.repeat(keep,counts)
            inds=inds[ki];counts=counts[keep];sm=sm[keep];material=material[keep]
            # Compact unused source vertices only when stock replacement removes geometry.
            used=np.unique(inds)
            p=p[used];inds=np.searchsorted(used,inds)
        p32=np.asarray(p,np.float32)
        mesh.CreatePointsAttr(Vt.Vec3fArray.FromNumpy(p32))
        mesh.CreateFaceVertexCountsAttr(Vt.IntArray.FromNumpy(counts.astype(np.int32)))
        mesh.CreateFaceVertexIndicesAttr(Vt.IntArray.FromNumpy(inds.astype(np.int32)))
        mesh.CreateSubdivisionSchemeAttr(UsdGeom.Tokens.none)
        mesh.CreateOrientationAttr(UsdGeom.Tokens.rightHanded)
        mesh.CreateDoubleSidedAttr(True) # source includes open micro-engraving, oil and foil surfaces
        nn=normals(p,counts,inds,sm,crease)
        mesh.CreateNormalsAttr(Vt.Vec3fArray.FromNumpy(nn));mesh.SetNormalsInterpolation(UsdGeom.Tokens.faceVarying)
        mesh.CreateExtentAttr(Vt.Vec3fArray([Gf.Vec3f(*map(float,p32.min(0))),Gf.Vec3f(*map(float,p32.max(0)))]))
        pv=UsdGeom.PrimvarsAPI(mesh).CreatePrimvar('watchmakerSmoothFace',Sdf.ValueTypeNames.BoolArray,UsdGeom.Tokens.uniform);pv.Set(Vt.BoolArray([bool(x) for x in sm]))
        mg=self.set_bindings(mesh,material)
        prim=mesh.GetPrim();prim.SetCustomDataByKey('sourcePart',part.name);prim.SetCustomDataByKey('sourceCodeSha256',EXPECTED)
        o.manifest={'source_name':part.name,'path':o.path,'mesh_path':str(mesh.GetPath()),'source_p_mm':list(part.p),'p_mm':list(part.p),
            'original_vertices':src_stats[0],'original_faces':src_stats[1],'original_corners':src_stats[2],'original_buffer_sha256':src_hash,
            'vertices':len(p),'faces':len(counts),'corners':len(inds),'material_face_counts':mg,'bounds_local_m':[p.min(0).tolist(),p.max(0).tolist()],
            'smooth_faces':int(sm.sum()),'crease_angle_rad':crease,'stock_slots':[x['placement'] for x in slots] if self.stock else []}
        self.mesh_names.append(part.name)
        print(f'{len(self.mesh_names):3} {part.name:27} {len(p):8,} points {len(counts):8,} faces {len(mg):2} materials  wall {time.perf_counter()-self.ts:.1f}s',flush=True)
        return o
    def record_perlage(self,o,uv):
        a=np.asarray(uv,np.float32).reshape(-1,3)
        assert len(a)==o.manifest['vertices']
        pv=UsdGeom.PrimvarsAPI(o.mesh).CreatePrimvar('HEART_TurnCentre',Sdf.ValueTypeNames.Float3Array,UsdGeom.Tokens.vertex)
        pv.Set(Vt.Vec3fArray.FromNumpy(a));o.manifest['perlage_attribute']=len(a);o.manifest['perlage_units']='mm'
    def register_paper(self,o,motion):
        assert len(motion)==o.manifest['vertices']
        o.motion={'kind':'source_paper','mesh_points':len(motion)}
        pv=UsdGeom.PrimvarsAPI(o.mesh).CreatePrimvar('watchmakerPaperPinch',Sdf.ValueTypeNames.FloatArray,UsdGeom.Tokens.vertex)
        pv.Set(Vt.FloatArray.FromNumpy(np.asarray(motion,np.float32)))
    def save_masks(self,img,pat):
        self.matdir.mkdir(parents=True,exist_ok=True)
        for name,a in [('HEART_Oxydation',img),('HEART_Sulfure',pat)]:
            # Original data RGB is a linear scalar mask; store PNG rows flipped
            # so conventional lower-left USD UV matches source row y=-32mm.
            assert a.shape==(2048,2048,4)
            pp=self.matdir/(name+'.png')
            Image.fromarray(np.ascontiguousarray(np.rint(a[::-1,:,:3]*255).astype(np.uint8)),'RGB').save(pp,compress_level=6)
            self.masks[name]={'file':str(pp.relative_to(PROJECT)),'sha256':sha(pp),'source_float_sha256':hashlib.sha256(a.astype(np.float32).tobytes()).hexdigest(),'resolution':[2048,2048],'raw_linear':True,'png_flipped_y':True}
    def add_bench(self,base):
        m=UsdGeom.Mesh.Define(self.stage,'/Watchmaker/Heart/Felt_Survey')
        x0,x1,y0,y1=base.MAT_XY; z0=base.TOP-.002;z1=base.TOP
        pts=np.array([(x0,y0,z0),(x1,y0,z0),(x1,y1,z0),(x0,y1,z0),(x0,y0,z1),(x1,y0,z1),(x1,y1,z1),(x0,y1,z1)],np.float32)
        counts=np.array([4]*6,np.int32);inds=np.array([3,2,1,0,0,1,5,4,1,2,6,5,2,3,7,6,3,0,4,7,4,5,6,7],np.int32)
        m.CreatePointsAttr(Vt.Vec3fArray.FromNumpy(pts));m.CreateFaceVertexCountsAttr(Vt.IntArray.FromNumpy(counts));m.CreateFaceVertexIndicesAttr(Vt.IntArray.FromNumpy(inds))
        m.CreateSubdivisionSchemeAttr('none');m.CreateNormalsAttr(Vt.Vec3fArray.FromNumpy(normals(pts,counts,inds,[False]*6,None)));m.SetNormalsInterpolation('faceVarying')
        m.CreateExtentAttr(Vt.Vec3fArray([Gf.Vec3f(*map(float,pts.min(0))),Gf.Vec3f(*map(float,pts.max(0)))]))
        self.set_bindings(m,['bench_felt']*6)
        m.GetPrim().SetCustomDataByKey('source','base.py MAT_XY & TOP survey; native physical plane, no reference imagery')
    def run(self):
        g=self.g;g.update(base=base_namespace(),math=math,random=__import__('random'),Vector=Vector)
        ast_sha=recompile_source(g)
        cls=g['Part'];original_ring=cls.ring
        def ring(part,p,r,R,z,h,m,b=.04,n=96,e=None,angles=None,axis=None):
            begin=len(part.f)
            original_ring(part,p,r,R,z,h,m,b,n,e,angles,axis)
            # Three distinct true modeler-generated rings; two central washer instances.
            # Source exact lathe profile, winding wheel rims; do not substitute stock gear teeth.
            if part.name not in ('Boite_argent','Rochet','Roue_couronne') or p!=(0,0) or angles or axis:return
            key=None;placement=None
            if part.name=='Boite_argent' and abs(r-27.47)<1e-8 and abs(R-28.12)<1e-8 and abs(z-7.81)<1e-8:
                key='A';placement='Stock_Case_Brass_Ring'
            elif abs(r-1.46)<1e-8 and abs(R-2.27)<1e-8 and abs(z-11.85)<1e-8:
                key='B';placement='Stock_Central_Washer'
            elif abs(z-11.878)<1e-8:
                key='C' if part.name=='Rochet' else 'D';placement='Stock_Outer_Lathe_Rim'
            if key:
                b=min(h*.45,(R-r)*.35,b)
                P=[(r,z),(R-b,z),(R,z+b),(R,z+h-b),(R-b,z+h),(r+b,z+h),(r,z+h-b),(r,z)]
                # source strip pm row j-1; only rows annotated e at 3,5.
                mats=[m,m,m,e or m,m,e or m,m]
                if not hasattr(part,'stock_slots'):part.stock_slots=[]
                part.stock_slots.append({'asset_key':key,'placement':placement,'first_face':begin,'last_face':len(part.f),
                    'profile_mm':P,'materials':mats,'segs':n,'slot_materials':list(set(mats)),'source_author':'original source Part.ring'})
        cls.ring=ring;cls.finish=lambda part:self.save_part(part)
        # Original functions with DCC shape key/index calls replaced by explicit native motion contracts.
        g.update(record_perlage=self.record_perlage,register_paper=self.register_paper,save_masks=self.save_masks,
                 metal=lambda *a,**k:None,index=lambda o,step,lever=False:setattr(o,'motion',{'kind':'lever' if lever else 'index','step_rad':step}),
                 rotate_balance=lambda o:setattr(o,'motion',{'kind':'balance'}),LETTERS={},EDGES=[],rng=g['random'].Random(g['SEED']))
        root=self.object('Ebauche',(0,0));root.location=(*g['base'].HEART[:2],g['base'].TOP);root.rotation_euler.z=g['ANGLE']
        case=self.object('Case_axes',(0,0),root);case.rotation_euler.z=-g['ANGLE']
        g.update(ROOT=root,CASE=case)
        # Exact order of original geometry-producing build() region functions; only shader author omitted.
        order=('inscriptions','watchcase','pendant','plate','pearlwork','recesses','train','engine_turning','bridges','escapement','balance','cock','swan_neck','ornament','patina','lubricate','oily_rims','residues','bench_litter','fitments','tissue_spares','worn_silver','loose_hands','crown_work','setting_yoke')
        for fun in order:
            before=len(self.mesh_names);g[fun]();print(f'  done {fun}: {len(self.mesh_names)-before} objects',flush=True)
        self.add_bench(g['base'])
        for o in self.registry:
            xf=UsdGeom.Xformable(self.stage.GetPrimAtPath(o.path))
            xf.AddTranslateOp(UsdGeom.XformOp.PrecisionDouble).Set(Gf.Vec3d(*o.location))
            r=list(o.rotation_euler);deg=[math.degrees(t) for t in r]
            if abs(r[0])+abs(r[1])<1e-15:xf.AddRotateZOp(UsdGeom.XformOp.PrecisionDouble).Set(deg[2]);rotop='xformOp:rotateZ'
            else:xf.AddRotateXYZOp(UsdGeom.XformOp.PrecisionDouble).Set(Gf.Vec3d(*deg));rotop='xformOp:rotateXYZ'
            if o.manifest:
                o.manifest.update(parent_path=o.parent.path if o.parent else None,location_m=list(o.location),translate_m=list(o.location),rotation_rad=r,rotation_deg=deg,rotation_op=rotop,motion=o.motion)
        self.stage.GetRootLayer().customLayerData={'provenance':f'NVIDIA Nanolize {REV}: direct procedural geometry; native USD modelling extension, no Blender runtime','sourceAstSha256':ast_sha}
        self.stage.GetRootLayer().Save()
        objs=[o.manifest for o in self.registry if o.manifest]
        self.manifest={'source_revision':REV,'source_sha':EXPECTED,'executable_ast_sha256':ast_sha,'blender_runtime':False,'prebuilt_geometry_imported':False,
            'geometry_layer':self.out.name,'geometry_layer_sha256':sha(self.out),'geometry_bytes':self.out.stat().st_size,'native_part_count':len(objs),'objects':objs,'parts':objs,
            'root_path':root.path,'case_path':case.path,'root_transform_m':list(root.location),'root_rotation_rad':list(root.rotation_euler),
            'stock_slots':self.stock_slots,'stock_slots_pending':len(self.stock_slots),'exact_numeric_source_vertices':sum(o['original_vertices'] for o in objs),
            'exact_numeric_source_faces':sum(o['original_faces'] for o in objs),'procedural_vertices':sum(o['vertices'] for o in objs),
            'procedural_faces':sum(o['faces'] for o in objs),'procedural_corners':sum(o['corners'] for o in objs),'source_order':list(order),
            'cdt':self.cdt,'s3_polish':self.polishes,'masks':self.masks,'source_edges':g['EDGES'],
            'source_origin_m':list(g['base'].HEART),'source_case_radius_mm':g['RADIUS'],'bench_survey':'actual source MAT_XY physical surface; procedural felt look; no source photograph','elapsed_seconds':time.perf_counter()-self.ts}
        return self.manifest
def main():
    ap=argparse.ArgumentParser();ap.add_argument('--output',type=Path,default=PROJECT/'build/geometry.usdc')
    ap.add_argument('--manifest',type=Path,default=PROJECT/'build/geometry-manifest.json')
    ap.add_argument('--all-procedural',action='store_true',help='CPU source verification only; do not use this as stock-integrated release')
    a=ap.parse_args()
    if a.output.exists() or a.manifest.exists():raise SystemExit('Use new output paths, no overwrites')
    a.output.parent.mkdir(parents=True,exist_ok=True)
    obj=Author(a.output,PROJECT/'assets/materials',not a.all_procedural)
    m=obj.run()
    a.manifest.write_text(json.dumps(m,indent=2,ensure_ascii=False)+'\n')
    print(json.dumps({k:m[k] for k in ('native_part_count','exact_numeric_source_vertices','exact_numeric_source_faces','procedural_vertices','procedural_faces','stock_slots_pending','geometry_bytes','elapsed_seconds')},indent=2),flush=True)
if __name__=='__main__':main()
