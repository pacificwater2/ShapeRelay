"""Bounded cooperative GPU lease (per-user by default) for new Watchmaker project. Own-process job object only; all renderer writes local scratch. No old assets, no source installation changes."""
import argparse,ctypes,ctypes.wintypes as w,datetime,json,msvcrt,os,shutil,subprocess,sys,time
from pathlib import Path
P=Path(__file__).resolve().parent;EXAMPLE=P.parents[1];REPO=EXAMPLE.parents[1]
class Mem(ctypes.Structure):
 _fields_=[('length',w.DWORD),('load',w.DWORD),('total',ctypes.c_ulonglong),('avail',ctypes.c_ulonglong),('total_pf',ctypes.c_ulonglong),('avail_pf',ctypes.c_ulonglong),('total_v',ctypes.c_ulonglong),('avail_v',ctypes.c_ulonglong),('avail_ex',ctypes.c_ulonglong)]
class Basic(ctypes.Structure):
 _fields_=[('PerProcessUserTimeLimit',ctypes.c_longlong),('PerJobUserTimeLimit',ctypes.c_longlong),('LimitFlags',w.DWORD),('MinimumWorkingSetSize',ctypes.c_size_t),('MaximumWorkingSetSize',ctypes.c_size_t),('ActiveProcessLimit',w.DWORD),('Affinity',ctypes.c_size_t),('PriorityClass',w.DWORD),('SchedulingClass',w.DWORD)]
class IO(ctypes.Structure):_fields_=[(n,ctypes.c_ulonglong) for n in ['ReadOperationCount','WriteOperationCount','OtherOperationCount','ReadTransferCount','WriteTransferCount','OtherTransferCount']]
class Ext(ctypes.Structure):_fields_=[('BasicLimitInformation',Basic),('IoInfo',IO),('ProcessMemoryLimit',ctypes.c_size_t),('JobMemoryLimit',ctypes.c_size_t),('PeakProcessMemoryUsed',ctypes.c_size_t),('PeakJobMemoryUsed',ctypes.c_size_t)]
k=ctypes.WinDLL('kernel32',use_last_error=True);k.CreateJobObjectW.argtypes=[ctypes.c_void_p,w.LPCWSTR];k.CreateJobObjectW.restype=w.HANDLE;k.SetInformationJobObject.argtypes=[w.HANDLE,ctypes.c_int,ctypes.c_void_p,w.DWORD];k.SetInformationJobObject.restype=w.BOOL;k.AssignProcessToJobObject.argtypes=[w.HANDLE,w.HANDLE];k.AssignProcessToJobObject.restype=w.BOOL;k.CloseHandle.argtypes=[w.HANDLE];k.CloseHandle.restype=w.BOOL
def job(proc):
 h=k.CreateJobObjectW(None,None);assert h;i=Ext();i.BasicLimitInformation.LimitFlags=0x2000
 if not k.SetInformationJobObject(h,9,ctypes.byref(i),ctypes.sizeof(i)) or not k.AssignProcessToJobObject(h,w.HANDLE(int(proc._handle))): k.CloseHandle(h);proc.kill();proc.wait();raise ctypes.WinError(ctypes.get_last_error())
 return h
def sample(t,workspace,gpu):
 a=subprocess.check_output(['nvidia-smi','--id='+gpu,'--query-gpu=memory.used,utilization.gpu,temperature.gpu,power.draw,pstate,memory.total','--format=csv,noheader,nounits'],text=True,timeout=6,creationflags=subprocess.CREATE_NO_WINDOW).strip().splitlines()[0].split(',');m=Mem();m.length=ctypes.sizeof(m);assert k.GlobalMemoryStatusEx(ctypes.byref(m));return {'t_s':time.monotonic()-t,'memory_mib':int(a[0]),'gpu_util_pct':int(a[1]),'temp_c':int(a[2]),'power_w':a[3].strip(),'pstate':a[4].strip(),'ram_free_gib':m.avail/1024**3,'disk_free_gib':shutil.disk_usage(workspace).free/1024**3,'gpu_total_mib':int(a[5])}
def atomic(path,doc):
 tmp=path.with_name(path.name+'.'+str(os.getpid())+'.tmp');tmp.write_text(json.dumps(doc,indent=2));os.replace(tmp,path)
