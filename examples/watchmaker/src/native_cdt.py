# Source adaptation: NVIDIA Research Nanolize Watchmaker (pinned revision in upstream-manifest.json), Apache-2.0.
# Modified for independent ShapeRelay/OpenUSD native modeling; see NOTICE.md and UPSTREAM-LICENSE.txt.
"""Constrained Delaunay port of upstream Part.sink/incise.
Source angles, kerfs, loop geometry, drill walls and material intent retained.
GEOS planar arrangement/triangulation replaces mathutils.geometry; mesh
triangulation ordering may differ from Blender, not claimed byte identical.
"""
import math
import numpy as np
import shapely as S
from shapely.geometry import Polygon,LineString,Point
from shapely.strtree import STRtree
from collections import defaultdict
from time import perf_counter
GRID=1e-8
def poly_valid(points):
    p=Polygon(points)
    return p if p.is_valid else S.make_valid(p)
def polys(g):
    if g.geom_type=='Polygon':
        if g.area>1e-16:yield g
    elif hasattr(g,'geoms'):
        for a in g.geoms:yield from polys(a)
def section(part,engraving,arc,tau):
    z=part.top_z
    outer=poly_valid(part.cap_points)
    holes=[poly_valid(arc(p,r,0,tau,64)[:-1]) for p,r in part.bores]
    land=outer.difference(S.union_all(holes,grid_size=GRID),grid_size=GRID) if holes else outer
    land=S.set_precision(land,GRID)
    if land.is_empty:raise RuntimeError('empty cap land '+part.name)
    mat=list(part.mats)[part.mi[part.plateface]]
    for buf in (part.f,part.sm,part.mi):buf.pop(part.plateface)
    strokes=[];depth=[];kinds=[]
    if engraving:
        for idx,f in enumerate(engraving.f):
            m=list(engraving.mats)[engraving.mi[idx]]
            for corners in ((f[0],f[1],f[2]),(f[2],f[3],f[0])):
                a,b,c=[engraving.v[i] for i in corners]
                dx,dy=b[0]-a[0],b[1]-a[1];ex,ey=c[0]-a[0],c[1]-a[1]
                area=dx*ey-dy*ex
                if abs(area)<.000001:continue
                x1=((b[2]-a[2])*ey-(c[2]-a[2])*dy)/area
                y1=((c[2]-a[2])*dx-(b[2]-a[2])*ex)/area
                pg=Polygon([p[:2] for p in (a,b,c)])
                if pg.is_empty or pg.area<=1e-16:continue
                # Clip to land before arrangement. Preserve original stroke plane.
                pg=pg.intersection(land,grid_size=GRID)
                if pg.area<=1e-16:continue
                strokes.append(pg);depth.append((x1,y1,a[2]-x1*a[0]-y1*a[1]));kinds.append(m)
    if strokes:
        lines=[land.boundary]+[p.boundary for p in strokes]
        # Exact polygon cells: crossings split by GEOS overlay, no raster approximations.
        union=S.union_all(lines,grid_size=GRID)
        regs=[p for p in S.get_parts(S.polygonize(S.get_parts(union))) if land.covers(p.representative_point())]
        tree=STRtree(strokes)
    else:regs=list(polys(land));tree=None
    points=[];di={};dz=[];flat=set();tris=[];mt=[];area=0.
    def vertex(x,y):
        k=(round(x/GRID),round(y/GRID))
        if k not in di:
            di[k]=len(points);points.append((k[0]*GRID,k[1]*GRID));dz.append(0.)
        return di[k]
    for reg in regs:
        if reg.area<=1e-16:continue
        ref=reg.representative_point()
        labels=sorted(int(j) for j in tree.query(ref,predicate='within')) if tree else []
        for g in polys(S.constrained_delaunay_triangles(reg)):
            pp=list(g.exterior.coords)[:-1]
            if len(pp)!=3:raise RuntimeError('CDT returned nontriangle')
            det=(pp[1][0]-pp[0][0])*(pp[2][1]-pp[0][1])-(pp[1][1]-pp[0][1])*(pp[2][0]-pp[0][0])
            if abs(det)<=1e-16:continue
            if det<0:pp.reverse()
            tri=tuple(vertex(x,y) for x,y in pp)
            if len(set(tri))<3:continue
            area+=abs(det)*.5;tris.append(tri);mt.append(kinds[labels[-1]] if labels else mat)
            if not labels:flat.update(tri)
            for j in labels:
                a,b,c=depth[j]
                for v in tri:
                    x,y=points[v];dz[v]=max(-.21,min(dz[v],a*x+b*y+c))
    err=abs(area-land.area)/max(land.area,1e-10)
    if err>2e-5:raise RuntimeError(f'cap land coverage {part.name}: {err:.7g}, {area} vs {land.area}')
    for i in flat:dz[i]=0.
    off=len(part.v)
    part.v.extend((x,y,z+d) for (x,y),d in zip(points,dz))
    for tri,m in zip(tris,mt):part.face(tuple(off+j for j in tri),m)
    return {'part':part.name,'cap_z_mm':z,'holes':len(holes),'stroke_planes':len(strokes),'regions':len(regs),'triangles':len(tris),'cap_area_mm2':area,'expected_area_mm2':land.area,'relative_area_error':err,'max_depth_mm':-min(dz,default=0.)}
