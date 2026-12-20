import print_fonts
from reportlab.pdfgen.canvas import Canvas
from reportlab.lib.colors import HexColor as col
from reportlab.lib.utils import simpleSplit
import csv,json
tracks,pads,pours=json.load(open('hardware/copper.json'))
c=Canvas('bench.pdf',pagesize=(842,595));c.setTitle('Orbit 03   |   Regulator and LiteVNA')
navy='#142f44';teal='#00796f';grey='#495f70'
def text(x,y,t,size=11,color=navy,b=False,center=False):
 c.setFillColor(col(color));c.setFont('OrbitSans-Bold' if b else 'OrbitSans',size)
 (c.drawCentredString if center else c.drawString)(x,y,t)
def para(x,y,title,t,w=295):
 text(x,y,title,13,teal,True)
 for line in simpleSplit(t,'OrbitSans',11,w):
    y-=16;text(x,y,line,11,grey)
def page(t,i):
 text(35,553,'ORBIT     /     03             ENGINEERING NOTES',10,teal,True)
 text(743,553,'0%d    /    02'%i,10,teal,True)
 text(35,510,t,24,navy,True)
colors=dict(VBUS='#ae5425',GND='#176e86',LX='#c1264f',FB='#6746a5')
colors['3V3']=teal
def copper(xo,yo,x0,y0,w,h,s,rf=False):
 def xy(x,y):return xo+(x-x0)*s,yo+(y0+h-y)*s
 c.saveState()
 path=c.beginPath();path.rect(xo,yo,w*s,h*s);c.clipPath(path,stroke=0)
 c.setFillColor(col('#f1f5f7'));c.rect(xo,yo,w*s,h*s,stroke=0,fill=1)
 def color(n):
    a=col(colors.get(n,'#d39836' if n.startswith('ANT') else '#677986'))
    c.setFillColor(a);c.setStrokeColor(a)
 for p in pours:
    color('GND');q=c.beginPath();q.moveTo(*xy(*p[0]))
    for v in p[1:]:q.lineTo(*xy(*v))
    q.close();c.drawPath(q,stroke=0,fill=1)
 c.setLineCap(1)
 for n,a,b,d,hole,layer in tracks:
    if hole or layer!='F.Cu':continue
    color(n);c.setLineWidth(d*s);c.line(*xy(*a),*xy(*b))
 for r,num,n,(x,y),(u,v) in pads:
    if r.startswith('AE'):continue
    color(n);a,b=xy(x,y);c.setStrokeColor(col('#ffffff'));c.setLineWidth(.42)
    c.roundRect(a-u*s/2,b-v*s/2,s*u,s*v,min(s*u/6,s*v/6),fill=1)
    if r=='U3':text(a,b-2.5,{'1':'EN','2':'GND','3':'SW','4':'VIN','5':'FB'}[num],7,'#ffffff',True,True)
 for n,a,b,d,hole,layer in tracks:
    if hole:
        color(n);c.circle(*xy(*a),d*s/2,stroke=0,fill=1);c.setFillColor(col('#ffffff'));c.circle(*xy(*a),hole*s/2,stroke=0,fill=1)
 if not rf:
    for n,a,b,d,hole,layer in tracks:
        if layer=='In2.Cu' and n=='3V3' and d==.2:
            c.setStrokeColor(col('#edba43'));c.setLineWidth(2.5);c.setDash(3,3);c.line(*xy(*a),*xy(*b))
    labels=[(90,50.2,'L1'),(86.9,54,'C12'),(93.1,54,'C13'),(95.2,54,'C14'),(87.94,56.75,'R10'),(87.94,58.15,'R9'),(90,52.95,'U3')]
 else:
    labels=[]
    for ref,p in json.load(open('hardware/parts.json')).items():
        if ref.startswith('C') and (p['dnp'] or p['value'].startswith('22p')) and abs(p['x']-x0-w/2)<5:
            labels.append((p['x'],p['y']+(-1.12 if p['y']<88 else 1.12) if p['dnp'] else p['y'],ref))
    labels.append((x0+w/2,88,'U4' if x0<80 else 'U5'))
 for x,y,t in labels:
    a,b=xy(x,y);c.setFillColor(col('#ffffff'));c.roundRect(a-10,b-5,20,10,2,stroke=0,fill=1);text(a,b-3,t,8,navy,True,True)
 c.restoreState()
page('TLV62569DBV    /    top copper and sense return',1)
copper(36,110,84.5,48.35,13.4,11.45,32)
for x,n in zip([36,118,204,280,365],['VBUS','GND','LX','FB','3V3']):
 c.setFillColor(col(colors[n]));c.rect(x,81,11,11,fill=1,stroke=0);text(x+17,82,n,10)
text(36,59,'KiCad copper, simplified lands. Dashed gold shows the In2 sense path only.',10,grey)
para(494,458,'01    Input current loop','C12 sits by pin 4. Two vias next to C12 and two under U3 connect their shared copper to In1 ground. EN has a separate branch. The long USB supply run is now 0.72 mm wide.')
para(494,333,'02    Switching loop','L1 faces SW. The compact 0.63 mm link feeds L1, then 1.18 mm copper runs to C13 and C14 on the output side. Power leaves the bank to the right.')
para(494,225,'03    Sense path','R9 samples at C13 through In2 behind a ground plane. R10 returns to the local pour. The FB node stays below U3, clear of SW. Check ripple and transients with a short ground spring.')
para(494,104,'TI design reference','TLV62569, SLVSDG1C, page 13, sections 10.1 and 10.2, Figure 20. Adapted for two output capacitors and separate EN routing.')
c.showPage()
page('LiteVNA    /    static port and tuning map',2)
text(36,470,'U4    /    left bank',12,teal,True);text(246,470,'U5    /    right bank',12,teal,True)
for x,mid in [(36,60),(246,96)]:copper(x,228,mid-5.5,81.5,11,13,17.6,True)
text(36,209,'Component side, USB up. Gold traces lead to the patches.',10,grey)
for j,row in enumerate([['Port','40 38 39','Switch','Series','Shunt']]+[[r['AE'],'   '.join(r['GPIO'+n] for n in ('40','38','39')),r['bank']+' / '+r['throw'],'C'+str(i if i<5 else i+13),'C'+str(i+5 if i<5 else i+17)] for r in sorted(csv.DictReader(open('hardware/timing.csv')),key=lambda r:r['AE']) for i in [int(r['AE'])]]):
 y=460-j*28
 if j%2:c.setFillColor(col('#eef5f6'));c.rect(467,y-7,336,25,stroke=0,fill=1)
 for x,v in zip([478,536,620,690,755],row):text(x,y,v,11,teal if not j else navy,not j)
para(36,172,'Connect at J2','Remove the jumper to U1 with power off. Use LiteVNA port 1, a calibrated SMA cable and an SMA to U.FL pigtail. Keep the pigtail fixed. Load the static firmware and power via J1. Reset starts on AE1. Tap BOOT to advance. Wait for the LED count to finish.',364)
para(438,172,'Start with all eight shunts open','Save complex S1P sweeps for each path. Leave a DC block in every series position. Fit one shunt at a time with power off and sweep again. A measurement through two switches includes their loss and reflections. See docs/LiteVNA.md for calibration and fitting.',366)
c.showPage();c.save()
