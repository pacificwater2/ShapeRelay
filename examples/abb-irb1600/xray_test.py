from viewer import *
from transmission import TRAIN,wrist_frames
from installed import casing
from PIL import ImageChops
root=tk.Tk()
root.withdraw()
app=Viewer(root)
pics=D/'service'/'xray'
pics.mkdir(exist_ok=True)
def event(x,y):
    return SimpleNamespace(x=x*app.scale,y=y*app.scale,state=0,delta=120)
def click(x,y):
    app.click(event(x,y));app.release_view(event(x,y))
def snap(key):
    app.tick();app.tick()
    img=ImageTk.getimage(app.pic).convert('RGB')
    img.save(pics/(key+'.png'))
    return img
try:
    app.start()
    assert not app.xray
    q0=app.sim.q.copy()
    snap('solid')
    click(888,89)
    assert app.selected==5 and app.xray
    mixed=snap('wrist')
    click(462,29)
    closed=snap('wrist_closed')
    assert not app.xray and app.transparency==72
    app.key(SimpleNamespace(keysym='x'))
    assert app.xray and app.transparency==72
    assert ImageChops.difference(mixed,snap('restored')).getbbox() is None
    count=app.engine.ordinal
    for a in [0,25,50,75,100]:
        app.click(event(668,27));app.move(event(632+1.46*a,27));app.release_view(event(632+1.46*a,27))
        img=snap('alpha'+str(a))
        assert app.transparency==a
        if not a:assert ImageChops.difference(img,closed).getbbox() is None
    assert count==app.engine.ordinal
    print('PASS toggle and cached opacity slider',flush=True)
    click(632+1.46*72,27)
    for view in ('tip','belts','shaft','section','gear','bearing','spread'):
        app.choose_drive(5 if view in ('tip','belts','shaft') else 3,view)
        snap(view)
    app.close_drive()
    snap('full')
    assert np.array_equal(q0,app.sim.q) and app.xray
    app.choose_drive(5,'shaft')
    app.interlock('使能')
    app.nudge(1)
    for k in range(90):
        app.tick()
        if app.sim.target is None:break
    assert app.sim.ready and np.isclose(app.sim.q[4]-q0[4],12)
    snap('moved')
    w=dict(wrist_frames(app.sim.q))
    for k,(p,r) in w.items():
        assert app.engine.rig_state[TRAIN+'/'+k]==(p.tobytes(),r.tobytes())
    print('PASS 12 degree nudge, live gear alignment',flush=True)
    click(460,20)
    app.choose_drive(3)
    snap('joint_closed')
    assert not app.xray
    app.interlock('急停')
    assert app.sim.estop
    print('PASS off persists across views and emergency stops',flush=True)
finally:
    app.close()
    root.destroy()
