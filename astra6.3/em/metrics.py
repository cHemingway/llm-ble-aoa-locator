"""Process full arrays without symmetry substitution. Run from this directory."""
import numpy as np, json, csv, re, sys
from pathlib import Path
def get(name):
    folder=Path('runs',name)
    return {'board':156.,**json.loads((folder/'inputs.json').read_text())}
def db(z):
    return 20*np.log10(np.maximum(abs(z),1.e-14))
def data(name,k='S'):
    with np.load('runs/'+name+'/ports.npz') as a:
        return a[k]
f=np.arange(2100,2801)
band=(f>=2402)&(f<=2480)
mask=~np.eye(8,dtype=bool)
def diagonal(S):
    return S.diagonal(axis1=1,axis2=2)
def ports(case):
    return [case+str(i) if i>1 or case!='balanced' else case for i in range(1,9)]
def matrix(case):
    names=ports(case)
    def constants(name):
        return {k:v for k,v in get(name).items() if k not in ('name','drive')}
    for j,n in enumerate(names):
        assert get(n)['drive']==j+1 and constants(n)==constants(names[0])
        assert np.array_equal(data(n,'f'),f*1e6)
    return np.stack([data(n).T for n in names],axis=-1)
def sweep():
    paths=sorted(Path('runs').glob('*/inputs.json'))
    with open('sweep.csv','w') as out:
        w=csv.writer(out)
        for i,p in enumerate(paths):
            a=get(p.parent.name)
            if not i:
                keys=list(a)
                w.writerow(keys+['min_MHz','min_dB','2402','2440','2480','worst_dB','worst_pair_dB','steps_used','elapsed_s','last_energy_dB'])
            S=data(a['name'])
            assert np.isfinite(S).all()
            j=a['drive']-1
            resp=db(S[j])
            log=(p.parent/'log').read_text()
            assert 'RESULT' in log
            steps,elapsed=re.search(r'Time for (\d+) iterations .*? : ([.\d]+) sec',log).groups()
            energy=re.findall(r'\(\s*(-?\s*[.\d]+)dB\)',log)[-1].replace(' ','')
            w.writerow([a[k] for k in keys]+[f[resp.argmin()],resp.min(),*resp[[302,340,380]],resp[band].max(),db(np.delete(S,j,0)[:,band]).max(),steps,elapsed,energy])
    print(len(paths),'completed full-wave runs')
def network(case):
    S=matrix(case)
    z=np.stack([data(n,'Z') for n in ports(case)],axis=1)
    D=diagonal(S)
    assert np.allclose(z,50*(1+D)/(1-D))
    with open(case+'.s8p','w') as out:
        print('! +Y toward bottom. Top 1 2 3, middle 4 vacant 5, bottom 6 7 8. Row-major.\n# MHz S RI R 50',file=out)
        for freq,mat in zip(f,S):
            for i,row in enumerate(mat):
                for j in (0,4):
                    print(freq if i==0 and j==0 else ' ',*(f'{v.real:.10g} {v.imag:.10g}' for v in row[j:j+4]),file=out)
    out=np.fromstring(' '.join(Path(case+'.s8p').read_text().splitlines()[2:]),sep=' ').reshape(-1,129)
    assert np.array_equal(out[:,0],f) and np.allclose((out[:,1::2]+1j*out[:,2::2]).reshape(S.shape),S,atol=1e-10)
    with open(case+'-ports.csv','w') as out:
        w=csv.writer(out)
        w.writerow(['MHz','drive','Sii_dB','RL_dB','VSWR','R_ohm','X_ohm'])
        for freq,r,zz in zip(f,D,z):
            for j,q in enumerate(r):w.writerow([freq,j+1,db(q),-db(q),(1+abs(q))/(1-abs(q)),zz[j].real,zz[j].imag])
    b=S[band];worst=db(diagonal(b))
    i,k=np.unravel_index(worst.argmax(),worst.shape)
    pair=db(b);pair[:,~mask]=-200
    l,m,n=np.unravel_index(pair.argmax(),pair.shape)
    good=(db(D).max(axis=1)<=-10)
    print(case,'max Sii dB',worst.max(),'port',k+1,f[band][i],'MHz')
    print('Worst pair dB',pair.max(),'ports',m+1,n+1,f[band][l],'MHz')
    print('All-port -10 dB intervals (MHz)',[(f[g[0]],f[g[-1]]) for g in np.split(np.flatnonzero(good),np.where(np.diff(np.flatnonzero(good))!=1)[0]+1) if g.size])
    print('Max reciprocity error',abs(b-b.swapaxes(1,2)).max(),'max singular value',np.linalg.svd(b,compute_uv=False).max())
    # Close all 7 idle ports in a common reflection phase. Each port is separately driven.
    rr=[]
    for rl in [17,14]:
        peak=-1e3
        for ph in range(0,360,5):
            g=10**(-rl/20)*np.exp(1j*np.deg2rad(ph))
            # T includes reflections at driven port. Undo just that termination.
            t=diagonal(np.linalg.solve(np.eye(8)-g*b,b))
            y=db(t/(1+g*t))
            peak=max(peak,y.max())
            for j in range(8):rr.append([rl,ph,j+1,y[:,j].max(),f[band][y[:,j].argmax()]])
        print('Idle RL',rl,'worst loaded Sii dB',peak)
    np.savetxt(case+'-off.csv',rr,delimiter=',',header='RL_dB,angle_deg,drive,worst_Sii_dB,MHz',comments='',fmt='%g')
if __name__=='__main__':
    for case in sys.argv[1:] or ['ring']:network(case)
    if not sys.argv[1:]:sweep()
