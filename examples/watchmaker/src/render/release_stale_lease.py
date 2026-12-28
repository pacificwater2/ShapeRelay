"""Explicitly preserve/release a stale lease only when the matching original guard and worker are gone.
Never kills a process. Never deletes outputs. Fails closed on unknown identity or occupied lock.
"""
from pathlib import Path
import argparse,json,msvcrt,os,datetime
from resume_checkpoint import absent

def main():
 p=argparse.ArgumentParser();p.add_argument('--guard-dir',type=Path,required=True);p.add_argument('--lease-dir',type=Path,default=Path.home()/'.shaperelay-render-lease');a=p.parse_args();g=a.guard_dir.resolve(strict=True);home=a.lease_dir.resolve(strict=True);act=home/'active.json';status=json.loads((g/'status.json').read_text(encoding='utf8'));assert status['state']=='running' and status['job']=='ShapeRelay-Watchmaker';old=json.loads(act.read_text(encoding='utf8'));assert old['job']==status['job'] and old['controller_pid']==status['controller_pid'] and old['workers']==status['workers'];pids=[old['controller_pid']]+[w['pid']for w in old['workers']];assert all(absent(pid)for pid in pids),'live/unknown process; do not release'
 with (home/'one-gpu.lock').open('r+b')as lock:
  lock.seek(0);msvcrt.locking(lock.fileno(),msvcrt.LK_NBLCK,1);assert all(absent(pid)for pid in pids) and json.loads(act.read_text(encoding='utf8'))==old
  dest=g/('owner-lease-interrupted-'+datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%SZ')+'.json');assert not dest.exists();os.replace(act,dest);print('Preserved stale lease:',dest.name)
if __name__=='__main__':main()