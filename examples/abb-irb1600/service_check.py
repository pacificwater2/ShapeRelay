"""Check the meshes assembled at zero spread. Detect crossing surfaces, not bearing tolerances."""
from motion import *
import struct,json,itertools
from collections import Counter
out=D/'service'
def read_meshes(j,attributes=False):
    raw=(out/(f'J{j}.glb' if isinstance(j,int) else j+'.glb')).read_bytes()
    n=struct.unpack_from('<I',raw,12)[0]
    scene=json.loads(raw[20:20+n]);data=raw[28+n:]
    def take(index):
        a=scene['accessors'][index];v=scene['bufferViews'][a['bufferView']]
        return np.frombuffer(data,dtype={5126:'f4',5123:'u2',5125:'u4'}[a['componentType']],
            offset=v.get('byteOffset',0)+a.get('byteOffset',0),count=a['count']*(3 if a['type']=='VEC3' else 1))
    for node in scene['nodes']:
        a=scene['meshes'][node['mesh']]['primitives'][0]
        rot=quat(np.array(node.get('rotation',[0.,0.,0.,1.])))
        scale=np.array(node.get('scale',[1.,1.,1.]))
        v=(take(a['attributes']['POSITION']).reshape(-1,3)*scale)@rot.T+node.get('translation',[0.,0.,0.])
        assert np.allclose(np.ptp(v@C*1000,axis=0),node['extras']['sculta']['size'],atol=.002),node['name']
        idx=take(a['indices']).reshape(-1,3)
        if attributes:
            normals=(take(a['attributes']['NORMAL']).reshape(-1,3)/scale)@rot.T
            normals/=np.maximum(1e-15,np.linalg.norm(normals,axis=1,keepdims=True))
            yield node['name'],v,normals,idx,scene['materials'][a['material']]
        else:yield node['name'],(v@C*1000)[idx]
def check(j,items):
    from collision import tree,fcl
    rows={k:t for k,t in read_meshes(j)}
    models={k:tree(v) for k,v in rows.items()}
    req=fcl.CollisionRequest(num_max_contacts=1)
    hits=[]
    for i,k in itertools.combinations(rows,2):
        a,b=items[i],items[k]
        if min(np.minimum(a['max'],b['max'])-np.maximum(a['min'],b['min']))<.001:continue
        if fcl.collide(models[i],models[k],req,fcl.CollisionResult()):
            hits.append((a['title'].split(' ')[0],b['title'].split(' ')[0]))
    print(j,sum(map(len,rows.values())),len(hits),dict(Counter(hits)),flush=True)
    return hits
if __name__=='__main__':
    items={d['id']:d for d in json.loads((out/'items.json').read_text(encoding='utf8'))}
    for j in range(1,7):
        if check(j,items):raise RuntimeError(f'J{j} surface intersections')
