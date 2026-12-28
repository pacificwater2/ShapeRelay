"""Prepare only exact external source inputs; never vendor upstream code/media in ShapeRelay."""
from pathlib import Path
import argparse,hashlib,json,shutil,subprocess
P=Path(__file__).resolve().parent
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 a=argparse.ArgumentParser();a.add_argument('--source',type=Path,required=True,help='Checkout of the pinned upstream Watchmaker branch, or exact source snapshot');x=a.parse_args();root=x.source.resolve(strict=True);m=json.loads((P/'upstream-manifest.json').read_text());out=P/'upstream'
 if (root/'.git').exists():assert subprocess.check_output(['git','-C',str(root),'rev-parse','HEAD'],text=True).strip()==m['revision'],'wrong upstream commit'
 for q in m['files']:
  s=(root/q['path']).resolve(strict=True);d=(out/q['path']).resolve();assert s.is_relative_to(root) and d.is_relative_to(out.resolve()) and s.is_file();assert s.stat().st_size==q['bytes'] and sha(s)==q['sha256'],('source mismatch',q['path']);d.parent.mkdir(parents=True,exist_ok=True)
  if d.exists():assert sha(d)==q['sha256'],('existing local file differs',q['path'])
  else:shutil.copyfile(s,d);assert sha(d)==q['sha256']
 print(json.dumps({'revision':m['revision'],'verified_files':len(m['files']),'status':'PASS; external source stays ignored by git'}))
if __name__=='__main__':main()
