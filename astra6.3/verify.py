from pathlib import Path
import json,re,csv,zipfile,hashlib,numpy as np
h=Path('hardware')
for name in ('drc','parity','erc','geometry'):
 s=(h/(name+'.txt')).read_text()
 if name=='erc':assert 'Errors 0  Warnings 0' in s
 elif name=='geometry':assert 'PASS' in s
 else:assert all('Found 0 '+k in s for k in ['DRC violations','unconnected pads','Footprint errors'])
for path in re.findall(r'\$\{KIPRJMOD\}/(models/[^"]+)',(h/'Orbit.kicad_pcb').read_text()):assert (h/path).exists()
for part in json.load(open(h/'parts.json')).values():assert (h/'Orbit.pretty'/(part['fp']+'.kicad_mod')).exists()
with zipfile.ZipFile(h/'fab/Orbit-engineering.zip') as z:
 assert not z.testzip()
 assert len(z.namelist())==13
 for f in z.namelist():assert z.read(f)==(h/'fab/gerbers'/f).read_bytes()
bom=list(csv.DictReader(open(h/'fab/BOM.csv',encoding='utf-8-sig')))
placed=list(csv.DictReader(open(h/'fab/CPL.csv',encoding='utf-8-sig')))
assert sorted(r['Designator'] for r in placed)==sorted(i for r in bom for i in r['Designator'].split(','))
print('KiCad reports clean, library and model paths found. CAM bytes match outputs.',len(bom),'BOM lines,',len(placed),'placements')
assert len(placed)==57 and len(bom)==24
parts=json.load(open(h/'parts.json'))
for row in placed:
 p=parts[row['Designator']]
 assert not p['dnp'] and row['Layer']=='Top'
 for k,v in [('Mid X',p['x']),('Mid Y',156-p['y'])]:
    assert abs(float(row[k].removesuffix('mm'))-v)<0.0001,(row,k,v)
print('All fitted XY coordinates match the board inventory.')
em=Path('em')
cases=list((em/'runs').iterdir());assert len(cases)==12
for p in cases:
 assert 'RESULT' in (p/'log').read_text()
 assert np.isfinite(np.load(p/'ports.npz')['S']).all()
co=np.load(em/'manifold.npz')['co']
assert co.shape==(3,37,37,8) and np.allclose(co[:,0],co[:,0,:1])
f=np.fromstring(' '.join((em/'ring.s8p').read_text().splitlines()[2:]),sep=' ').reshape(701,129)
assert np.array_equal(f[:,0],np.arange(2100,2801))
z=f[:,1::2]+1j*f[:,2::2]
for j in range(8):
 a=np.load(em/f'runs/ring{j+1}/ports.npz')
 assert np.allclose(z.reshape(-1,8,8)[:,:,j],a['S'].T)
print('12 finite solver outputs. All 701 eight-port matrices agree with original excitations. Boresight invariant.')
out=json.load(open('mechanical/clearances.json'))
assert out['roof_min']>4 and out['skirt_min']>.59 and out['head_min']>1.6
assert all(out[k]==0 for k in ['plug_shell_common','plug_plate_common','plate_shell_common'])
print('STEP bounds and three enclosure and plug intersections pass.')
html=Path('analysis/Orbit.html').read_text()
assert all(x in html for x in ('Median 3D','38.98','43.98','data:image/png')) and 'Traceback' not in html
print('HTML contains the default numerical results and plots.')
assert 'revision 03' in html and '27.63 mm' in html and 'MarimoException' not in html
pcb=(h/'Orbit.kicad_pcb').read_text()
assert '(thickness 1.6)' in pcb and '(thickness 1.065)' in pcb
tracks,pads,pours=json.load(open(h/'copper.json'))
assert len(pours)==1
assert all(layer=='F.Cu' and not drill for n,a,b,w,drill,layer in tracks if n in ['LX','FB'])
assert sum(85<x<96 and 53<y<57 and drill>0 and n=='GND' for n,(x,y),b,w,drill,layer in tracks)==7
assert any(n=='3V3' and w==1.18 for n,a,b,w,d,l in tracks)
assert any(n=='VBUS' and w==.72 for n,a,b,w,d,l in tracks)
for folder in (em/'runs').glob('ring*'):
    q=json.load(open(folder/'inputs.json'))
    assert q['h']==1.2906 and q['L']==27.63 and q['er']==4.56
assert 'PASS host mock' in Path('software/vna/host.log').read_text()
assert 'Holdout max complex residual 0.0000' in Path('software/vna/test.log').read_text()
assert out['roof_min']>5.2 and out['head_min']>2.
print('Stack, buck copper, embedded panel inputs, STEP clearances and LiteVNA host checks pass.')
