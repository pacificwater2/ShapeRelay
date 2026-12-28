"""Bake source AgX Medium High Contrast into a portable scene-linear log LUT.
Uses standalone OpenColorIO (no Blender runtime). Do not execute during render.
"""
import argparse,hashlib,json
from pathlib import Path
import numpy as np
import PyOpenColorIO as ocio
P=Path(__file__).resolve().parent.parent
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def make(config,out,n=97):
    c=ocio.Config.CreateFromFile(str(config))
    d=ocio.DisplayViewTransform();d.setSrc('Linear Rec.709');d.setDisplay('sRGB');d.setView('AgX')
    l=ocio.LegacyViewingPipeline();l.setDisplayViewTransform(d);l.setLooksOverride('AgX - Medium High Contrast');l.setLooksOverrideEnabled(True)
    proc=l.getProcessor(c).getDefaultCPUProcessor()
    stops=np.linspace(-16.,14.,n,dtype=np.float32);rgb=2**stops
    # Storage axis order R,G,B; actual transform input is scene-linear Rec709.
    inp=np.stack(np.meshgrid(rgb,rgb,rgb,indexing='ij'),axis=-1).astype(np.float32)
    proc.applyRGB(inp.reshape(-1,3))
    np.save(out,inp.astype(np.float32))
    rng=np.random.default_rng(1964)
    samples=(2**rng.uniform(-12,9,(4000,3))).astype(np.float32);ref=samples.copy();proc.applyRGB(ref)
    from grade_watchmaker import apply_log_lut
    got=apply_log_lut(samples,inp);abs_err=abs(got-ref)
    info={'table_shape':list(inp.shape),'input_log2_range':[-16.,14.],'input':'Linear Rec.709','display':'sRGB','view':'AgX','look':'AgX - Medium High Contrast','ocio_version':ocio.__version__,'config_sha256':sha(config),'lut_sha256':sha(out),'test_random_rgb_n':len(samples),'max_abs_channel_error':float(abs_err.max()),'mean_abs_error':float(abs_err.mean()),'p99_abs_error':float(np.percentile(abs_err,99)),'source_config':'User-supplied licensed OCIO config; derived portable transform, not bundled with ShapeRelay','attribution':'AgX by Troy Sobotka; Blender AgX implementation maintained by EaryChow. Standalone numerical OCIO processing, no Blender execution. Source exact Blender installation revision not asserted.'}
    out.with_suffix('.receipt.json').write_text(json.dumps(info,indent=2)+'\n');print(json.dumps(info,indent=2))
if __name__=='__main__':
    a=argparse.ArgumentParser();a.add_argument('--config',type=Path,required=True,help='Path to a legitimately obtained OCIO config. No Blender runtime is executed');a.add_argument('--output',type=Path,default=P/'assets/color/S3_AgX-MediumHigh-log97.npy');ns=a.parse_args();assert not ns.output.exists();ns.output.parent.mkdir(parents=True,exist_ok=True);make(ns.config,ns.output)
