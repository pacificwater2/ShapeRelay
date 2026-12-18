"""Integration: whole-arm picking, manual motion, in-place cutaways and virtual PLC."""
from viewer import *
from joint_view import ray_joint
from installed import *
root=tk.Tk()
root.withdraw()
app=Viewer(root)
folder=D/'service'/'mounted'
folder.mkdir(exist_ok=True)
def save(name):
    app.tick()
    ImageTk.getimage(app.pic).convert('RGB').save(folder/(name+'.png'))
def event(x,y):
    return SimpleNamespace(x=x*app.scale,y=y*app.scale,state=0,delta=120)
try:
    app.start();save('closed')
    pins=[a for a in app.c.find_withtag('ui') if app.c.type(a)=='text' and app.c.itemcget(a,'fill')==AMBER and app.c.itemcget(a,'text') in [f'J{j}' for j in range(1,7)]]
    assert len(pins)==6
    for index,a in enumerate(pins,1):
        x,y=app.c.coords(a)
        app.click(event(x/app.scale,y/app.scale))
        assert app.selected==index
        app.close_drive()
    app.tick()
    XY=app.project(app.sim.frames()['J3'][0])
    print('pick',XY,ray_joint(app.matrix(),*XY,app.sim.frames()),flush=True)
    app.click(event(*XY));app.release_view(event(*XY))
    print('selected',app.selected,flush=True)
    assert app.selected==3
    for mode in ['section','gear','bearing','open','spread']:
        for j in range(1,7):
            app.choose_drive(j,mode)
            app.tick()
            save(mode+str(j))
        print('rendered',mode,flush=True)
    app.choose_drive(3,'section',False)
    app.tick();save('wide')
    app.interlock('使能')
    for j in range(1,7):
        app.choose_drive(j,'section')
        app.tick()
        q=app.sim.q.copy()
        app.click(event(960,812))
        t=time.monotonic()
        for _ in range(65):
            app.tick()
            if app.sim.target is None:break
        print('nudge',j,app.sim.q[j-1]-q[j-1],app.sim.note,app.sim.fault,'frames',_+1,round(time.monotonic()-t,2),flush=True)
        assert app.sim.ready and app.sim.q[j-1]>q[j-1]+.5
        for name in ['Rotor','Output','FrontBall01','RearInner','FrontCage']:
            p,r=group_pose(j,name,angles(j,app.sim.q),'section')
            state=app.engine.rig_state[drivepath(j)+'/'+name]
            assert state==(p.tobytes(),r.tobytes())
        save('moved'+str(j))
    app.choose_drive(2,'bearing');app.tick()
    app.click(event(150,810));app.move(event(322,810));app.release_view(event(322,810))
    assert app.spread>.95
    app.tick();app.click(event(955,770));app.tick()
    assert app.selected==0
    app.save()
    print('saved',app.message,flush=True)
    app.interlock('急停')
    assert app.sim.estop
    print('PASS',flush=True)
finally:
    app.close()
    root.destroy()
