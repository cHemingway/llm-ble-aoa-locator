"""Estimate one gated, known-tone burst. Times in samples, frequencies in Hz.
The first input sample must be a calibrated start-of-slot on AE6.
Coordinates follow EM X and Y. Normal +Z points into the room."""
from pathlib import Path
import numpy as np
fields=Path(__file__).resolve().parents[1]/'em/manifold.npz'
SCAN=np.array([6,4,2,1,8,7,5,3])-1
def estimate(iq,coarse_hz,rf_hz,cal=None,fs=16e6,skip=32):
 n=round(fs*4e-6)
 if n<=skip:raise ValueError('guard exceeds slot')
 m=len(iq)//(8*n)
 if m<3:raise ValueError('need three complete scans')
 x=iq[:m*8*n].reshape(m,8,n)[:,:,skip:]
 ts=np.arange(m*8*n).reshape(m,8,n)[:,:,skip:]/fs
 def mix(freq):return (x*np.exp(-2j*np.pi*freq*ts)).mean(-1)
 z=mix(coarse_hz)
 df=np.angle(np.vdot(z[:-1],z[1:]))/(2*np.pi*8*n/fs)
 if abs(df)>14e3:raise ValueError('coarse CFO too uncertain')
 z=mix(coarse_hz+df)
 if abs(z.mean(0)).sum()<.85*abs(z).mean(0).sum():raise ValueError('unstable phase')
 y=z.mean(0)
 if cal is not None:y=y/np.asarray(cal)
 if min(abs(y))<.05*max(abs(y)) or np.linalg.norm(y)==0:raise ValueError('insufficient signal')
 with np.load(fields) as a:
    i=abs(a['f']-rf_hz).argmin()
    # Nearest simulated field frequency. Assumes co-polar source.
    A=a['co'][i,:14,:-1][...,SCAN]
    corr=abs(A.conj()@y)/(np.linalg.norm(A,axis=-1)*np.linalg.norm(y))
    row,col=np.unravel_index(corr.argmax(),corr.shape)
    return dict(az_deg=float(a['phi'][col]) if row else None,elevation_deg=90-float(a['theta'][row]),tone_Hz=float(coarse_hz+df),score=float(corr[row,col]))
if __name__=='__main__':
 rng=np.random.default_rng(1984)
 fs=16e6;t=np.arange(5*8*64)/fs;port=np.arange(t.size)//64%8
 with np.load(fields) as a:A=a['co'][1][...,SCAN]
 cal=np.exp(1j*np.array([0,.12,1.04,.9,.3,-.55,.7,.1]))
 for th,az in [(20,30),(35,260),(45,180)]:
    sig=A[th//5,az//10]*cal
    y=sig[port]*np.exp(2j*np.pi*263000*t)
    y+=.035*abs(y).mean()*(rng.normal(size=t.size)+1j*rng.normal(size=t.size))
    y[np.arange(t.size)%64<24]=0
    res=estimate(y,250000,2440e6,cal)
    print(res)
    assert (res['az_deg'],res['elevation_deg'])==(az,90-th) and abs(res['tone_Hz']-263000)<100
