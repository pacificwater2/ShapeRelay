"""One reproducible film finish for actual native HDR pixel arrays (no Blender).
No histogram matching, reference image, interpolation of video frames or fake geometry.
The OpenColorIO baked AgX look is the authoritative color transform.
"""
import argparse,json
from pathlib import Path
import numpy as np
from PIL import Image,ImageFilter
P=Path(__file__).resolve().parent.parent
def apply_log_lut(rgb,lut):
    """Log-domain trilinear LUT, bounded memory, 3 linear interpolations."""
    x=np.asarray(rgb,np.float32);shape=x.shape;flat=x.reshape(-1,3);out=np.empty_like(flat);n=lut.shape[0]
    for start in range(0,len(flat),131072):
        e=flat[start:start+131072]
        q=np.clip((np.log2(np.maximum(e,2**-16))+16)/30*(n-1),0,n-1)
        lo=np.minimum(np.floor(q).astype(np.int32),n-2);f=q-lo
        i,j,k=lo.T;u,v,w=f.T
        d0=lut[i,j,k]*(1-w[:,None])+lut[i,j,k+1]*w[:,None]
        d1=lut[i,j+1,k]*(1-w[:,None])+lut[i,j+1,k+1]*w[:,None]
        d2=lut[i+1,j,k]*(1-w[:,None])+lut[i+1,j,k+1]*w[:,None]
        d3=lut[i+1,j+1,k]*(1-w[:,None])+lut[i+1,j+1,k+1]*w[:,None]
        out[start:start+len(e)]=(d0*(1-v[:,None])+d1*v[:,None])*(1-u[:,None])+(d2*(1-v[:,None])+d3*v[:,None])*u[:,None]
    return out.reshape(shape)
def blur_float(x,radius):
    # Pillow's 16/32f Gaussian blur support differs; use a separable
    # source-relative NumPy kernel (bounded halo, not full-frame FFT).
    r=max(1,int(radius*3));k=np.exp(-.5*(np.arange(-r,r+1)/max(radius,.1))**2).astype(np.float32);k/=k.sum()
    h,w=x.shape
    a=np.pad(x,((0,0),(r,r)),mode='edge')
    q=np.zeros((h,w),np.float32)
    for j,v in enumerate(k):q+=v*a[:,j:j+w]
    a=np.pad(q,((r,r),(0,0)),mode='edge');z=np.zeros((h,w),np.float32)
    for j,v in enumerate(k):z+=v*a[j:j+h,:]
    return z
def finish(hdr,lut,frame=60,extras=True,extra_exposure=0.):
    a=np.asarray(hdr,np.float32)
    if a.ndim!=3 or a.shape[2] not in (3,4):raise ValueError('Need native HxWx3/4 linear HDR')
    if not np.isfinite(a).all():raise ValueError('Nonfinite native HDR')
    a=np.maximum(a[:,:,:3],0).copy();h,w,_=a.shape
    if extras:
        # Source halo threshold 1.60/tint and intensity carried. Native
        # Gaussian glow profile approximate rather than claim Blender Glare parity.
        Y=a@np.array([.2126,.7152,.0722],np.float32)
        glow=blur_float(np.maximum(Y-1.6,0),max(1.,h/1080*4.5))
        a+=.049*glow[...,None]*np.array([1.,.8,.63],np.float32)
        # Source lens vignette (.28) treated as radial stop falloff; interpolation
        # of full source compositor's ellipse mask not asserted.
        x=(np.arange(w,dtype=np.float32)+.5)/w*2-1;y=(np.arange(h,dtype=np.float32)+.5)/h*2-1
        vignette=1-.28*np.minimum((x[None,:]**2+y[:,None]**2)/2,1.)**1.5
        a*=vignette[...,None]
    a=(a+np.array([.0057,.0088,.0133],np.float32))*2**(-.95+extra_exposure)
    c=np.clip(apply_log_lut(a,lut),0,1)
    if extras:
        # Deterministic restrained film grain, varying with actual frame; not
        # original Blender noise implementation. Chroma ratio .22 preserved.
        rng=np.random.default_rng(1964+int(frame));m=rng.standard_normal((h,w)).astype(np.float32)
        m=blur_float(m,.54);m/=max(.001,float(m.std()))
        n=rng.standard_normal((h,w,3)).astype(np.float32)
        c=np.clip(c+(.025*.22)*(m[:,:,None]*.78+n*.22)*np.sqrt(np.maximum(c*(1-c),.005)),0,1)
    return c
def main():
    ap=argparse.ArgumentParser();ap.add_argument('hdr',type=Path);ap.add_argument('output',type=Path);ap.add_argument('--lut',type=Path,default=P/'assets/color/S3_AgX-MediumHigh-log97.npy');ap.add_argument('--frame',type=int,default=60);ap.add_argument('--no-extras',action='store_true');ap.add_argument('--extra-exposure',type=float,default=0.);a=ap.parse_args()
    v=np.load(a.hdr,allow_pickle=False);lut=np.load(a.lut,allow_pickle=False)
    c=finish(v,lut,a.frame,not a.no_extras,a.extra_exposure);a.output.parent.mkdir(parents=True,exist_ok=True)
    Image.fromarray(np.round(c*255).astype(np.uint8),'RGB').save(a.output)
    print(json.dumps({'input':str(a.hdr),'output':str(a.output),'shape':list(v.shape),'linear_scene_min':float(v[:,:,:3].min()),'linear_scene_max':float(v[:,:,:3].max()),'source_exposure_stops':-.95,'additional_exposure_stops':a.extra_exposure,'toe':[.0057,.0088,.0133],'source_view':'AgX - Medium High Contrast','extras':not a.no_extras,'display_luminance_p05_p50_p95':np.percentile(c@[.2126,.7152,.0722],[5,50,95]).tolist()}))
if __name__=='__main__':main()
