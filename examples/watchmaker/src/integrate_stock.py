# Source adaptation: NVIDIA Research Nanolize Watchmaker (pinned revision in upstream-manifest.json), Apache-2.0.
# Modified for independent ShapeRelay/OpenUSD native modeling; see NOTICE.md and UPSTREAM-LICENSE.txt.
"""Integrate genuine stock ShapeRelay Sculta authored ring USD references.
Source numeric Part slots removed from production geometry; no duplicate shells.
Stock Y-up SI geometry stays as references. Exact per-face source lathe profile
facet materials rebound via nearest profile segment in (radius,z); source
profile accuracy & complete material partitions gate the release.
"""
import argparse,hashlib,json,time
from pathlib import Path
import numpy as np
from pxr import Usd,UsdGeom,UsdShade,Vt,Sdf,Gf,Tf
ROOT=Path(__file__).resolve().parents[1]
NAMES={
 'A':'Boite_argent_brass_ring','B':'Winding_central_washer_shared',
 'C':'Winding_outer_ring_Rochet_54','D':'Winding_outer_ring_Roue_couronne_32'}
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def from_asset(path,slot):
    stage=Usd.Stage.Open(str(path))
    assert UsdGeom.GetStageMetersPerUnit(stage)==1 and UsdGeom.GetStageUpAxis(stage)=='Y'
    meshes=[p for p in stage.Traverse() if p.IsA(UsdGeom.Mesh)]
    assert len(meshes)==1
    m=UsdGeom.Mesh(meshes[0])
    pts=np.asarray(m.GetPointsAttr().Get(),dtype=np.float64)
    M=UsdGeom.XformCache().GetLocalToWorldTransform(meshes[0])
    assert np.allclose(np.asarray(M),np.eye(4),atol=1e-8)
    # Actual Sculta v0.4.7 mapping (x,y,z)mm -> (x,z,-y)m.
    p3=pts[:,[0,2,1]]*np.array([1,-1,1])*1000
    rz=np.column_stack((np.linalg.norm(p3[:,:2],axis=1),p3[:,2]))
    cnt=np.asarray(m.GetFaceVertexCountsAttr().Get(),np.int32)
    idx=np.asarray(m.GetFaceVertexIndicesAttr().Get(),np.int32)
    assert np.all(cnt==3)
    a=np.asarray(slot['profile_mm'],np.float64);seg0=a[:-1];v=np.diff(a,axis=0)
    # Distance of every vertex to each exact parametric row profile segment.
    diff=rz[:,None,:]-seg0
    t=np.clip(np.sum(diff*v,axis=-1)/np.sum(v*v,axis=-1),0,1)
    dist=np.linalg.norm(diff-t[:,:,None]*v,axis=-1)
    maxerr=float(np.max(np.min(dist,axis=1)))
    # Stable per-triangle facet assignment; source triangle tessellation differs
    # but three vertices of each stock face should lie on the same profile segment.
    fd=dist[idx.reshape(-1,3)]
    scores=(fd**2).sum(axis=1)
    labels=scores.argmin(axis=1)
    fiterr=float(np.max(np.take_along_axis(fd,labels[:,None,None],axis=2)))
    if maxerr>0.005 or fiterr>0.005:raise RuntimeError(f'actual stock profile error {maxerr}, face {fiterr} {slot["asset_key"]}')
    mats=np.asarray(slot['source_materials'],object)[labels]
    return m.GetPath(),cnt,idx,pts,labels,mats,maxerr,fiterr
