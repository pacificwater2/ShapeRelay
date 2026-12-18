"""Author an installed, moving version of every Sculta object in the workcell."""
from fit import *
from cad_usd import Usd,UsdGeom,Gf,Sdf,Vt,mesh,material,CAD
from pxr import UsdShade
folder=D/'service'
def xform(s,path,pair):
    node=UsdGeom.Xform.Define(s,path)
    node.AddTransformOp().Set(Gf.Matrix4d(*usd(*pair).ravel().tolist()))
    return node.GetPrim()
def surface(s,path,t,mat):
    obj=mesh(s,path,t.vertices@C.T/1000,t.faces.ravel(),mat)
    obj.CreateNormalsAttr(Vt.Vec3fArray.FromNumpy(np.ascontiguousarray(t.vertex_normals@C.T,dtype=np.float32)))
    obj.SetNormalsInterpolation('vertex')
    return obj
def convert(body):
    assert body.status()==m.Error.NoError
    data=body.to_mesh()
    return tr.Trimesh(data.vert_properties[:,:3],data.tri_verts,process=False)
def shell(s,h,poses,report):
    path=casing(h)
    k='P104' if h==1 else 'P301'
    skin=casting(h);holes=[]
    for j in parts:
        if mounts[j][0]!=h:continue
        hole=place(j,cavity(j))
        outside=(hole-skin).volume()
        assert abs(outside)<.001,(j,outside)
        overlap=max([abs((hole^b).volume()) for b in holes] or [0])
        assert overlap<.001,(j,overlap)
        holes.append(hole)
        report.append(dict(axis=j,host=k,scale=mounts[j][3],origin=mounts[j][1].tolist(),
             bounds_mm=list(hole.bounding_box()),outside_mm3=outside,overlap_mm3=overlap))
    body=skin-m.Manifold.batch_boolean(holes,m.OpType.Add)
    assert abs(skin.volume()-sum(x.volume() for x in holes)-body.volume())<skin.volume()*1e-8
    # Rear section keeps the original surface and the cavity edges at the cut.
    cut=body^m.Manifold.cube((1100,550,1500)).translate((-550,-650 if h==1 else -610,-400))
    s.RemovePrim(path+'/'+k)
    for state,t in [('Body',body),('Cut',cut)]:
        root=path+'/'+state
        xform(s,root,poses[root])
        a=convert(t)
        assert a.is_watertight and a.volume>0
        hard_edges=tr.graph.smooth_shade(a,angle=np.deg2rad(32),facet_minarea=None)
        obj=surface(s,root+'/'+k,hard_edges,UsdShade.Material.Get(s,'/World/Looks/Enamel'))
        obj.GetPrim().SetCustomDataByKey('displayOnly','Simulated cavity, original STEP retained in Review.')
        print(k,state,len(a.faces),round(a.volume),flush=True)
def install(s):
    report=[];poses=dict(updates(ik(HOME)))
    for h in (2,4,5,6):UsdGeom.Xform.Get(s,casing(h)).AddTransformOp().Set(Gf.Matrix4d(1.))
    from wrist_model import author
    author(s)
    for h in (1,3):shell(s,h,poses,report)
    stripe=material(s,'/World/Looks/MotionIndex',(.99,.37,.045),.08,.28)
    blue=material(s,'/World/Looks/CageIndex',(.03,.78,.66),.09,.24)
    layer=s.GetRootLayer()
    n=0
    for j,rows in parts.items():
        path=drivepath(j)
        root=xform(s,path,poses[path])
        root.SetDisplayName('J%d · 传动示意'%j)
        root.SetCustomDataByKey('visualScale',mounts[j][3])
        root.SetCustomDataByKey('driveType','20:60 illustrative gears' if j<5 else '1:1 illustrative pulleys')
        for key in groups[j]:xform(s,path+'/'+key,poses[path+'/'+key])
        for d in rows:
            key=d['id'];g=group(d)
            dest=path+'/'+g+'/'+key
            assert Sdf.CopySpec(layer,'/World/Service/J%d/%s'%(j,key),layer,dest)
            obj=UsdGeom.Xformable(s.GetPrimAtPath(dest))
            obj.GetOrderedXformOps()[0].Set(Gf.Matrix4d(1.))
            if g.endswith('Ball01'):UsdShade.MaterialBindingAPI(s.GetPrimAtPath(dest+'/Surface')).Bind(blue)
            n+=1
        # Paint clock marks on pinion and wheel faces. Belt marker follows a closed path.
        def mark(g,p,sz):
            mesh0=tr.creation.box(extents=sz).apply_translation(p)
            surface(s,path+'/'+g+'/IndexMark',mesh0,stripe)
        f=size_factor(j)
        if j>=5:
            mark('Stripe',[0,0,0],[2.8,.18,7.8])
            for g,x in [('Input',0),('Output',-spacing(j))]:
                mark(g,[x+9,0,25.72],[7,1.8,.14])
        else:
            mark('Output',[-64*f,40*f,8+32.58*f],[10*f,3*f,.15*f])
            mark('Input',[10.5*f,0,8+32.58*f],[6*f,2*f,.15*f])
            for g,x,y,w,h in [('Output',-64,40,10,3),('Input',10.5,0,6,2)]:
                surface(s,path+'/'+g+'/RearMark',tr.creation.box(extents=[w*f,h*f,.15*f]).apply_translation([x*f,y*f,8+17.42*f]),stripe)
    assert n==724
    (folder/'fit.json').write_text(json.dumps(report,indent=2),'utf8')
    print('Installed',n,'objects in six drives')
if __name__=='__main__':
    from cad_usd import combined_asset
    combined_asset()
