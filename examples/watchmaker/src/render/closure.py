"""Fingerprint the *actual* resolved USD and asset dependency closure, not just the root layer."""
from pathlib import Path
import hashlib,json
from pxr import Sdf,UsdUtils

def sha_file(path):
 h=hashlib.sha256()
 with Path(path).open('rb')as f:
  for b in iter(lambda:f.read(1024**2),b''):h.update(b)
 return h.hexdigest()

def fingerprint(stage):
 s=Path(stage).resolve(strict=True);root=s.parent.parent
 layers,assets,unresolved=UsdUtils.ComputeAllDependencies(Sdf.AssetPath(s.as_posix()))
 assert not unresolved,('unresolved stage dependencies',unresolved)
 files={s}
 for item in list(layers)+list(assets):
  f=Path(item.realPath if isinstance(item,Sdf.Layer) else str(item)).resolve(strict=True);assert f.is_file() and f.is_relative_to(root),('external/missing dependency',str(f));files.add(f)
 entries=[{'path':f.relative_to(root).as_posix(),'bytes':f.stat().st_size,'sha256':sha_file(f)}for f in files]
 entries.sort(key=lambda x:x['path']);encoded=json.dumps(entries,sort_keys=True,separators=(',',':')).encode('utf8')
 return {'closure_sha256':hashlib.sha256(encoded).hexdigest(),'files':entries}
