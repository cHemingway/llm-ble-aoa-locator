"""Check CAM as well as actual board with KiCad's geometry API."""
import pcbnew as k,numpy as np,re,json
from pathlib import Path
b=k.LoadBoard('Orbit.kicad_pcb')
g=Path('fab/gerbers')
copper=(g/'Orbit-B_Cu.gbl').read_text()
drills=(g/'Orbit-PTH.drl').read_text().split('\nT4\n')[1].split('\nT')[0]
plane=(g/'Orbit-In1_Cu.g1').read_text()
points=np.array([(int(x),-int(y)) for x,y in re.findall(r'X(-?\d+)Y(-?\d+)D01',plane)])/1e6
for a in range(1,9):
 i=a
 d=json.load(open('../em/runs/ring%d/inputs.json'%i))
 assert d['drive']==i and d['n']==3 and d['board']==156
 j=i-1+int(i>=5)
 x=78+(j%3-1)*d['pitch'];y=78+(j//3-1)*d['pitch']
 m=b.FindFootprintByReference('AE'+str(a))
 metal,feed=sorted(list(m.Pads()),key=lambda p:p.GetDrillSize().x)
 assert np.allclose(k.ToMM(metal.GetSize()),[d['W'],d['L']]) and metal.IsOnLayer(k.B_Cu)
 assert np.allclose(k.ToMM(metal.GetPosition()),[x,y])
 assert np.allclose(k.ToMM(feed.GetPosition()),[x,y+d['feed']])
 assert feed.GetDrillSize().x==350000
 assert f"R,{d['W']:.6f}X{d['L']:.6f}*" in copper and f"X{int(x*1e6)}Y-{int(y*1e6)}D03*" in copper
 assert 'T4C0.350' in (g/'Orbit-PTH.drl').read_text() and f"X{x}Y-{y+d['feed']:.2f}" in drills
 q=points-[x,y+d['feed']];r=np.linalg.norm(q,axis=1)
 assert .54<r.min()<.6
 print('AE',a,'centre',x,y,'W L',d['W'],d['L'],'feed y',y+d['feed'],'plane radius at nearest Gerber vertex',r.min())
assert abs(1.065+.2104+.0152-d['h'])<1e-6 and d['wall']==1.6 and d['gap']==5
print('PASS for dimensions, spacing, drill and feed centres. EM aperture is a discretised square, PCB circular. Plane inset and rear stack features differ. See RF notes.')
