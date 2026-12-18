"""Exercise service view, six drives and shared stage transitions."""
from service_view import *
from types import SimpleNamespace
root=tk.Tk()
root.withdraw()
win=DriveReview(root)
engine=win.engine=Engine()
win.refine=False
def snapshot(file=None):
    win.tick();win.tick()
    if file:
        img=ImageTk.getimage(win.pic)
        img.save(out/(file+'.png'))
        print(file,len(win.visible),flush=True)
try:
    snapshot('motor')
    win.show_group('传动');win.factor=0;win.az=68;win.el=14;win.dirty=True
    snapshot('gears')
    win.show_group('前轴承')
    snapshot('bearing')
    win.show_group('安装')
    win.pick(win.indices()[2]);snapshot('seal')
    for j in range(1,7):
        win.axis(j)
        snapshot()
        assert len(win.visible)==len(win.rows)
        i=win.index
        win.show_group('定子');win.factor=0
        snapshot()
        win.identify(SimpleNamespace(x=win.p(512),y=win.p(446)))
        assert win.mode=='single',(j,win.mode)
        snapshot()
        win.show_group('传动')
        if j==5:win.az=66;win.el=28
        win.factor=0
        snapshot('belt' if j==5 else None)
    print('PASS six axes + ray selection')
finally:
    engine.close()
    root.destroy()
