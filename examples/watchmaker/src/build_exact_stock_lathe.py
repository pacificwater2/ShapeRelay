# Source adaptation: NVIDIA Research Nanolize Watchmaker (pinned revision in upstream-manifest.json), Apache-2.0.
# Modified for independent ShapeRelay/OpenUSD native modeling; see NOTICE.md and UPSTREAM-LICENSE.txt.
from pathlib import Path
from verify_upstream import verify_upstream
verify_upstream(Path(__file__).resolve().parents[1])
import argparse,json,sys,time,hashlib,math,shutil
import numpy as np
from pxr import Usd,UsdGeom,UsdShade
P=Path(__file__).resolve().parents[1];ap=argparse.ArgumentParser();ap.add_argument('--shaperelay',type=Path,default=P.parents[1],help='Installed ShapeRelay repository root');a=ap.parse_args();runtime=a.shaperelay.resolve(strict=True);sys.path.insert(0,str(runtime/'shaperelay'));import app
app.OUT=P/'scratch/source-lathe-parts/jobs-supported';assert not app.OUT.exists();base=P/'scratch/source-lathe-parts';R={};d=math.hypot(1,12.35)
def retain(name,res):
 dst=P/'assets/stock-source-rings'/name;dst.mkdir(parents=True,exist_ok=False)
 for key,file in [('asset','asset.usd'),('source','model.sculta'),('glb','model.glb')]:shutil.copyfile(Path(res[key]),dst/file)
 return dst
items=[('Winding_central_washer_shared',1.46,2.27,11.85,.174,.04,84,'Gun',(.22,.24,.26)),('Winding_outer_ring_Rochet_54',d*54/86-1.28,d*54/86-.59,11.878,.106,.037,128,'Silver',(.75,.78,.81)),('Winding_outer_ring_Roue_couronne_32',d*32/86-1.28,d*32/86-.59,11.878,.106,.037,128,'Silver',(.75,.78,.81))]
def verify(n,prof,segs,res,wall,method):
 st=Usd.Stage.Open(res['asset']);p=next(p for p in st.Traverse() if p.IsA(UsdGeom.Mesh));m=UsdGeom.Mesh(p);v=np.asarray(m.GetPointsAttr().Get(),np.float64)*1000;rz=np.column_stack((np.linalg.norm(v[:,[0,2]],axis=1),v[:,1]));q=np.asarray(prof);u=q[:-1];w=q[1:]-u;diff=rz[:,None,:]-u[None,:,:];t=np.clip((diff*w[None,:,:]).sum(axis=-1)/(w*w).sum(axis=-1)[None,:],0,1);err=np.linalg.norm(diff-t[...,None]*w[None,:,:],axis=-1).min(axis=1);peak=float(err.max());
 # Validate physical watertight mesh after positional weld at 0.0001mm, tolerates normal seam duplicates.
 vv,inv=np.unique(np.round(v,4),axis=0,return_inverse=True);ct=np.asarray(m.GetFaceVertexCountsAttr().Get());inds=np.asarray(m.GetFaceVertexIndicesAttr().Get());assert all(ct==3);faces=inv[inds].reshape(-1,3);assert not np.any(np.diff(np.sort(faces,axis=1),axis=1)==0);edges=np.concatenate([faces[:,[0,1]],faces[:,[1,2]],faces[:,[2,0]]]);_,counts=np.unique(np.sort(edges,axis=1),axis=0,return_counts=True);boundary=int(np.sum(counts==1));nonmanifold=int(np.sum(counts>2));
 ro=max(x[0]for x in prof);r=min(x[0]for x in prof);ang=np.mod(np.arctan2(v[:,2],v[:,0]),2*np.pi);sel=np.abs(rz[:,0]-ro)<.0005;angles=np.unique(np.round(ang[sel],5));uniq=[]
 for a in sorted(angles):
  if not uniq or a-uniq[-1]>.0001:uniq.append(float(a))
 if len(uniq)>1 and 2*np.pi-uniq[-1]+uniq[0]<.0001:uniq.pop()
 result={'source_profile_mm':prof,'inner_outer_radius_mm':[r,ro],'requested_segs':segs,'actual_largest_r_angular_samples':len(uniq),'actual_profile_max_error_mm':peak,'actual_radius_range_mm':[float(rz[:,0].min()),float(rz[:,0].max())],'actual_z_range_mm':[float(rz[:,1].min()),float(rz[:,1].max())],'vertices':len(v),'unique_pos_welded':len(vv),'triangles':res['triangles'],'welded_boundary_edges':boundary,'nonmanifold_edges':nonmanifold,'asset':res['asset'],'mesh_path':str(p.GetPath()),'source':res['source'],'glb':res['glb'],'seconds':wall,'sha256':hashlib.sha256(Path(res['asset']).read_bytes()).hexdigest(),'gpu_called':False,'warnings':res['warnings'],'stock_method':method}
 print(n,'actual tris',res['triangles'],'max profile error(mm)',peak,'boundary',boundary,'nonmanifold',nonmanifold,'angular',len(uniq),'expected',segs,'warnings',res['warnings'],flush=True)
 assert peak<.005 and len(uniq)==segs and boundary==0 and nonmanifold==0 and not res['warnings'],result
 retained=retain(n,res);result['asset_sha256_retained']=hashlib.sha256((retained/'asset.usd').read_bytes()).hexdigest();return result
