"""After stopping an interrupted render, retain only verified actual committed/per-frame checkpoint rows.
Does not terminate a renderer, remove an existing lease, or fabricate missing per-frame measurements.
"""
from pathlib import Path
import argparse,hashlib,json,os,shutil,ctypes,sys
import numpy as np
from PIL import Image
from closure import fingerprint
P=Path(__file__).resolve().parent
def sha(p):
 h=hashlib.sha256()
 with p.open('rb')as s:
  for b in iter(lambda:s.read(1024**2),b''):h.update(b)
 return h.hexdigest()
def absent(pid):
 if sys.platform!='win32':raise SystemExit('Windows guard resume only; never try to terminate a process here')
 k=ctypes.WinDLL('kernel32',use_last_error=True);k.OpenProcess.argtypes=[ctypes.c_ulong,ctypes.c_int,ctypes.c_ulong];k.OpenProcess.restype=ctypes.c_void_p;k.CloseHandle.argtypes=[ctypes.c_void_p];k.CloseHandle.restype=ctypes.c_int
 h=k.OpenProcess(0x1000,0,pid)
 if h:k.CloseHandle(h);return False
 return ctypes.get_last_error()==87

def read_rows(d,session):
 rows={}
 def add(q):
  f=q['frame'];assert session['first']<=f<=session['last'] and abs(q['clock_s']-f/24)<1e-5 and q['closure_sha256']==session['dependency_closure']['closure_sha256']
  if f in rows:assert rows[f]==q
  else:rows[f]=q
 j=d/'frames.jsonl'
 if j.exists():
  for line in j.read_text(encoding='utf8').splitlines():
   try:q=json.loads(line)
   except json.JSONDecodeError:continue
   add(q)
 for j in d.glob('F[0-9][0-9][0-9][0-9].receipt.json'):
  q=json.loads(j.read_text(encoding='utf8'));assert q['stage_sha256']==session['stage_sha256'] and q['session_uuid']==session['uuid'];add(q)
 return rows

def main():
 ap=argparse.ArgumentParser();ap.add_argument('--input',type=Path,required=True);ap.add_argument('--out',type=Path,required=True);x=ap.parse_args();old=x.input.resolve(strict=True);out=x.out.resolve();assert not out.exists() and old!=out;session=json.loads((old/'session.json').read_text(encoding='utf8'));stage=Path(session['stage']).resolve(strict=True);assert sha(stage)==session['stage_sha256'] and session['mode']=='PathTracing' and session['keep_hdr'] and session['project_worker_sha256']==sha(P/'film_worker/worker.py');width,height=session['resolution'];closure=fingerprint(stage);assert session.get('dependency_closure')==closure,'missing or changed original USD/asset dependency closure; do not recover across different builds'
 guard=old.with_name(old.name+'-guard');status=json.loads((guard/'status.json').read_text(encoding='utf8'))
 if status.get('state')=='running':
  assert absent(status['controller_pid']) and all(absent(w['pid'])for w in status['workers']),'old renderer status still live/uncertain; stop and do not recover'
 elif status.get('state') not in ('stopped','complete'):raise RuntimeError('Unknown guard state')
 rows=read_rows(old,session);frames=sorted(rows);assert frames==list(range(session['first'],max(frames)+1)),'only contiguous durable prefix; inspect missing receipts separately';assert len(set(q['png_sha256']for q in rows.values()))==len(frames)and len(set(q['hdr_sha256']for q in rows.values()))==len(frames)
 for f in frames:
  q=rows[f];h=old/f'F{f:04d}.npy';p=old/f'F{f:04d}.png';assert sha(h)==q['hdr_file_sha256']and sha(p)==q['png_sha256'];v=np.load(h,allow_pickle=False);assert v.shape[:2]==(height,width)and str(v.dtype)==q['hdr_dtype']and np.isfinite(v).all()and hashlib.sha256(v.tobytes()).hexdigest()==q['hdr_sha256'];im=Image.open(p);assert im.size==(width,height);im.verify()
 out.mkdir(parents=True)
 for f in frames:
  for ext in ('png','npy'):
   p=old/f'F{f:04d}.{ext}';dest=out/p.name
   try:os.link(p,dest)
   except OSError:shutil.copyfile(p,dest)
   assert sha(dest)==(rows[f]['png_sha256']if ext=='png'else rows[f]['hdr_file_sha256'])
 with (out/'frames.jsonl').open('x',encoding='utf8')as stream:
  for f in frames:stream.write(json.dumps(rows[f])+'\n')
 shutil.copyfile(old/'session.json',out/'origin-session.json');shutil.copyfile(guard/'status.json',out/'origin-guard-status.json');rec={'state':'recovered-verified-frame-receipts','stage_sha':session['stage_sha256'],'dependency_closure':closure,'all_verified_source_frames':[frames[0],frames[-1]],'next_source_frame':frames[-1]+1,'frame_receipt_sha256':sha(out/'frames.jsonl'),'no_source_rerender':True,'original_guard_state':status['state'],'source_worker_sha256':session['project_worker_sha256']};(out/'recovery-receipt.json').write_text(json.dumps(rec,indent=2));print(json.dumps(rec))
if __name__=='__main__':main()