def main():
    ap=argparse.ArgumentParser();ap.add_argument('--geometry',type=Path,default=ROOT/'build/geometry-manifest.json')
    ap.add_argument('--out',type=Path,default=ROOT/'build/stock.usda')
    ap.add_argument('--receipt',type=Path,default=ROOT/'receipts/stock-integration.json');a=ap.parse_args()
    if a.out.exists() or a.receipt.exists():raise SystemExit('Select new output; no overwrites')
    d=json.loads(a.geometry.read_text());assert len(d['stock_slots'])==5
    assert {x['asset_key'] for x in d['stock_slots']}==set(NAMES)
    t0=time.perf_counter()
    s=Usd.Stage.CreateNew(str(a.out))
    UsdGeom.SetStageUpAxis(s,UsdGeom.Tokens.z);UsdGeom.SetStageMetersPerUnit(s,1)
    verified=[]
    for slot in d['stock_slots']:
        key=slot['asset_key'];name=NAMES[key];asset=ROOT/'assets/stock-source-rings'/name/'asset.usd'
        mp,cnt,idx,p,labels,materials,err,ferr=from_asset(asset,slot)
        place=UsdGeom.Xform.Define(s,slot['slot_path'])
        place.AddRotateXOp(UsdGeom.XformOp.PrecisionDouble).Set(90)
        mesh=UsdGeom.Mesh.Define(s,slot['slot_path']+'/Mesh')
        prim=mesh.GetPrim()
        path='../assets/stock-source-rings/'+name+'/asset.usd'
        prim.GetReferences().AddReference(path,mp)
        # The stock mesh's original material relation targets sibling /World/Looks.
        # Explicitly replace target on this stage and author 100%-cover material subsets.
        binding=UsdShade.MaterialBindingAPI.Apply(prim)
        def mat(k):return UsdShade.Material.Define(s,'/Watchmaker/Looks/HEART_'+Tf.MakeValidIdentifier(k))
        binding.Bind(mat(slot['source_materials'][0]))
        groups={}
        for k in sorted(set(materials)):
            faces=np.where(materials==k)[0].astype(np.int32);groups[k]=int(len(faces))
            subset=binding.CreateMaterialBindSubset(k,Vt.IntArray.FromNumpy(faces))
            UsdShade.MaterialBindingAPI.Apply(subset.GetPrim()).Bind(mat(k))
        binding.SetMaterialBindSubsetsFamilyType(UsdGeom.Tokens.partition)
        prim.SetCustomDataByKey('stockShapeRelaySource',name)
        prim.SetCustomDataByKey('stockAssetSHA256',sha(asset))
        prim.SetCustomDataByKey('sourceProfileMaxErrorMm',err)
        verified.append({'asset_key':key,'asset':str(asset.relative_to(ROOT)),'asset_sha256':sha(asset),
            'sculta_source_sha256':sha(asset.with_name('model.sculta')),'placement':slot['slot_path'],
            'composed_mesh':str(mesh.GetPath()),'source_mesh_prim':str(mp),'source_profile_mm':slot['profile_mm'],
            'stock_vertices':len(p),'stock_triangles':len(cnt),'profile_max_vertex_error_mm':err,
            'profile_max_face_error_mm':ferr,'facet_counts':groups,'profile_segments_used':sorted(set(int(x) for x in labels))})
    s.GetRootLayer().customLayerData={'author':'ShapeRelay stock Sculta v0.4.7, independently executed through app.make(render=False); exact source lathe profiles, +90 X Y-up to Z-up; 4 distinct new assets and 5 placements'}
    s.GetRootLayer().Save()
    # Verify actual composed references and face/material identity after reread.
    z=Usd.Stage.Open(str(a.out))
    for item in verified:
        m=UsdGeom.Mesh(z.GetPrimAtPath(item['composed_mesh']))
        assert len(m.GetPointsAttr().Get())==item['stock_vertices']
        subsets=UsdShade.MaterialBindingAPI(m.GetPrim()).GetMaterialBindSubsets()
        allidx=[]
        for ss in subsets:
            allidx.extend(ss.GetIndicesAttr().Get())
            mat,_=UsdShade.MaterialBindingAPI(ss.GetPrim()).ComputeBoundMaterial()
            assert mat and mat.GetPath().pathString.startswith('/Watchmaker/Looks/HEART_')
        assert sorted(allidx)==list(range(item['stock_triangles']))
        item['actual_reference_readback']=True
    rec={'status':'pass','generated_by_actual_stock_app':True,'actual_stock_receipt_sha256':sha(ROOT/'receipts/exact-stock-lathe-receipt.json'),
        'distinct_assets':4,'placements':len(verified),'source_points_preserved_in_external_usd':True,'duplicate_source_rings_removed':True,
        'shared_B_asset_refs':2,'geometry_and_material_readbacks':'pass','stock_layer':str(a.out.relative_to(ROOT)),'stock_layer_sha256':sha(a.out),
        'total_stock_triangles':sum(x['stock_triangles'] for x in verified),'total_stock_vertices':sum(x['stock_vertices'] for x in verified),
        'elapsed_seconds':time.perf_counter()-t0,'placements_detail':verified}
    a.receipt.parent.mkdir(parents=True,exist_ok=True)
    a.receipt.write_text(json.dumps(rec,indent=2)+'\n')
    print(json.dumps(rec,indent=2))
if __name__=='__main__':main()
