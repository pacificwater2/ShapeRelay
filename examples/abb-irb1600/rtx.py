"""Direct OVStage time stepping and interactive camera in OVRTX."""
import math,os,sys
from pathlib import Path
from contextlib import ExitStack
os.environ['NVIDIA_OMNIVERSE_PRODUCT_TELEMETRY_DISABLED']='1'
import numpy as np
import ovstage as ov
import ovrtx
from PIL import Image
D=Path(__file__).resolve().parent
PRODUCT='/Render/Camera'

def look(az,el,d,target=(0,.453,0)):
    a,e=map(math.radians,(az,el))
    back=np.array([math.sin(a)*math.cos(e),math.sin(e),math.cos(a)*math.cos(e)])
    right=np.array([math.cos(a),0,-math.sin(a)])
    m=np.eye(4)
    m[:3,:3]=[right,np.cross(back,right),back]
    m[3,:3]=np.array(target)+d*back
    return m[None,:,:]

class Engine:
    def __init__(self,live=True,scene_path=None,keys=None):
        self.renderer=ovrtx.Renderer()
        self.stage=s=ov.Stage('irb1600')
        self.renderer.attach_ovstage(s)
        self.combined=live and not scene_path
        asset=scene_path or D/('cad/Combined.usd' if live else 'IRB1600.usd')
        ov.population.open_usd(s,asset.as_posix(),ordinal=1,time=0.)
        s.advance_write_floor(1,ov.Scope.ALL).wait()
        self.stack=ExitStack()
        paths=self.stack.enter_context(ov.PathDictionary(s))
        plist=self.stack.enter_context(paths.create_path_list_from_strings(['/World/Camera']))
        self.cam=self.stack.enter_context(s.query_from_path_list(plist))
        self.joints={}
        self.review=False
        self.floor_offset=0.
        if self.combined:
            import json
            def query(name):
                items=self.stack.enter_context(paths.create_path_list_from_strings([name]))
                return self.stack.enter_context(s.query_from_path_list(items))
            self.switches=[query(p) for p in ('/World/Model','/World/Review','/World/Studio/Floor')]
            self.inspection={p['id']:query('/World/Review/'+p['id']) for p in json.loads((D/'cad/bodies.json').read_text('utf8'))}
            self.service_dir=D/'service'
            self.has_service=(self.service_dir/'Drives.usd').exists()
            if self.has_service:
                self.switches.append(query('/World/Service'))
                self.service_query=query
                self.service_items=json.loads((self.service_dir/'items.json').read_text('utf8'))
                self.drive_axes={i:query(f'/World/Service/J{i}') for i in range(1,7)}
                self.drive_parts={}
                self.active_axis=0
                self.rig_queries={}
                self.rig_state={}
        for key in (keys if keys is not None else ['J1','J2','J3','J4','J5','J6','Left','Right','Load']):
            items=self.stack.enter_context(paths.create_path_list_from_strings(['/World/Model/'+key]))
            self.joints[key]=self.stack.enter_context(s.query_from_path_list(items))
        self.ordinal=1
        self.layer_cache={}

    def workcell(self,az,el,dist,steps,target,manual,transparency):
        """Two synchronized RTX passes, one opacity for the whole shell, no depth stacking."""
        q,j,mode,spread,detail=manual['_rig']
        alpha=float(np.clip(transparency,0,1))
        # View-only changes like sliding the opacity control need no RTX resubmission.
        pose=(az,el,dist,tuple(target),q.tobytes(),
              tuple((manual[k][0].tobytes(),manual[k][1].tobytes()) for k in self.joints))
        def render(layer):
            key=pose if layer=='shell' else (pose,j,mode,spread,detail)
            count=1 if 0<alpha<1 and steps==2 else steps
            cache=self.layer_cache.get(layer)
            if cache is None or cache[0]!=key or cache[1]<count:
                data=dict(manual,_layer=layer)
                img=self.frame(0,az,el,dist,count,target,data)
                cache=self.layer_cache[layer]=(key,count,img)
            return cache[2]
        if alpha==0:return render('shell')
        if alpha==1:return render('inside')
        return Image.blend(render('shell'),render('inside'),alpha)

    def frame(self,seconds,az=-34.,el=18.,dist=5.42,steps=1,target=(0,.453,0),manual=None):
        s=self.stage
        self.ordinal+=1
        n=self.ordinal
        if manual is None:
            ov.population.update_from_usd_time(s,ordinal=n,time=float(seconds))
        else:
            from motion import usd
            targets=self.joints
            if self.combined:
                axis=manual.get('SVC',0)
                review=2 if axis else int('P001' in manual)
                floor=(-.4 if el>=0. else -100.) if review else 0.
                if self.review!=review or floor!=self.floor_offset:
                    offsets=[-100. if review else 0.,0. if review==1 else -100.,floor,0. if axis else -100.]
                    for query,offset in zip(self.switches,offsets):
                        tf=np.eye(4)
                        tf[3,1]=offset
                        s.write_attribute(query,'omni:xform',ordinal=n,tensors=tf[None,:,:],is_array=False,semantic=ov.AttributeSemantic.MATRIX).wait()
                    self.review=review
                    self.floor_offset=floor
                    steps=max(steps,4)
                if review==1:targets=self.inspection
                if review==0 and '_rig' in manual and self.has_service:
                    from installed import updates
                    for path,(pos,rot) in updates(*manual['_rig'],layer=manual.get('_layer')):
                        state=pos.tobytes(),rot.tobytes()
                        if self.rig_state.get(path)==state:continue
                        if path not in self.rig_queries:self.rig_queries[path]=self.service_query(path)
                        s.write_attribute(self.rig_queries[path],'omni:xform',ordinal=n,tensors=usd(pos,rot)[None,:,:],
                                          is_array=False,semantic=ov.AttributeSemantic.MATRIX).wait()
                        self.rig_state[path]=state
                if axis:
                    if self.active_axis!=axis:
                        for i,query in self.drive_axes.items():
                            tf=np.eye(4)
                            tf[3,1]=0 if axis==i else -100.
                            s.write_attribute(query,'omni:xform',ordinal=n,tensors=tf[None,:,:],is_array=False,semantic=ov.AttributeSemantic.MATRIX).wait()
                        self.active_axis=axis
                    if axis not in self.drive_parts:
                        self.drive_parts[axis]={x['id']:self.service_query('/World/Service/J'+str(axis)+'/'+x['id'])
                                                for x in self.service_items if x['axis']==axis}
                    targets=self.drive_parts[axis]
            for key,query in targets.items():
                s.write_attribute(query,'omni:xform',ordinal=n,tensors=usd(*manual[key])[None,:,:],
                                  is_array=False,semantic=ov.AttributeSemantic.MATRIX).wait()
        s.write_attribute(self.cam,'omni:xform',ordinal=n,tensors=look(az,el,dist,target),is_array=False,semantic=ov.AttributeSemantic.MATRIX).wait()
        s.compute_hierarchy(input_ordinal=n,output_ordinal=n)
        s.advance_write_floor(n,ov.Scope.ALL).wait()
        for _ in range(steps):
            products=self.renderer.step({PRODUCT},1/60,ordinal=n)
        var=products[PRODUCT].frames[-1].render_vars[PRODUCT+'/LdrColor'].map(device=ovrtx.Device.CPU)
        try: pixels=np.from_dlpack(var).copy()
        finally: var.unmap()
        return Image.fromarray(pixels).convert('RGB')

    def close(self):
        self.stack.close()
        self.renderer.detach_ovstage()
        self.stage.destroy()
        self.renderer.destroy()