for n,r,ro,z,h,b0,segs,mat,col in items:
 b=min(h*.45,(ro-r)*.35,b0);prof=[(r,z),(ro-b,z),(ro,z+b),(ro,z+h-b),(ro-b,z+h),(r+b,z+h),(r,z+h-b),(r,z)]
 src='units("mm")\n'+n+' = revolve('+json.dumps(prof)+',segs='+str(segs)+') | mat("'+mat+'",color='+str(col)+',metallic=0.96,roughness=0.18)\n';t=time.perf_counter();res=app.make(src,name=n,width=1080,height=1080,floor=False,render=False);assert res['parts']==1 and app.gpu.proc is None;R[n]=verify(n,prof,segs,res,time.perf_counter()-t,'stock revolve exact source profile')
# A exact 225 source profile stock loft explicit 225-point circular sections, native boolean void. No approximation if gate passes.
n='Boite_argent_brass_ring';r=27.47;ro=28.12;z=7.81;h=.76;b=min(h*.45,(ro-r)*.35,.096);segs=225;prof=[(r,z),(ro-b,z),(ro,z+b),(ro,z+h-b),(ro-b,z+h),(r+b,z+h),(r,z+h-b),(r,z)];angles=np.arange(segs)*2*np.pi/segs
xy=lambda radius:[[float(radius*np.cos(a)),float(radius*np.sin(a))] for a in angles]
outer=[(z,xy(ro-b)),(z+b,xy(ro)),(z+h-b,xy(ro)),(z+h,xy(ro-b))];inner=[(z-.01,xy(r)),(z+h-b,xy(r)),(z+h,xy(r+b)),(z+h+.01,xy(r+b))];src='units("mm")\n_outer=loft('+json.dumps(outer,separators=(',',':'))+',t=0)\n_inner=loft('+json.dumps(inner,separators=(',',':'))+',t=0)\n'+n+' = _outer | cut(_inner) | mat("Honey",color=(0.72,0.52,0.21),metallic=.96,roughness=.18)\n';t=time.perf_counter()
try:
 res=app.make(src,name=n,width=1080,height=1080,floor=False,render=False);assert res['parts']==1 and app.gpu.proc is None;R[n]=verify(n,prof,segs,res,time.perf_counter()-t,'stock 225-section loft outer/cut exact inner source profile')
except Exception as e:
 R['A_source_case_ring_gate_failed']={'reason':str(e)[:1000],'source_profile_mm':prof,'requested_segs':225,'fallback':'retain exact official analytic225 ring authored natively; cannot silently use stock revolve128', 'original_stock_revolve_warning':'segs225 clamped to128'};print('A gate fail',str(e)[:400],flush=True)
assert 'A_source_case_ring_gate_failed' not in R and len(R)==4,'stock gate failed: inspect original output; never silently replace precision'
(P/'receipts').mkdir(exist_ok=True)
(P/'receipts/exact-stock-lathe-receipt.json').write_text(json.dumps({'stock_app':str(app.__file__),'source_units':'mm','usd_up_axis':'Y','usd_units_m':1,'profiles':R,'gpu_called':False,'from_official_procedural_profile':True},indent=2));print('STOCK_SOURCE_LATHE_PASS',[(k,v.get('actual_largest_r_angular_samples'))for k,v in R.items()])
