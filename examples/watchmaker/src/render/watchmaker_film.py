"""ShapeRelay Watchmaker native film host: unchanged installed app.GPU.run broker, independent shot, real USD time. No Blender/Cycles/legacy stage references."""
import argparse,hashlib,json,os,sys,time,uuid,importlib.util
from pathlib import Path
from pxr import Sdf,Usd,UsdRender
from closure import fingerprint
P=Path(__file__).resolve().parent
sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
def main():
 a=argparse.ArgumentParser();a.add_argument('--shaperelay',type=Path,default=P.parents[3]);a.add_argument('--stage',type=Path,required=True);a.add_argument('--out',type=Path,required=True);a.add_argument('--product',default='/Watchmaker/Render/Product');a.add_argument('--first',type=int,required=True);a.add_argument('--last',type=int,required=True);a.add_argument('--chunk',type=int,default=24);a.add_argument('--mode',choices=['PathTracing'],default='PathTracing');a.add_argument('--check-only',action='store_true');x=a.parse_args();assert 1<=x.first<=x.last<=120 and 1<=x.chunk<=24
 st=x.stage.resolve(strict=True);out=x.out.resolve();assert not out.exists();root=x.shaperelay.resolve();appfile=root/'shaperelay/app.py'; assert appfile.is_file()
 s=Usd.Stage.Open(st.as_posix());assert s and s.GetTimeCodesPerSecond()==24 and s.GetStartTimeCode()<=x.first<=x.last<=s.GetEndTimeCode();prod=UsdRender.Product.Get(s,x.product);assert prod;resolution=list(prod.GetResolutionAttr().Get());assert resolution in ([1920,1080],[3840,2160]);cam=prod.GetCameraRel().GetTargets();assert len(cam)==1 and s.GetPrimAtPath(cam[0]);mode=prod.GetPrim().GetAttribute('omni:rtx:rendermode');assert mode and mode.Get()==x.mode and prod.GetPrim().GetAttribute('omni:rtx:pt:samplesPerPixel').Get()==64
 var_paths={s.GetPrimAtPath(p).GetAttribute('sourceName').Get():str(p) for p in prod.GetOrderedVarsRel().GetTargets()};assert set(var_paths)>={'HdrColor','LdrColor'};has_hdr=True
 closure=fingerprint(st)
 if x.check_only:os.environ['SHAPERELAY_RTX_PY']=sys.executable
 spec=importlib.util.spec_from_file_location('watchmaker_shaperelay_stock_broker',appfile);app=importlib.util.module_from_spec(spec);spec.loader.exec_module(app);orig_here=app.HERE;assert app.RTX_PY.is_file();app.HERE=P/'film_worker';out.mkdir(parents=True,exist_ok=False);session={'uuid':uuid.uuid4().hex,'stage':str(st),'stage_sha256':sha(st),'dependency_closure':closure,'out':str(out),'mode':x.mode,'first':x.first,'last':x.last,'product':x.product,'resolution':resolution,'keep_hdr':has_hdr,'render_var_paths':var_paths,'check_only':x.check_only,'stock_app_sha256':sha(appfile),'project_worker_sha256':sha(app.HERE/'worker.py'),'stock_app':str(appfile),'runtime':str(app.RTX_PY),'stock_api':'shaperelay.app.GPU.run','render_source_clock':'frame/24 sec; output PTS (frame-1)/24; source F1..120','source_independence':True};j=out/'session.json';j.write_text(json.dumps(session,indent=2));os.environ['WATCHMAKER_FILM_SESSION']=str(j);t=time.perf_counter();receipts=[]
 try:
  for f in range(x.first,x.last+1,x.chunk):
   assert fingerprint(st)==closure,'USD/asset dependencies changed before a chunk; use a new version'
   n=min(x.chunk,x.last-f+1);r=app.gpu.run(st,out/f'F{f:04d}.png',n);assert r['uuid']==session['uuid'] and r['first']==f and r['frames']==n;assert fingerprint(st)==closure,'USD/asset dependencies changed during a chunk; do not mix frames';receipts.append(r)
 finally:app.gpu.close();app.HERE=orig_here
 result={'session':session,'rendered':not x.check_only,'chunks':receipts,'one_worker':len({q['pid'] for q in receipts})==1,'wall_s':time.perf_counter()-t};assert result['one_worker'];(out/'session-receipt.json').write_text(json.dumps(result,indent=2));print(json.dumps(result),flush=True)
if __name__=='__main__':main()
