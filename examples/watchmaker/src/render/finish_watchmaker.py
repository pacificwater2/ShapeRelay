"""Verify native PT receipts, grade true linear HDR with sealed S3 LUT, encode and decode actual frames. CPU-only, non-destructive."""
import argparse, hashlib, importlib.util, json, os, shutil, subprocess, time
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import numpy as np
from pxr import Usd
from closure import fingerprint
from PIL import Image

def sha(p):
 h=hashlib.sha256()
 with p.open('rb') as s:
  for b in iter(lambda:s.read(1024**2),b''):h.update(b)
 return h.hexdigest()
def grade_identity(lutpath, raw_ldr):
 if raw_ldr:return None,None,None
 bake=json.loads(lutpath.with_suffix('.receipt.json').read_text());lut_sha=sha(lutpath);config_sha=bake['config_sha256'];assert bake['lut_sha256']==lut_sha and len(config_sha)==64 and all(c in '0123456789abcdef'for c in config_sha),'OCIO bake receipt does not match actual LUT/config';lut=np.load(lutpath,allow_pickle=False);assert lut.shape==(97,97,97,3) and np.issubdtype(lut.dtype,np.floating) and np.isfinite(lut).all();return lut,lut_sha,config_sha

def verify_grade_reuse(previous,stsha,closure,recipe,lut_sha,config_sha):
 assert previous['stage_sha']==stsha and previous.get('dependency_closure')==closure and previous['grade']==recipe and previous.get('grade_lut_sha256','missing')==lut_sha and previous.get('grade_config_sha256','missing')==config_sha,'old or mismatched source/LUT/OCIO grade receipt; do not reuse'

