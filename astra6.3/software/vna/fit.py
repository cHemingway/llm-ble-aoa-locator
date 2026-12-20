"""LiteVNA shunt comparison from complex 50 ohm .s1p files at a fixed reference plane.
Example: python3 fit.py 0=dnp.s1p 0.5=p5.s1p 1.5=1p5.s1p --check 1=1p0.s1p
"""
import argparse
from pathlib import Path
import numpy as np

def read(path):
    rows=[];header=None
    for line in Path(path).read_text(encoding='utf-8-sig').splitlines():
        line=line.split('!')[0].strip()
        if not line: continue
        if line.startswith('#'):
            header=line[1:].upper().split()
        else:
            row=[float(x) for x in line.split()]
            if len(row)!=3: raise ValueError('Expected one-port Touchstone v1, 3 values per line')
            rows.append(row)
    if not header or len(header)!=5 or header[1]!='S' or header[3]!='R' or float(header[4])!=50:
        raise ValueError('Use a 50 ohm S1P header, for example # Hz S RI R 50')
    f,a,b=np.array(rows).T
    f*=dict(HZ=1e-6,KHZ=.001,MHZ=1.,GHZ=1e3)[header[0]]
    if header[2]=='RI': y=a+1j*b
    elif header[2] in ('DB','MA'):
        y=(10**(a/20) if header[2]=='DB' else a)*np.exp(1j*np.deg2rad(b))
    else: raise ValueError('Unknown format')
    if not (np.isfinite(y).all() and np.isfinite(f).all() and np.all(np.diff(f)>0)
            and f[0]<=2402 and f[-1]>=2480 and np.diff(f).max()<=1.001):
        raise ValueError('Use increasing sweeps covering 2402 through 2480 MHz with spacing <= 1 MHz')
    return f,y

def fit(c,y):
    # With fixed linear surroundings, S11 is a fractional linear function of shunt admittance.
    # For the DNP, C1, C2 trials let S(c)=S0 + c*a/(1+c*b).
    _,p,q=c
    start,u,v=y
    if not (c[0]==0 and 0<p<q): raise ValueError('Need DNP and two distinct positive pF values')
    sep=np.min([abs(u-start),abs(v-start),abs(v-u)])
    if sep<.015: raise ValueError('Insufficient separation. Inspect repeatability or change trial values')
    b=((u-start)/p-(v-start)/q)/(v-u)
    a=(u-start)*(1/p+b)
    return lambda x:start+x*a/(1+x*b)

def compare(specs,check=None):
    f=None
    def trial(spec):
        nonlocal f
        x,path=spec.split('=',1)
        hz,y=read(path)
        if f is None: f=hz
        if not np.array_equal(f,hz): raise ValueError('Use identical sweep settings and frequency grids')
        return float(x),y
    trials=sorted([trial(s) for s in specs],key=lambda t:t[0])
    if len(set(c for c,y in trials))!=len(trials):raise ValueError('Duplicate trial capacitance')
    grid=np.unique(np.r_[2402.,f[(f>2402)&(f<2480)],2480.])
    def score(c,y,kind):
        g=np.interp(grid,f,y)
        db=20*np.log10(np.maximum(abs(g),1e-12));k=db.argmax()
        print(f'{kind:10} {c:5.2f} pF   worst {db[k]:7.2f} dB at {grid[k]:8.3f} MHz    min {db.min():7.2f} dB')
        return db[k]
    for c,y in trials:score(c,y,'measured')
    if len(trials)!=3 or trials[0][0]!=0: return
    cs,ys=zip(*trials)
    model=fit(cs,ys)
    if check:
        x,y=trial(check)
        if x in cs or not 0<x<cs[-1]: raise ValueError('Holdout must be independent, inside the trial range')
        score(x,y,'check')
        err=abs(y-model(x))
        print(f'Holdout max complex residual {err.max():.4f}')
        if err.max()>.03: raise ValueError('Holdout failed. Use direct measurements only')
    else: print('Unvalidated interpolation. Supply --check for an independent sweep.')
    choices=[x for x in (.1,.2,.3,.4,.5,.6,.7,.8,.9,1.,1.2,1.5,1.8,2.2,2.7,3.3,3.9,4.7) if x<cs[-1] and x not in cs]
    for x in choices:
        y=model(x)
        if not np.isfinite(y).all() or abs(y).max()>1.01:raise ValueError('Nonphysical interpolation')
        score(x,y,'predicted')
if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('trials',nargs='+',metavar='pF=path.s1p')
    parser.add_argument('--check')
    a=parser.parse_args()
    compare(a.trials,a.check)