def main():
 ap=argparse.ArgumentParser();ap.add_argument('--stage',type=Path,required=True);ap.add_argument('--out',type=Path,required=True);ap.add_argument('--first',type=int,required=True);ap.add_argument('--last',type=int,required=True);ap.add_argument('--chunk',type=int,default=24);ap.add_argument('--limit',type=float,required=True);ap.add_argument('--mode',choices=['PathTracing'],default='PathTracing');ap.add_argument('--workspace',type=Path,default=EXAMPLE);ap.add_argument('--shaperelay',type=Path,default=REPO);ap.add_argument('--gpu',default='0',help='nvidia-smi physical index or GPU UUID; exactly one GPU is exposed to worker');ap.add_argument('--lease-dir',type=Path,default=Path.home()/'.shaperelay-render-lease');ap.add_argument('--max-vram-mib',type=int,default=21504);x=ap.parse_args();workspace=x.workspace.resolve(strict=True);home=x.lease_dir.resolve();home.mkdir(parents=True,exist_ok=True);st=x.stage.resolve(strict=True);out=x.out.resolve();assert st.is_relative_to(workspace) and out.is_relative_to(workspace) and not out.exists() and 1<=x.first<=x.last<=120 and 1<=x.chunk<=24 and 10<=x.limit<=7200
 g=out.with_name(out.name+'-guard');g.mkdir(exist_ok=False,parents=True);act=home/'active.json';t=time.monotonic();rows=[];proc=h=mark=why=None
 with (home/'one-gpu.lock').open('a+b')as lock:
  lock.seek(0,2)
  if lock.tell()==0:lock.write(b'0');lock.flush()
  lock.seek(0);msvcrt.locking(lock.fileno(),msvcrt.LK_NBLCK,1);assert not act.exists(),'another GPU lease exists'
  initial=sample(t,workspace,x.gpu);assert initial['memory_mib']<3500 and initial['gpu_util_pct']<35 and initial['temp_c']<48 and initial['ram_free_gib']>48 and initial['disk_free_gib']>30,initial
  max_vram=min(x.max_vram_mib,initial['gpu_total_mib']-2048);assert max_vram>3500
  try:
   with (g/'console.log').open('xb')as log,(g/'resources.ndjson').open('x')as tel:
    cmd=[sys.executable,'-B',str(P/'watchmaker_film.py'),'--shaperelay',str(x.shaperelay.resolve(strict=True)),'--stage',str(st),'--out',str(out),'--first',str(x.first),'--last',str(x.last),'--chunk',str(x.chunk),'--mode',x.mode];env=dict(os.environ, CUDA_VISIBLE_DEVICES=x.gpu);proc=subprocess.Popen(cmd,cwd=workspace,env=env,stdout=log,stderr=subprocess.STDOUT,creationflags=subprocess.CREATE_NO_WINDOW|subprocess.BELOW_NORMAL_PRIORITY_CLASS);h=job(proc);mark={'job':'ShapeRelay-Watchmaker','controller_pid':os.getpid(),'workers':[{'pid':proc.pid,'state':'running'}],'utc':datetime.datetime.now(datetime.timezone.utc).isoformat()};atomic(act,mark);atomic(g/'status.json',{'state':'running',**mark,'command':cmd,'initial_gpu':initial})
    while proc.poll()is None:
     a=sample(t,workspace,x.gpu);rows.append(a);tel.write(json.dumps(a)+'\n');tel.flush()
     if a['t_s']>x.limit or a['memory_mib']>max_vram or a['temp_c']>82 or a['ram_free_gib']<32 or a['disk_free_gib']<10 or (workspace/'STOP').exists():why='resource/time/operator guard';break
     time.sleep(1.5)
    if why:
     if out.exists():(out/'STOP_AFTER_CURRENT_FRAME').touch()
     try:proc.wait(timeout=15)
     except subprocess.TimeoutExpired:k.CloseHandle(h);h=None;proc.wait(timeout=25)
  finally:
   if h:k.CloseHandle(h)
   if proc and proc.poll()is None:proc.wait(timeout=30)
   if mark and act.exists() and json.loads(act.read_text()).get('controller_pid')==os.getpid():os.replace(act,g/'owner-lease-final.json')
   rec={'state':'complete' if proc and proc.returncode==0 and why is None else 'stopped','mode':x.mode,'guard':why,'elapsed_s':time.monotonic()-t,'exit_code':None if not proc else proc.returncode,'peak_vram_mib':max((a['memory_mib']for a in rows),default=None),'peak_temp_c':max((a['temp_c']for a in rows),default=None),'min_ram_gib':min((a['ram_free_gib']for a in rows),default=None),'min_disk_gib':min((a['disk_free_gib']for a in rows),default=None),'initial_gpu':initial};atomic(g/'status.json',rec);print(json.dumps(rec),flush=True)
 assert rec['state']=='complete',rec
if __name__=='__main__':main()
