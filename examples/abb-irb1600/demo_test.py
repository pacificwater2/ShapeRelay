"""Check playback, navigation, timing and operator isolation with the actual renderer."""
from viewer import *
root=tk.Tk()
if '--preview' not in sys.argv:root.withdraw()
app=Viewer(root,presentation=True)
if '--preview' in sys.argv:root.update()
def event(x,y):
    return SimpleNamespace(x=x*app.scale,y=y*app.scale,state=0,delta=120)
def click(x,y):
    e=event(x,y)
    app.click(e)
    if app.simple:app.demo_release(e)
    else:app.release_view(e)
def snap(key):
    app.tick();app.tick()
    img=ImageTk.getimage(app.pic).convert('RGB')
    img.save(D/'service'/('demo-'+key+'.png'))
try:
    app.start()
    assert app.replay.playing and app.simple and not app.sim.ready
    q0=app.sim.q.copy()
    app.tick()
    assert app.replay.elapsed>0
    if '--preview' in sys.argv:
        app.demo_view('shaft')
        app.tick()
        root.update_idletasks()
        start=time.perf_counter()
        for _ in range(24):
            app.tick()
            root.update_idletasks()
        print('Wrist replay ms per frame',round((time.perf_counter()-start)*1000/24,1))
        root.withdraw()
    click(108,858)
    assert not app.replay.playing
    app.click(event(225,858));app.move(event(348.25,858));app.demo_release(event(348.25,858))
    for x,mode in [(554,'arm'),(657,'shaft'),(760,'belts'),(863,'tip')]:
        click(x,34)
        snap(mode)
        assert app.demo_mode==mode and abs(app.replay.elapsed-2.5)<.001
        if (D/'service'/('replay-'+mode+'.zip')).exists():
            from PIL import ImageStat,ImageChops
            live=app.engine.layer_cache['inside'][2]
            cached=app.layers.get(mode,2.5,1)
            diff=ImageStat.Stat(ImageChops.difference(live,cached))
            print(mode,'mean image difference',np.mean(diff.mean))
            assert np.mean(diff.mean)<8
        if mode=='arm':
            p=app.demo_frames['J3'][0]
            x,y=app.project(p)
            click(710+(x-532)*1420/1064,442+(y-453)*1420/1064)
            assert app.selected and app.demo_mode=='section'
            app.tick()
    app.play_pause()
    app.tick()
    n=app.engine.ordinal
    app.wheel(event(710,409))
    app.tick()
    assert app.engine.ordinal>n
    app.play_pause()
    click(657,34)
    for i in [0,1,5,7,9]:
        click(222+50.5*i,858)
        snap('shaft'+str(i))
    click(1100,858)
    assert not app.xray
    click(1243,858)
    assert app.xray and app.transparency==50
    app.key(SimpleNamespace(keysym='space'))
    assert app.replay.playing
    app.replay.elapsed=9.98
    app.replay.last=time.perf_counter()-.15
    app.tick()
    assert 0<app.replay.elapsed<1
    assert np.array_equal(q0,app.sim.q) and not app.station
    click(1322,34)
    assert not app.simple and not app.sim.ready and not app.replay.playing
    click(940,28)
    assert app.simple and app.replay.playing
    app.tick()
    app.key(SimpleNamespace(keysym='F12'))
    assert not app.simple and app.sim.estop
    click(940,28)
    assert not app.simple
    print('PASS playback, loop, seek, tabs, X-ray, manual return, interlock')
finally:
    app.close()
    root.destroy()
