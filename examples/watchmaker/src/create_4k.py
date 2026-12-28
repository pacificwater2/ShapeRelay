"""Compose a thin native 4K RenderProduct override above the unmodified base stage."""
from pathlib import Path
import argparse,hashlib,json
from pxr import Usd,Gf
P=Path(__file__).resolve().parents[1]
def main():
 ap=argparse.ArgumentParser();ap.add_argument('--base',type=Path,default=P/'build/watchmaker-s3.usda');ap.add_argument('--out',type=Path,default=P/'build/watchmaker-s3-4k.usda');a=ap.parse_args();base=a.base.resolve(strict=True);out=a.out.resolve();assert base.parent==out.parent and not out.exists()
 s=Usd.Stage.Open(str(base));prod=s.GetPrimAtPath('/Watchmaker/Render/Product');assert prod.GetAttribute('resolution').Get()==Gf.Vec2i(1920,1080) and s.GetStartTimeCode()==1 and s.GetEndTimeCode()==120 and s.GetTimeCodesPerSecond()==24
 v=base.read_text();start=v.index('    subLayers = [');end=v.index('    ]',start)+len('    ]');v=v[:start]+f'    subLayers = [\n        @{base.name}@\n    ]'+v[end:];v=v.replace('1080p24','2160p24');v+='\nover "Watchmaker"\n{\n    over "Render"\n    {\n        over "Product"\n        {\n            uniform int2 resolution = (3840, 2160)\n        }\n    }\n}\n';out.write_text(v,encoding='utf8',newline='\n')
 t=Usd.Stage.Open(str(out));assert t.GetPrimAtPath('/Watchmaker/Render/Product').GetAttribute('resolution').Get()==Gf.Vec2i(3840,2160);assert [(str(p.GetPath()),p.GetTypeName())for p in s.Traverse()]==[(str(p.GetPath()),p.GetTypeName())for p in t.Traverse()]
 for path in ('/Watchmaker/Render/Settings','/Watchmaker/Cameras/S3'):
  for x in s.GetPrimAtPath(path).GetAttributes():
   y=t.GetPrimAtPath(path).GetAttribute(x.GetName());assert x.Get()==y.Get() and x.GetTimeSamples()==y.GetTimeSamples()
   for f in (1,60,120):assert x.Get(f)==y.Get(f)
 print(json.dumps({'base_sha256':hashlib.sha256(base.read_bytes()).hexdigest(),'override_sha256':hashlib.sha256(out.read_bytes()).hexdigest(),'resolution':[3840,2160],'source_frames':[1,120],'fps':24,'unchanged_camera_settings':True,'prim_count':len(list(t.Traverse()))}))
if __name__=='__main__':main()
