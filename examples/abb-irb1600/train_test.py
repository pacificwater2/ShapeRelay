from viewer import *
from transmission import wrist_frames,TRAIN,states
from installed import updates
root=tk.Tk()
root.withdraw()
app=Viewer(root)
def sample(mode,j=5,name=None):
    app.choose_drive(j,mode)
    app.tick();app.tick()
    ImageTk.getimage(app.pic).convert('RGB').save(D/'service'/((name or mode)+'.png'))
try:
    app.start()
    for mode in ['shaft','tip','belts']:sample(mode)
    app.interlock('使能')
    for j in (4,5,6):
        sample('shaft',j,'drive'+str(j))
        q=app.sim.q.copy()
        app.nudge(1)
        for k in range(100):
            app.tick()
            if app.sim.target is None:break
        assert app.sim.ready and np.isclose(q[j-1]+12,app.sim.q[j-1]),app.sim.note
        for name,(p,r) in wrist_frames(app.sim.q):
            assert app.engine.rig_state[TRAIN+'/'+name]==(p.tobytes(),r.tobytes())
        print('J',j,'motor turn delta',np.round((states(app.sim.q,app.sim.v,app.sim.tau)[0]-states(q,app.sim.v,app.sim.tau)[0])/360,4),flush=True)
    sample('tip',6,'turned')
    app.open_test()
    assert len(app.trial.traces[1])==7201
    app.trial.destroy()
    app.close_drive();app.tick()
    app.interlock('急停')
    assert not app.sim.ready
    print('PASS live transmission')
finally:
    app.close()
    root.destroy()
