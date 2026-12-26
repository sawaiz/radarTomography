"""One complex coefficient per channel, slot and tone. Python 3 + NumPy."""
import numpy as np
def basis(phasors):
 p=np.asarray(phasors,dtype=complex)
 return np.column_stack((np.ones(3),p.real,p.imag))
def demod(readings,phasors,offsets):
 # each vector is a 3-element sequence, measured LO phasors in GP6/GP7 order 11,01,10
 m=basis(phasors)
 if np.linalg.cond(m)>10:raise ValueError('Poor phase steps')
 dc,i,q=np.linalg.solve(m,np.array(readings)-np.array(offsets))
 return i+1j*q
def osl(meas,actual=(1,-1,0)):
 # measured m = (a+b*Gamma)/(1+c*Gamma)
 m=np.array(meas,complex); g=np.array(actual,complex)
 return np.linalg.solve(np.column_stack((np.ones(3),g,-m*g)),m)
def reflect(m,abc):
 a,b,c=abc
 return (m-a)/(b-m*c)
def thru(meas,isolation,known_reading,known_s):
 return known_s*(meas-isolation)/(known_reading-isolation)
if __name__=='__main__':
 p=np.exp(-1j*np.deg2rad([0,119,242]))*[1,.96,1.02]
 off=np.array([.03,-.01,.024])
 z=.32-.23j
 assert abs(demod(np.real(z*np.conj(p))+off+.9,p,off)-z)<1e-10
 def f(g):return (.12+.55j*g)/(1-.22*g)
 assert abs(reflect(f(z),osl([f(1),f(-1),f(0)]))-z)<1e-10
 assert abs(thru(.2+.3j*z,.2,.2+.3j,1)-z)<1e-10
 print('Synthetic demodulation, one-port OSL and response calibration passed.')
