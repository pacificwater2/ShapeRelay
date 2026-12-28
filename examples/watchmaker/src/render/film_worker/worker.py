"""Persistent independent native OVRTX frame author. No old project assets or optics. Use approved stage's actual LdrColor output; retain actual native floating-point HDR where requested."""
import os,sys,json,traceback,time,hashlib,gc
from pathlib import Path
stream=os.fdopen(os.dup(1),'w',encoding='utf-8');os.dup2(2,1);os.environ.setdefault('NVIDIA_OMNIVERSE_PRODUCT_TELEMETRY_DISABLED','1')
session=json.loads(Path(os.environ['WATCHMAKER_FILM_SESSION']).read_text());out=Path(session['out']);usd=Path(session['stage']);product=session['product'];width,height=session['resolution'];next_frame=session['first'];r=st=pool=None;ord=0

def render(job):
 global r,st,pool,ord,next_frame
 first=next_frame;n=int(job['steps']);assert Path(job['usd']).resolve()==usd and Path(job['png']).resolve()==out/f'F{first:04d}.png' and first+n-1<=session['last'] and 1<=n<=24;t=time.perf_counter()
 if session['check_only']:
  next_frame+=n;return {'first':first,'frames':n,'pid':os.getpid(),'uuid':session['uuid'],'kind':'stock broker protocol only; no GPU calls'}
 import numpy as np
 from PIL import Image
 import ovrtx,ovstage as ov
 from concurrent.futures import ThreadPoolExecutor
 if r is None:
  assert first==session['first'];(out/'datastore').mkdir();cfg=ovrtx.RendererConfig(active_cuda_gpus='0',enable_pathtracing=session['mode']=='PathTracing',enable_realtimepathtracing=session['mode']=='RealTimePathTracing',enable_minimal=False,keep_system_alive=False,enable_crash_reporter=False,log_file_path=str(out/'ovrtx-native.log'),log_level='warning',datastore_cache='local://'+(out/'datastore').as_posix());r=ovrtx.Renderer(cfg);st=ov.Stage('ShapeRelayWatchmaker');r.attach_ovstage(st);ord=1;ov.population.open_usd(st,usd.as_posix(),ordinal=ord,time=first/24.);st.advance_write_floor(ord,ov.Scope.ALL).wait();r.reset(time=(first-1)/24.);pre=r.step({product},0.,ordinal=ord);del pre;pool=ThreadPoolExecutor(max_workers=2)
 def map_frame(frame,var):
  rv=frame.render_vars;wanted=session['render_var_paths'][var];keys=list(rv.keys());matches=[p for p in keys if p.rsplit('/',1)[-1]==var]
  key=wanted if wanted in keys else (matches[0] if len(matches)==1 else None)
  if key is None:raise KeyError(('RenderVar unresolved',var,wanted,keys))
  m=rv[key].map(device=ovrtx.Device.CPU)
  try:a=np.from_dlpack(m).copy()
  finally:m.unmap()
  assert a.shape[:2]==(height,width) and np.isfinite(a).all(),(var,a.shape,a.dtype);return a
 def save(f,ldr,hdr,meas):
  assert ldr.ndim==3 and ldr.shape[2] in (3,4);lo=float(ldr.min());hi=float(ldr.max());row={'frame':f,'ordinal':meas[0],'clock_s':meas[1],'render_and_map_s':meas[2],'iterations_waited':meas[3],'ldr_raw_sha256':hashlib.sha256(ldr.tobytes()).hexdigest(),'ldr_dtype':str(ldr.dtype),'ldr_range':[lo,hi],'render_var_keys':meas[4]}
  if ldr.dtype==np.uint8:ldr8=ldr
  elif np.issubdtype(ldr.dtype,np.floating) and lo>=-1e-6 and hi<=1.000001:
   l=out/f'F{f:04d}-ldr.npy';np.save(l,ldr);row['ldr_npy_sha256']=hashlib.sha256(l.read_bytes()).hexdigest();ldr8=np.rint(np.clip(ldr,0,1)*255).astype(np.uint8);row['ldr_png_conversion']='native normalized float LDR to uint8 RGB'
  else:
   l=out/f'F{f:04d}-ldr.npy';np.save(l,ldr);row['ldr_npy_sha256']=hashlib.sha256(l.read_bytes()).hexdigest();ldr8=None;row['ldr_png_conversion']='unsupported LDR numeric range; raw preserved without conversion'
  if ldr8 is not None:
   p=out/f'F{f:04d}.png';Image.fromarray(ldr8[...,:3]).save(p,format='PNG',compress_level=3);row['png_sha256']=hashlib.sha256(p.read_bytes()).hexdigest();row['png_size_bytes']=p.stat().st_size
  if hdr is not None:
   assert np.issubdtype(hdr.dtype,np.floating) and hdr.ndim==3 and hdr.shape[2] in (3,4),(hdr.dtype,hdr.shape);h=out/f'F{f:04d}.npy';np.save(h,hdr,allow_pickle=False);row['hdr_sha256']=hashlib.sha256(hdr.tobytes()).hexdigest();row['hdr_file_sha256']=hashlib.sha256(h.read_bytes()).hexdigest();row['hdr_size_bytes']=h.stat().st_size;row['hdr_dtype']=str(hdr.dtype);row['hdr_range']=[float(hdr.min()),float(hdr.max())]
  # Durable per-frame receipt after both native files are complete. This is a hardening after the measured 4K restart, not a claimed prior benchmark.
  row['session_uuid']=session['uuid'];row['stage_sha256']=session['stage_sha256'];row['closure_sha256']=session['dependency_closure']['closure_sha256'];row['resolution']=[width,height];receipt=out/f'F{f:04d}.receipt.json';tmp=receipt.with_suffix('.tmp');assert not receipt.exists() and not tmp.exists();tmp.write_text(json.dumps(row,indent=2));os.replace(tmp,receipt)
  return row
 pending=[];done=[]
 for f in range(first,first+n):
  if f!=session['first']:
   ord+=1;ov.population.update_from_usd_time_async(st,ordinal=ord,time=f/24.).wait();v=st.compute_hierarchy(input_ordinal=ord,output_ordinal=ord)
   if hasattr(v,'wait'):v.wait()
   st.advance_write_floor(ord,ov.Scope.ALL).wait()
  t0=time.perf_counter();z=r.step({product},1./24.,ordinal=ord);frame=z[product].frames[-1];steps=1
  if session['mode']=='PathTracing':
   for _ in range(64):
    if frame.converged:break
    del frame,z;z=r.step({product},0.,ordinal=ord);frame=z[product].frames[-1];steps+=1
   if not frame.converged:raise RuntimeError('PT did not converge within bounded frame iterations')
  if abs(z.simulation_end_time-f/24.)>=1e-5:raise RuntimeError(('source clock mismatch',z.simulation_end_time,f/24.))
  hdr=map_frame(frame,'HdrColor') if session['keep_hdr'] else None;ldr=map_frame(frame,'LdrColor');meas=(ord,float(z.simulation_end_time),time.perf_counter()-t0,steps,list(frame.render_vars.keys()));del frame,z
  pending.append(pool.submit(save,f,ldr,hdr,meas));
  if len(pending)>=3:done.append(pending.pop(0).result())
  if (out/'STOP_AFTER_CURRENT_FRAME').exists():raise InterruptedError('authorized resource/operator stop')
 done += [p.result() for p in pending];assert len(done)==n
 with (out/'frames.jsonl').open('a',encoding='utf8')as f:
  for row in done:f.write(json.dumps(row)+'\n')
 next_frame+=n;return {'first':first,'frames':n,'pid':os.getpid(),'uuid':session['uuid'],'size':[width,height],'mode':session['mode'],'wall_s':time.perf_counter()-t,'first_ordinal':done[0]['ordinal'],'last_ordinal':done[-1]['ordinal']}
try:
 for line in sys.stdin:
  try:ans=render(json.loads(line));print(json.dumps(ans),file=stream,flush=True)
  except Exception as e:traceback.print_exc();print(json.dumps({'error':str(e)}),file=stream,flush=True);break
finally:
 if pool:pool.shutdown(wait=True)
 if r is not None:
  gc.collect();r.detach_ovstage();st.destroy();r.destroy()
