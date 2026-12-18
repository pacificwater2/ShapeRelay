"""Integration through the TCP socket, with a PhysX workpiece and simulated interlocks."""
from control import Simulation,A,B,np
from plc_bus import Station
from plc_scan import *
from time import sleep
from pathlib import Path

def run():
    s=Simulation()
    station=Station(s)
    probe=ModbusClient(host=HOST,port=PORT,unit_id=1,timeout=.5)
    plc=None
    def wait(test,limit=24):
        deadline=monotonic()+limit
        while monotonic()<deadline:
            station.poll()
            s.tick(8)
            if test():return
            sleep(.006)
        raise AssertionError((s.note,s.fault,station.reg.words,plc.view() if plc else None))
    def image():
        w=probe.read_holding_registers(BASE,COUNT)
        assert w and w[0]==IDENT
        return w
    try:
        w=image()
        assert not probe.write_single_register(BASE+2,1)
        assert not probe.write_multiple_registers(0,[w[1],1,1,3])
        assert not probe.write_multiple_registers(0,[w[1],1,0])
        assert not s.ready and not s.queue
        s.button('使能');station.poll()
        epoch=image()[1]
        assert not probe.write_multiple_registers(0,[w[1],1,1,3])
        assert not probe.write_multiple_registers(0,[epoch,1,1,99])
        assert probe.write_multiple_registers(0,[epoch,1,1,3])
        station.poll()
        assert s.queue
        n=len(s.queue)
        assert probe.write_multiple_registers(0,[epoch,2,1,3])
        station.poll()
        assert len(s.queue)==n and image()[4:7]==[1,1,3]
        assert not probe.write_multiple_registers(0,[epoch,3,2,1])
        assert probe.write_multiple_registers(0,[epoch,4,2,7])
        station.poll()
        assert not s.queue and image()[4:7]==[2,2,7]
        assert not probe.write_multiple_registers(0,[epoch,5,1,3])
        print('PASS permissions, stale session, invalid writes, duplicate, busy and stop')
        station.reset()
        plc=VirtualPLC()
        wait(lambda:plc.online and plc.feedback[2])
        assert not probe.write_multiple_registers(0,[image()[1],1,1,3])
        plc.request('round')
        wait(lambda:plc.cycles==2)
        w=image()
        print('PASS A-B-A',w[4:7],'xyz',[signed(i) for i in w[29:]],'scans',plc.scans)
        assert w[4:7]==[6,2,4] and w[12]==1 and np.linalg.norm(s.body[:3]-A)<1
        assert np.allclose([signed(i) for i in w[17:23]],s.q,atol=.051)
        assert np.allclose([signed(i) for i in w[23:29]],s.tau,atol=.051)
        for ack,cmd in enumerate((3,2,4),7):
            plc.request('step')
            wait(lambda:plc.feedback and plc.feedback[4:7]==(ack,2,cmd) and not plc.program)
        assert np.linalg.norm(s.body[:3]-B)<1
        print('PASS three single steps A-B and signed telemetry')
        plc.request('one')
        wait(lambda:bool(s.queue))
        plc.request('stop')
        wait(lambda:not s.queue and image()[6]==7)
        print('PASS commanded stop')
        s.do('复位');station.reset()
        wait(lambda:plc.epoch==station.reg.epoch)
        plc.request('round')
        wait(lambda:bool(s.queue))
        s.button('防护门')
        wait(lambda:plc.feedback and plc.feedback[9] and not plc.program)
        assert not s.queue and not s.ready
        s.button('防护门');s.button('安全复位')
        assert not s.ready
        s.button('使能');s.do('复位');station.reset()
        wait(lambda:plc.epoch==station.reg.epoch and plc.online)
        print('PASS guard interlock')
        plc.request('one')
        wait(lambda:bool(s.queue))
        plc.request('link')
        wait(lambda:bool(s.fault))
        assert 'PLC' in s.fault and not s.ready and not s.queue
        plc.request('link')
        wait(lambda:plc.online and plc.feedback[7])
        assert not s.ready and not s.queue and not plc.program
        print('PASS watchdog and no restart after reconnection')
        s.button('安全复位');s.button('使能')
        station.poll()
        wait(lambda:plc.feedback and plc.feedback[2])
        assert not s.queue and not plc.program
        print('PASS reset and enable require new request')
    finally:
        if plc:plc.close()
        probe.close()
        station.close()
        s.close()
if __name__=='__main__':run()
