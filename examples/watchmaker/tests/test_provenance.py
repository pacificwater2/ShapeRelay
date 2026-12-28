"""CPU-only provenance regressions; synthetic USD metadata/LUT for policy tests, never a render."""
from pathlib import Path
import sys,argparse,hashlib,json
import numpy as np
P=Path(__file__).resolve().parents[1];sys.path.insert(0,str(P/'src/render'))
from closure import fingerprint
from finish_watchmaker import grade_identity,verify_grade_reuse

def rejects(fn):
 try:fn()
 except (AssertionError,KeyError):return True
 raise AssertionError('unsafe change was accepted')

def main():
 a=argparse.ArgumentParser();a.add_argument('--scratch',type=Path,required=True);x=a.parse_args();root=x.scratch.resolve();assert not root.exists();(root/'build').mkdir(parents=True);(root/'assets').mkdir();layer=root/'build/child.usda';stage=root/'build/root.usda';asset=root/'assets/test.bin';asset.write_bytes(b'test-only asset bytes')
 layer.write_text('#usda 1.0\ndef Xform "A" { custom int version = 1\n custom asset texture = @../assets/test.bin@\n}\n');stage.write_text('#usda 1.0\n( subLayers = [@child.usda@] )\n');h=hashlib.sha256(stage.read_bytes()).hexdigest();c=fingerprint(stage);assert len(c['files'])==3
 layer.write_text(layer.read_text().replace('version = 1','version = 2'));assert hashlib.sha256(stage.read_bytes()).hexdigest()==h and fingerprint(stage)!=c
 layer.write_text(layer.read_text().replace('version = 2','version = 1'));assert fingerprint(stage)==c;asset.write_bytes(b'changed test-only asset bytes');assert fingerprint(stage)!=c and hashlib.sha256(stage.read_bytes()).hexdigest()==h
 lut=root/'assets/test-lut.npy';np.save(lut,np.zeros((97,97,97,3),dtype=np.float32));lh=hashlib.sha256(lut.read_bytes()).hexdigest();cfg='a'*64;rc=lut.with_suffix('.receipt.json');rc.write_text(json.dumps({'lut_sha256':lh,'config_sha256':cfg}));_,l,cfg_hash=grade_identity(lut,False);assert l==lh and cfg_hash==cfg;old={'stage_sha':h,'dependency_closure':c,'grade':'test','grade_lut_sha256':l,'grade_config_sha256':cfg};verify_grade_reuse(old,h,c,'test',l,cfg);assert rejects(lambda:verify_grade_reuse(old,h,fingerprint(stage),'test',l,cfg));assert rejects(lambda:verify_grade_reuse(old,h,c,'test','b'*64,cfg));assert rejects(lambda:verify_grade_reuse(old,h,c,'test',l,'c'*64));assert rejects(lambda:verify_grade_reuse({'stage_sha':h,'grade':'test'},h,c,'test',l,cfg));np.save(lut,np.ones((97,97,97,3),dtype=np.float32));assert rejects(lambda:grade_identity(lut,False));print('PASS: root unchanged but sublayer/asset drift changes closure; LUT/config/old-receipt mismatches rejected; synthetic metadata/lut only, no GPU')
if __name__=='__main__':main()
