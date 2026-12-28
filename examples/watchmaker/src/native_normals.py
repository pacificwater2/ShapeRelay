"""Original shape smoothing semantics on native USD face corners, no DCC runtime.
Blender Part.finish used shade_smooth + edge sharp-from-angle except explicitly
listed special meshes; preserve source face flags for those. Angle-weighted
connected-corner normals; vertex fan partitions across sharp edges/flat faces.
"""
import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
def mesh_face_normals(points_m, counts, inds):
    p=np.asarray(points_m,dtype=np.float64)
    c=np.asarray(counts,np.int64); i=np.asarray(inds,np.int64)
    starts=np.r_[0,np.cumsum(c)[:-1]]
    ends=np.cumsum(c)-1
    nxt=np.arange(len(i))+1;nxt[ends]=starts
    cr=np.cross(p[i],p[i[nxt]])
    n=np.add.reduceat(cr, starts, axis=0)
    lens=np.linalg.norm(n,axis=1)
    good=lens>1e-20
    n[good]/=lens[good,None]
    n[~good]=[0,0,1]
    return n,nxt,starts,ends
def normals(points_m, counts, inds, smooth_faces, crease_angle=None):
    p=np.asarray(points_m,dtype=np.float64)
    c=np.asarray(counts,np.int64);i=np.asarray(inds,np.int64);s=np.asarray(smooth_faces,np.bool_)
    n,nxt,starts,ends=mesh_face_normals(p,c,i)
    fi=np.repeat(np.arange(len(c)),c); N=len(i)
    if not np.any(s):return n[fi].astype(np.float32)
    prev=np.arange(N)-1;prev[starts]=ends
    # Edge occurrence index, pair exact manifold edges only.
    a=i;b=i[nxt];mi=np.minimum(a,b);ma=np.maximum(a,b)
    order=np.lexsort((ma,mi));same=(mi[order[:-1]]==mi[order[1:]])&(ma[order[:-1]]==ma[order[1:]])
    singlepair=same.copy()
    singlepair[1:] &= ~same[:-1];singlepair[:-1] &= ~same[1:]
    e0=order[:-1][singlepair];e1=order[1:][singlepair]
    ok=s[fi[e0]]&s[fi[e1]]&(mi[e0]!=ma[e0])
    if crease_angle is not None:
        ok &= np.einsum('ij,ij->i',n[fi[e0]],n[fi[e1]])>=np.cos(crease_angle)-1e-9
    e0=e0[ok];e1=e1[ok]
    m0=np.where(i[e0]==i[e1],e1,nxt[e1])
    m1=np.where(i[nxt[e0]]==i[e1],e1,nxt[e1])
    row=np.r_[e0,nxt[e0]];col=np.r_[m0,m1]
    graph=coo_matrix((np.ones(len(row),np.int8),(row,col)),shape=(N,N)).tocsr()
    groups,lab=connected_components(graph,directed=False)
    u=p[i[prev]]-p[i];v=p[i[nxt]]-p[i]
    un=np.linalg.norm(u,axis=1);vn=np.linalg.norm(v,axis=1)
    w=np.arccos(np.clip(np.einsum('ij,ij->i',u,v)/np.maximum(un*vn,1e-32),-1,1))
    w=np.maximum(w,1e-7)
    accum=np.zeros((groups,3),np.float64)
    for k in range(3):np.add.at(accum[:,k],lab,n[fi,k]*w)
    length=np.linalg.norm(accum,axis=1);good=length>1e-15
    accum[good]/=length[good,None]
    out=accum[lab]
    bad=~good[lab];out[bad]=n[fi[bad]]
    assert np.isfinite(out).all()
    return out.astype(np.float32)
