"""Exercise interleaved workcell / CAD submissions to one OVRTX stage."""
from viewer import *
from inspect_parts import CAD
root=tk.Tk()
root.withdraw()
app=Viewer(root)
def until(pred):
    t=time.monotonic()
    while not pred():
        assert time.monotonic()-t<65,(app.plc.view(),app.sim.note)
        app.tick()
        time.sleep(.01)
try:
    app.start()
    app.switch_plc()
    app.inspect_parts()
    r=app.review
    r.root.withdraw()
    r.tick()
    ImageTk.getimage(r.pic).save(CAD/'shared-wrist.png')
    r.identify(SimpleNamespace(x=r.p(510),y=r.p(446)))
    assert r.mode=='single' and r.index==15
    r.tick();r.tick()
    ImageTk.getimage(r.pic).save(CAD/'shared-single.png')
    r.open_drives(5)
    svc=app.service
    svc.root.withdraw()
    assert svc.j==5
    svc.show_group('传动')
    svc.tick()
    app.interlock('使能')
    until(lambda:app.plc.online and app.plc.feedback[2])
    app.plc.request('one')
    until(lambda:bool(app.sim.queue))
    app.choose_drive(1,'gear')
    app.tick()
    pinion='/World/Model/J1/Drive1/Input'
    before=app.engine.rig_state[pinion]
    for i in range(6):
        r.az+=8;r.dirty=True;r.tick()
        svc.axis(i+1);svc.tick()
        assert len(svc.visible)==len(svc.rows)
        app.tick()
        assert app.sim.ready
    until(lambda:app.plc.cycles==1)
    assert before!=app.engine.rig_state[pinion]
    assert np.allclose(np.frombuffer(app.engine.rig_state[pinion][1]).reshape(3,3),Rz(-130*app.sim.q[0]))
    app.close_drive()
    app.tick()
    print('PASS PLC transfer, six drive views and CAD rotation',app.sim.body[:3],flush=True)
    ImageTk.getimage(app.pic).save(CAD/'shared-cell.png')
    r.close();svc.close()
    app.inspect_service()
    app.service.root.withdraw()
    app.inspect_parts()
    app.review.root.withdraw()
    app.review.tick()
    app.key(SimpleNamespace(keysym='F12'))
    assert not app.sim.ready and app.sim.estop
    print('PASS reopen and emergency latch',flush=True)
finally:
    app.close()
    root.destroy()
