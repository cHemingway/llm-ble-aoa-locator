import csv,re,json
from tempfile import TemporaryDirectory
from fit import *
root=Path(__file__).resolve().parents[2]
static=(root/'software/vna/main/static.c').read_text()
m=re.search(r'state\[8\] = \{([\d,]+)\}',static)
bits=list(map(int,m[1].split(',')))
parts=json.loads((root/'hardware/parts.json').read_text())
with (root/'hardware/timing.csv').open() as f:
    for r in csv.DictReader(f):
        i=int(r['AE'])
        assert bits[i-1]==int(''.join(r['GPIO'+n] for n in ('40','38','39')),2)
        assert parts['C'+str(i+5 if i<5 else i+17)]['pins']=={'1':'ANT'+str(i),'2':'GND'}
        assert parts['C'+str(i if i<5 else i+13)]['pins']=={'1':'RF'+str(i),'2':'ANT'+str(i)}
print('Static selector verified for all eight branches. Synthetic measurements follow.')
with TemporaryDirectory() as d:
    specs=[]
    f=np.arange(2390.,2491.)
    for x,kind in zip((0,.5,1.5,1.),('RI','MA','DB','RI')):
        y=1+1j*((f-2440)/60+2*np.pi*f*1e-6*50*(x-.8))
        g=.025+.82*np.exp(-1j*f/50)*(1-y)/(1+y)
        p=Path(d)/f'{x}.s1p'
        a,b=(g.real,g.imag) if kind=='RI' else (abs(g) if kind=='MA' else 20*np.log10(abs(g)),np.angle(g,deg=True))
        np.savetxt(p,np.c_[f*1e6,a,b],header='# HZ S '+kind+' R 50',comments='')
        assert np.allclose(read(p)[1],g)
        specs.append(str(x)+'='+str(p))
    compare(specs[:3],specs[-1])
    try:fit([0,.5,1.5],[g,g,g])
    except ValueError:pass
    else:raise AssertionError('Coincident sweeps accepted')
