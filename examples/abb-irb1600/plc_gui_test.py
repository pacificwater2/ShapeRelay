"""Smoke test the PLC buttons using the actual Tk/RTX/PhysX workcell."""
from viewer import Viewer,tk,SimpleNamespace,time
root=tk.Tk()
root.withdraw()
app=Viewer(root)
def click(x,y):app.click(SimpleNamespace(x=x*app.scale,y=y*app.scale,state=0))
def until(predicate,timeout=45):
    limit=time.monotonic()+timeout
    while not predicate():
        app.tick()
        time.sleep(.008)
        assert time.monotonic()<limit,(app.plc.view(),app.sim.note)
try:
    app.start()
    click(535,90)
    until(lambda:app.plc.online)
    assert not app.sim.ready
    click(1100,23)
    until(lambda:app.plc.feedback[2])
    click(1320,320)
    until(lambda:app.plc.cycles==2)
    assert app.plc.feedback[12]==1 and app.sim.ready
    print('PASS GUI round trip',app.plc.scans)
    click(1190,265)
    until(lambda:bool(app.sim.queue))
    click(1305,363)
    until(lambda:bool(app.sim.fault))
    assert 'PLC' in app.sim.fault and not app.sim.queue
    click(1305,363)
    until(lambda:app.plc.online)
    assert not app.sim.ready
    click(77,230)
    click(1111,23)
    until(lambda:app.plc.feedback[2])
    assert not app.sim.queue
    click(1330,776)
    assert not app.station
    print('PASS disconnect, local reset, enable, switch back to manual')
finally:
    app.close()
    root.destroy()
