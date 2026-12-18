from transmission import *
from motion import ik,HOME,LIM,D
from wrist_check import intersections
from drives import Drives
def validate():
    rng=np.random.default_rng(1600)
    max_power=0
    for _ in range(256):
        q=rng.uniform(*LIM.T);v=rng.uniform(-2,2,6);tau=rng.normal(0,50,6)
        angle,rpm,torque,current,power=states(q,v,tau)
        max_power=max(max_power,abs(power.sum()-v@tau))
        assert np.allclose(A.T@torque,tau)
        w=wrist(q)
        assert np.allclose([w['Bevel5']/33.4,w['Final']/32.05],q[4:])
        assert np.allclose(w['Cross']+w['Final'],0)
        assert np.allclose([w['M5']/2,w['M6']/2],[w['Tube'],w['Core']])
        assert np.allclose(np.linalg.solve(A,angle),q)
    print('256 poses. Max absolute power mismatch W:',max_power)
    assert max_power<1e-9
    print('J, no gap peak, 4 arcmin peak, 4 arcmin deflection peak, relative peak change 12 to 24 kHz, residual energy J')
    for j in range(6):
        traces=[test_impulse(ik(HOME),False,j,g,dt=1/r) for g,r in [(0,12000),(4,12000),(4,24000)]]
        baseline,b,c=traces
        peaks=[abs(u[:,5]).max() for u in traces]
        error=abs(peaks[2]-peaks[1])/peaks[2]
        print(j+1,*np.round([peaks[0],peaks[1],abs(b[:,7]).max(),error,b[-1,8]],7))
        assert error<.025
        assert np.isfinite(b).all() and np.max(abs(b[abs(b[:,7])<2,5]))==0.
        assert np.trapezoid(b[:,9],b[:,0])>=b[-1,8]
        assert b[-1,8]<.1*b[:,8].max()
        if j==4:
            np.savetxt(D/'service/J5_trial.csv',np.c_[b,baseline[:,5],baseline[:,7]],delimiter=',',comments='',
                header='time_s,motor_rad,load_rad,motor_rad_s,load_rad_s,mesh_Nm,motor_Nm,error_arcmin,energy_J,power_W,baseline_Nm,baseline_arcmin')
    assert not intersections(256)
    print('PASS')
if __name__=='__main__':validate()
