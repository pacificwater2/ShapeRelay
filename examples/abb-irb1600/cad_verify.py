"""Re-read each independent STEP export and compare to the original OCC solids."""
from cad_import import *
data=json.loads((CAD/'bodies.json').read_text('utf8'))
assert len(data)==24
with np.load(CAD/'bodies.npz') as mesh:
    for d in data:
        key=d['id']
        body=read(CAD/'solids'/(key+'.step'))
        solids=list(items(body,TopAbs_SOLID))
        assert len(solids)==1 and BRepCheck_Analyzer(solids[0]).IsValid(),key
        b=bbox(body)
        err=np.max(abs((b[1]-b[0])-d['size']))
        ve=abs(volume(body)-d['volume_mm3'])
        print(key,'extent error mm',round(err,8),'volume delta mm3',round(ve,6),flush=True)
        assert err<.001 and ve<max(.001,1.e-6*d['volume_mm3'])
        p=mesh[key+'v'];idx=mesh[key+'t']
        assert len(idx)==d['triangles'] and len(p)==len(mesh[key+'n'])
        assert np.isfinite(p).all() and np.isfinite(mesh[key+'n']).all()
        assert idx.min()>=0 and idx.max()<len(p)
        assert np.max(abs(np.ptp(p,axis=0)-d['size']))<.1,key
print('PASS 24 STEP solids / 24 meshes')
