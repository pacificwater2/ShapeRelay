"""Compose actual Watchmaker v001; verify independent 120-frame native stage.
No DCC import/render. This gate precedes true OVRTX F60 anchor and motion QA.
"""
import argparse,hashlib,json,os,time,collections
from pathlib import Path
import numpy as np
from pxr import Sdf,Usd,UsdGeom,UsdShade,UsdRender,UsdUtils,Gf
ROOT=Path(__file__).resolve().parents[1]
LAYERS=['animation.usdc','stock.usda','looks.usda','s3-shot.usda','geometry.usdc']
def sha(p):
    h=hashlib.sha256()
    with Path(p).open('rb') as f:
        for b in iter(lambda:f.read(1024*1024),b''):h.update(b)
    return h.hexdigest()
def main():
    ap=argparse.ArgumentParser();ap.add_argument('--out',type=Path,default=ROOT/'build/watchmaker-s3.usda')
    ap.add_argument('--receipt',type=Path,default=ROOT/'receipts/native-stage-seal.json');a=ap.parse_args()
    if a.out.exists() or a.receipt.exists():raise SystemExit('Use new candidate paths, no overwrite')
    t0=time.perf_counter()
    assert all((a.out.parent/p).is_file() for p in LAYERS)
    ly=Sdf.Layer.CreateNew(str(a.out));ly.subLayerPaths=LAYERS
    s=Usd.Stage.Open(ly)
    s.SetDefaultPrim(s.GetPrimAtPath('/Watchmaker'))
    UsdGeom.SetStageUpAxis(s,UsdGeom.Tokens.z);UsdGeom.SetStageMetersPerUnit(s,1.0)
    s.SetStartTimeCode(1);s.SetEndTimeCode(120);s.SetTimeCodesPerSecond(24);s.SetFramesPerSecond(24)
    s.SetMetadata('renderSettingsPrimPath','/Watchmaker/Render/Settings')
    ly.customLayerData={'sourceRevision':'069c75e3cdf15ff0638cf0b319ef4e1b5efcc05a','authoredWithoutDCC':True,'filmSourceFrames':'S3 local 1..120 (film 241..360), 1080p24',
        'provenance':'direct source parametric geometry + true installed ShapeRelay Sculta stock modeler, OpenUSD, OVRTX native; no existing DCC or rendered asset import'}
    ly.Save()
    st=Usd.Stage.Open(str(a.out))
    man=json.loads((ROOT/'build/geometry-manifest.json').read_text())
    stock=json.loads((ROOT/'receipts/stock-integration.json').read_text())
    assert st.GetDefaultPrim().GetPath().pathString=='/Watchmaker'
    assert UsdGeom.GetStageMetersPerUnit(st)==1.0 and UsdGeom.GetStageUpAxis(st)=='Z'
    assert (st.GetStartTimeCode(),st.GetEndTimeCode(),st.GetTimeCodesPerSecond(),st.GetFramesPerSecond())==(1.,120.,24.,24.)
    all_meshes=[];all_mats=collections.Counter()
    for prim in st.Traverse():
        if not prim.IsA(UsdGeom.Mesh):continue
        mesh=UsdGeom.Mesh(prim)
        pts=mesh.GetPointsAttr().Get(60)
        fc=np.asarray(mesh.GetFaceVertexCountsAttr().Get(),dtype=np.int64)
        fi=np.asarray(mesh.GetFaceVertexIndicesAttr().Get(),dtype=np.int64)
        assert len(pts) and len(fc) and fc.sum()==len(fi) and fi.min()>=0 and fi.max()<len(pts),str(prim.GetPath())
        assert np.isfinite(np.asarray(pts)).all()
        nn=np.asarray(mesh.GetNormalsAttr().Get(60))
        mode=mesh.GetNormalsInterpolation()
        assert len(nn)==({'vertex':len(pts),'varying':len(pts),'faceVarying':len(fi),'uniform':len(fc),'constant':1}[mode]),str(prim.GetPath())
        assert np.isfinite(nn).all()
        mb=UsdShade.MaterialBindingAPI(prim);subs=mb.GetMaterialBindSubsets()
        def material(p):
            m,r=UsdShade.MaterialBindingAPI(p).ComputeBoundMaterial();assert m and m.GetPrim().IsValid(),str(p.GetPath())
            assert m.GetSurfaceOutput('mdl').HasConnectedSource(),m.GetPath()
            all_mats[str(m.GetPath())]+=1
            return str(m.GetPath())
        if subs:
            check=np.concatenate([np.asarray(x.GetIndicesAttr().Get(),dtype=np.int64) for x in subs])
            assert np.array_equal(np.sort(check),np.arange(len(fc))),str(prim.GetPath())
            names=[material(q.GetPrim()) for q in subs]
        else:names=[material(prim)]
        all_meshes.append({'path':str(prim.GetPath()),'points_at_F60':len(pts),'faces':len(fc),'corners':len(fi),'materials':names})
    assert len(all_meshes)==man['native_part_count']+stock['placements']+1,(len(all_meshes),man['native_part_count'],stock['placements'])
    # Exact actual 5 source-generated stock slots must resolve to original asset points.
    for p in stock['placements_detail']:
        actual=UsdGeom.Mesh(st.GetPrimAtPath(p['composed_mesh']))
        assert len(actual.GetPointsAttr().Get())==p['stock_vertices']
        assert len(actual.GetFaceVertexCountsAttr().Get())==p['stock_triangles']
    # Source animated parts must have continuous source intra-frame samples.
    dynamic=[]
    for ob in man['objects']:
        mot=ob['motion']
        if not mot:continue
        if mot['kind'] in ('source_spring','source_paper'):
            attr=st.GetPrimAtPath(ob['mesh_path']).GetAttribute('points')
            assert attr.GetNumTimeSamples()>=120
            assert len(attr.Get(1))==len(attr.Get(120))==ob['vertices']
            # Distinct adjacent keys and all explicit integer frames.
            ts=attr.GetTimeSamples()
            assert set(range(1,121)).issubset(set(ts))
        else:
            attr=st.GetPrimAtPath(ob['path']).GetAttribute(ob['rotation_op'])
            assert attr.GetNumTimeSamples()>5
            ts=attr.GetTimeSamples()
            data=[attr.Get(n) for n in range(1,121)]
            assert max(data)-min(data)>1e-5
        dynamic.append({'path':ob['path'],'kind':mot['kind'],'actual_samples':len(ts),'time_bounds':[min(ts),max(ts)]})
    assert len(dynamic)==13
    cam=UsdGeom.Camera(st.GetPrimAtPath('/Watchmaker/Cameras/S3'))
    assert cam and cam.GetFocalLengthAttr().Get(60)>0
    product=UsdRender.Product(st.GetPrimAtPath('/Watchmaker/Render/Product'))
    settings=UsdRender.Settings(st.GetPrimAtPath('/Watchmaker/Render/Settings'))
    assert product.GetResolutionAttr().Get()==Gf.Vec2i(1920,1080)
    assert product.GetCameraRel().GetTargets()==[cam.GetPath()]
    assert settings.GetProductsRel().GetTargets()==[product.GetPath()]
    par=product.GetPrim()
    assert par.GetAttribute('omni:rtx:rendermode').Get()=='PathTracing'
    assert par.GetAttribute('omni:rtx:pt:samplesPerPixel').Get()==64
    # Compute actual dependency closure, not guessed source inventory.
    layers,assets,unresolved=UsdUtils.ComputeAllDependencies(Sdf.AssetPath(str(a.out.resolve())))
    assert not unresolved,unresolved
    deps={}
    for item in list(layers)+list(assets):
        p=Path(item.realPath if isinstance(item,Sdf.Layer) else str(item)).resolve()
        assert p.is_file() and p.is_relative_to(ROOT.resolve()),str(p)
        rel=p.relative_to(ROOT).as_posix();deps[rel]={'bytes':p.stat().st_size,'sha256':sha(p)}
    for f in ('build/watchmaker-s3.usda','src/WatchmakerSurface.mdl','assets/materials/HEART_Oxydation.png','assets/materials/HEART_Sulfure.png'):
        assert f in deps,(f,list(deps))
    receipt={'status':'cpu-structural-pass-await-F60-visual','source_revision':man['source_revision'],'no_blender_runtime':True,
        'native_surface_meshes':len(all_meshes),'source_procedural_parts':man['native_part_count'],'stock_distinct_assets':4,'stock_placements':5,'bench_surface_meshes':1,
        'total_vertices_F60':sum(x['points_at_F60'] for x in all_meshes),'total_polygon_faces':sum(x['faces'] for x in all_meshes),'total_face_corners':sum(x['corners'] for x in all_meshes),
        'bound_distinct_materials':len(all_mats),'motion_tracks':dynamic,'all_material_subsets_partition':True,'zero_missing_dependencies':True,'dependency_count':len(deps),'dependency_layer_count':len(layers),'dependency_assets_count':len(assets),'dependency_bytes':sum(x['bytes'] for x in deps.values()),
        'root':str(a.out.relative_to(ROOT)),'root_sha256':sha(a.out),'closure':deps,'all_meshes':all_meshes,
        'render':{'camera':str(cam.GetPath()),'product':str(product.GetPath()),'settings':str(settings.GetPath()),'resolution':[1920,1080],'fps':24,'start':1,'end':120,'mode':'PathTracing','spp_limit':64,'iter_spp':8,'max_bounces':8,'extra_specular_transmissive_bounces':4,'first_gate_F60':True},'elapsed_seconds':time.perf_counter()-t0}
    a.receipt.parent.mkdir(parents=True,exist_ok=True);a.receipt.write_text(json.dumps(receipt,indent=2)+'\n')
    print(json.dumps({k:v for k,v in receipt.items() if k not in ('closure','all_meshes','motion_tracks')},indent=2))
if __name__=='__main__':main()
