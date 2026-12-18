"""Optional 30 Hz pairs of OVRTX layers for the four fixed replay cameras."""
import hashlib
import zipfile
from io import BytesIO
from PIL import Image
from playback import D,CLIP
RATE=30
VIEWS=('shaft','arm','tip','belts')
def signature():
    h=hashlib.sha256()
    for name in ('demo_cache.py','demo_view.py','joint_view.py','playback.py','installed.py','transmission.py','motion.py','rtx.py','service/demo.npz'):
        h.update((D/name).read_bytes().replace(b'\r\n',b'\n'))
    for name in ('cad/Combined.usd','cad/Mounted.usd','service/Wrist.usd'):
        h.update(str((D/name).stat().st_size).encode())
    return h.hexdigest().encode()

class Layers:
    def __init__(self):
        self.files={}
        self.version=None
    def close(self):
        for z in self.files.values():
            if z:z.close()
        self.files.clear()
    def get(self,mode,t,alpha):
        if mode not in VIEWS:return
        try:
            if mode not in self.files:
                self.files[mode]=None
                z=zipfile.ZipFile(CLIP.with_name('replay-'+mode+'.zip'))
                if self.version is None:self.version=signature()
                if z.comment==self.version:self.files[mode]=z
                else:z.close()
            z=self.files[mode]
            if z is None:return
            idx=round(t*RATE)%(len(z.namelist())//2)
            def read(layer):
                with Image.open(BytesIO(z.read(f'{idx}-{layer}.jpg'))) as im:return im.convert('RGB')
            if not alpha:return read('shell')
            if alpha==1:return read('inside')
            return Image.blend(read('shell'),read('inside'),alpha)
        except (OSError,KeyError,zipfile.BadZipFile,ZeroDivisionError):
            if self.files.get(mode):self.files[mode].close()
            self.files[mode]=None

def bake_views():
    from viewer import Viewer,tk
    from rtx import Engine
    import sys,time
    root=tk.Tk()
    root.withdraw()
    app=Viewer(root,True)
    app.engine=Engine()
    try:
        version=signature()
        for mode in sys.argv[1:] or VIEWS:
            assert mode in VIEWS
            app.demo_mode=mode
            app.selected=0 if mode=='arm' else 5
            app.closeup=bool(app.selected)
            app.rigmode='section' if not app.selected else mode
            if not app.selected:app.cam('全景')
            dest=CLIP.with_name('replay-'+mode+'.zip')
            start=time.perf_counter()
            with zipfile.ZipFile(dest.with_suffix('.tmp'),'w') as z:
                for i in range(round(app.replay.duration*RATE)):
                    app.replay.elapsed=i/RATE
                    frames=app.demo_pose(0.)
                    app.engine.workcell(app.az,app.el,app.demo_distance,5 if i==0 else 2,app.center,frames,.72)
                    for layer in ('shell','inside'):
                        buf=BytesIO()
                        app.engine.layer_cache[layer][2].save(buf,'JPEG',quality=94,subsampling=0)
                        z.writestr(f'{i}-{layer}.jpg',buf.getvalue())
                z.comment=version
            dest.with_suffix('.tmp').replace(dest)
            print(mode,round(time.perf_counter()-start,1),dest.stat().st_size,flush=True)
    finally:
        app.engine.close()
        root.destroy()

if __name__=='__main__':bake_views()
