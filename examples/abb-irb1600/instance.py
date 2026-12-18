"""One Windows desktop instance. Events carry no motion requests."""
import ctypes as c
from ctypes import wintypes as w
kernel=c.WinDLL('kernel32',use_last_error=True)
kernel.CreateEventW.argtypes=[w.LPVOID,w.BOOL,w.BOOL,w.LPCWSTR]
kernel.CreateEventW.restype=w.HANDLE
kernel.SetEvent.argtypes=[w.HANDLE]
kernel.WaitForSingleObject.argtypes=[w.HANDLE,w.DWORD]
kernel.WaitForSingleObject.restype=w.DWORD
events=[]
def claim(parts):
    for key in ('Workcell','Parts','Drives','Wrist'):
        h=kernel.CreateEventW(None,False,False,'Local\\OV_IRB1600_'+key)
        if not events:exists=c.get_last_error()==183
        if not h:raise c.WinError(c.get_last_error())
        events.append(h)
    if exists:kernel.SetEvent(events[int(parts)])
    return not exists

def watch(app):
    if app.engine:
        for idx,event in enumerate(events):
            if kernel.WaitForSingleObject(event,0)==0:
                if idx in (1,2) and app.simple:app.advanced()
                if idx==3:
                    app.w.deiconify();app.w.lift();app.open_demo('shaft')
                elif idx==2:app.inspect_service()
                elif idx==1:app.inspect_parts()
                else:
                    app.w.deiconify()
                    app.w.lift()
                    app.w.focus_force()
    app.w.after(250,lambda:watch(app))