def main():
 ap=argparse.ArgumentParser();ap.add_argument('--candidate',type=Path,default=Path(__file__).resolve().parents[2]);ap.add_argument('--stage',type=Path,required=True);ap.add_argument('--batches',nargs='+',type=Path,required=True);ap.add_argument('--first',type=int,default=1);ap.add_argument('--last',type=int,required=True);ap.add_argument('--out',type=Path,required=True);ap.add_argument('--ffmpeg',type=Path,required=True);ap.add_argument('--grade-workers',type=int,default=2);ap.add_argument('--crf',type=int,default=18);ap.add_argument('--width',type=int,choices=[1920,3840],required=True);ap.add_argument('--raw-ldr',action='store_true');ap.add_argument('--reuse-grade',type=Path);a=ap.parse_args();assert 1<=a.first<=a.last<=120 and 1<=a.grade_workers<=3 and a.width in(1920,3840)
 candidate=a.candidate.resolve(strict=True);st=a.stage.resolve(strict=True);stsha=sha(st);closure=fingerprint(st);usd=Usd.Stage.Open(str(st));width,height=map(int,usd.GetPrimAtPath('/Watchmaker/Render/Product').GetAttribute('resolution').Get());assert [width,height] in ([1920,1080],[3840,2160]) and width==a.width;out=a.out.resolve();assert not out.exists();out.mkdir(parents=True);rows={};batch_receipts=[];t=time.perf_counter()
 for d in a.batches:
  d=d.resolve(strict=True);recovered=d/'recovery-receipt.json'
  if recovered.exists():
   q=json.loads(recovered.read_text());assert q['state']=='recovered-verified-frame-receipts' and q['stage_sha']==stsha and q.get('dependency_closure')==closure and q['no_source_rerender'] and sha(d/'frames.jsonl')==q['frame_receipt_sha256'];batch_receipts.append({'directory':d.name,'kind':q['state'],'frames':q['all_verified_source_frames'],'recovery_receipt_sha256':sha(recovered)})
  else:
   s=json.loads((d/'session-receipt.json').read_text());g=json.loads((d.with_name(d.name+'-guard')/'status.json').read_text());assert g['state']=='complete' and s['one_worker'] and s['rendered'] and s['session']['stage_sha256']==stsha and s['session'].get('dependency_closure')==closure and s['session']['mode']=='PathTracing';batch_receipts.append({'directory':d.name,'guard':g,'session_wall_s':s['wall_s'],'frames':[s['session']['first'],s['session']['last']]})
  for r in map(json.loads,(d/'frames.jsonl').read_text().splitlines()):
   f=r['frame'];assert f not in rows and abs(r['clock_s']-f/24)<1e-5 and r.get('closure_sha256')==closure['closure_sha256'];rows[f]=(d,r)
 expected=list(range(a.first,a.last+1));assert sorted(rows)==expected
 assert len(set(r['png_sha256'] for _,r in rows.values()))==len(expected) and len(set(r['hdr_sha256'] for _,r in rows.values()))==len(expected)
 spec=importlib.util.spec_from_file_location('grade_watchmaker_native',candidate/'src/grade_watchmaker.py');mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod);lut,lut_sha,config_sha=grade_identity(candidate/'assets/color/S3_AgX-MediumHigh-log97.npy',a.raw_ldr)
 graded=out/'frames';graded.mkdir();grade_recipe='raw native LDR' if a.raw_ldr else 'Watchmaker sealed HDR->AgX Medium High Contrast, exposure -.95, native source extras approximate';old_grades={};old=None
 if a.reuse_grade:
  old=a.reuse_grade.resolve(strict=True);previous=json.loads((old/'grade-receipt.json').read_text());verify_grade_reuse(previous,stsha,closure,grade_recipe,lut_sha,config_sha);old_grades={q['frame']:q for q in previous['frames']};assert set(old_grades)<=set(expected)
 def grade(f):
  d,r=rows[f];h=d/f'F{f:04d}.npy';p=d/f'F{f:04d}.png';assert sha(h)==r['hdr_file_sha256'] and sha(p)==r['png_sha256'];v=np.load(h,allow_pickle=False);assert v.shape[:2]==(height,width) and str(v.dtype)==r['hdr_dtype'] and np.isfinite(v).all();assert hashlib.sha256(v.tobytes()).hexdigest()==r['hdr_sha256'];dest=graded/f'F{f:04d}.png'
  if f in old_grades:
   prev=old_grades[f];g=old/'frames'/f'F{f:04d}.png';assert prev['source_hdr_file_sha256']==r['hdr_file_sha256'] and prev['source_png_sha256']==r['png_sha256'] and sha(g)==prev['graded_png_sha256'];shutil.copyfile(g,dest);assert sha(dest)==prev['graded_png_sha256'];return {**prev,'reused_verified_grade':True}
  if a.raw_ldr:Image.open(p).convert('RGB').save(dest,compress_level=3)
  else:Image.fromarray(np.rint(mod.finish(v,lut,f,True)*255).astype(np.uint8),'RGB').save(dest,compress_level=3)
  return {'frame':f,'source_hdr_file_sha256':r['hdr_file_sha256'],'source_hdr_dtype':r['hdr_dtype'],'source_png_sha256':r['png_sha256'],'graded_png_sha256':sha(dest),'graded_png_size':dest.stat().st_size}
 with ThreadPoolExecutor(max_workers=a.grade_workers) as ex:grades=list(ex.map(grade,expected))
 assert fingerprint(st)==closure,'USD/asset dependencies changed while finishing';assert len(set(r['graded_png_sha256'] for r in grades))==len(expected);grade_s=time.perf_counter()-t;(out/'grade-receipt.json').write_text(json.dumps({'stage_sha':stsha,'dependency_closure':closure,'grade':grade_recipe,'grade_lut_sha256':lut_sha,'grade_config_sha256':config_sha,'reused_grade_frames':sum(1 for r in grades if r.get('reused_verified_grade')),'stage_batches':batch_receipts,'grade_s':grade_s,'frames':grades},indent=2));dest=out/f'Watchmaker-S3-native-F{a.first:03d}-{a.last:03d}-{width}w24.mp4'
 # Both the watch AgX LUT and native LDR are display-encoded. Preserve source sRGB image appearance with documented sRGB->BT709 transfer and matrix.
 vf='format=gbrpf32le,zscale=matrixin=gbr:transferin=iec61966-2-1:primariesin=709:rangein=full:matrix=709:transfer=709:primaries=709:range=limited,format=yuv420p'
 # Native 1080p or 4K master: no scale filter
 cmd=[str(a.ffmpeg.resolve(strict=True)),'-hide_banner','-loglevel','error','-n','-framerate','24','-start_number',str(a.first),'-i',str(graded/'F%04d.png'),'-frames:v',str(len(expected)),'-vf',vf,'-an','-c:v','libx264','-preset','medium','-crf',str(a.crf),'-profile:v','high','-level','5.1' if width==3840 else '4.1','-colorspace','bt709','-color_primaries','bt709','-color_trc','bt709','-movflags','+faststart',str(dest)]
 te=time.perf_counter();subprocess.run(cmd,check=True);encode_s=time.perf_counter()-te;td=time.perf_counter();job=subprocess.run([cmd[0],'-hide_banner','-loglevel','error','-i',str(dest),'-map','0:v:0','-f','framemd5','-'],text=True,capture_output=True,check=True);md5=job.stdout;lines=[q.split(',') for q in md5.splitlines() if not q.startswith('#') and q.strip()];assert '#tb 0: 1/24' in md5 and len(lines)==len(expected) and [int(q[2]) for q in lines]==list(range(len(expected))) and len(set(q[-1].strip() for q in lines))==len(expected);assert '#dimensions 0: %dx%d'%(width,height) in md5;(out/'decoded-frames.framemd5').write_text(md5);decode_s=time.perf_counter()-td
 v=dest.read_bytes();assert v.find(b'moov')>0 and v.find(b'moov')<v.find(b'mdat');receipt={'output':dest.name,'sha256':sha(dest),'size_bytes':dest.stat().st_size,'frames':len(expected),'duration_s':len(expected)/24,'fps':'24/1','decoded_unique_frames':len(set(q[-1].strip() for q in lines)),'pts_timebase':'1/24','source_first_last':[a.first,a.last],'grade_s':grade_s,'encode_s':encode_s,'decode_s':decode_s,'total_finish_s':time.perf_counter()-t,'command':cmd,'faststart':True,'audio':False};(out/'movie-receipt.json').write_text(json.dumps(receipt,indent=2));print(json.dumps(receipt),flush=True)
if __name__=='__main__':main()