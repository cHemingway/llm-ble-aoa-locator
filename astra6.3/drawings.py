import print_fonts
from reportlab.pdfgen.canvas import Canvas
from reportlab.lib.colors import HexColor
import json,math,csv
data=json.load(open('hardware/parts.json'))
ink='#18334b';teal='#007767';light='#deefeb';grey='#476278';gold='#ffda94'
c=Canvas('drawings.pdf',pagesize=(842,595))
def col(fill='white',line=ink,width=.75):
 c.setFillColor(HexColor('#ffffff' if fill=='white' else fill));c.setStrokeColor(HexColor(line));c.setLineWidth(width)
def txt(x,y,s,size=10,color=ink,bold=False,center=False):
 c.setFillColor(HexColor(color));c.setFont('OrbitSans-Bold' if bold else 'OrbitSans',size)
 (c.drawCentredString if center else c.drawString)(x,y,s)
def title(i,t):
 col();txt(30,552,t,21,ink,True);txt(683,553,'ORBIT    /    REV 03    /    '+str(i),10,teal,True);c.line(30,536,812,536)
 c.line(30,36,812,36);txt(30,20,'ENGINEERING SAMPLE     /     All dimensions in mm     /     Do not scale drawing     /     Review before fabrication',9,grey)
def notes(x,y,rows):
 for row in rows:
    ishead=row.startswith('#')
    txt(x,y,row.lstrip('#'),11 if ishead else 10,teal if ishead else ink,ishead);y-=17
def dim(x,y,X,Y,s):
 col(line=teal);c.line(x,y,X,Y)
 if y==Y:
    for i in (x,X):c.line(i,y-4,i,y+4)
    txt((x+X)/2,y+4,s,9,teal,True,True)
 else:
    for i in (y,Y):c.line(x-4,i,x+4,i)
    c.saveState();c.translate(x-4,(y+Y)/2);c.rotate(90);txt(0,0,s,9,teal,True,True);c.restoreState()
title('M1','Ceiling receiver    /    shell and plate')
s=2.16;x=72;y=98;w=170*s
col();c.roundRect(x,y,w,w,10*s,fill=1);c.roundRect(x+2.4*s,y+2.4*s,w-4.8*s,w-4.8*s,7.6*s)
dim(x,488,x+w,488,'170 square    /    R10');dim(47,y+11*s,47,y+159*s,'148 centres')
for a in (11,159):
 for b in (11,159):
    c.circle(x+a*s,y+b*s,3.6*s);c.circle(x+a*s,y+b*s,1.25*s)
dim(x+11*s,78,x+159*s,78,'148 centres    /    4 × Ø2.50 pilot')
col(light,teal)
for a in (2.8,163.6):c.rect(x+a*s,y+41.5*s,3.6*s,87*s,fill=1)
for b in (50,120):c.circle(x+w/2,y+b*s,2.3*s,fill=1)
for a in (57,67):c.rect(x+(a-1.2)*s,y+163*s,2.4*s,4*s,fill=1)
dim(x+w/2+17,y+50*s,x+w/2+17,y+120*s,'70 plate holes')
c.rect(x+54*s,y+167.6*s,16*s,2.4*s,fill=1)
txt(x+56*s,y+150*s,'USB',9,teal,True)
txt(75,510,'PLAN     /    open shell, mounting plate features in green',10,teal,True)
notes(470,508,['#Origin at centre, +Y towards USB','Base 1.6   /   walls 2.4   /   seam at 16.8','Board underside at 6.6, copper faces room','4 × bosses Ø7.2, height 5.0 from inner face','Ø2.5 blind pilots to z = 2.0, tap M3 carefully','USB window 16 × 9.6 at x = -23, z = 9.9','Side holes Ø2.9 at y = ±30, z = 13.4 on both X walls','','#Plate on ceiling','170 square, thickness 2.8, 2 × Ø4.6 through','Skirts 87 × 3.6 × 6.8 at x = ±80.4','Pilot Ø2.05 for side screws, radial fit gap 0.4','Tie slots 4 × 2.4 on 10 centres, flush recess 1 deep','','#USB wall viewed through the case'])
col();c.rect(487,125,289,33.32);c.line(487,153.56,776,153.56);c.rect(487+54*1.7,125+5.1*1.7,27.2,16.32);dim(790,125,790,158.32,'19.6');dim(487,108,578.8,108,'54');dim(578.8,108,606,108,'16')
txt(482,74,'Room below   /   status aperture 2.4 × 1.5 at x = -17.5',9,grey)
c.showPage()
title('F1','Fabrication    /    patch geometry')
s=2.51;x=67;y=83;col();c.rect(x,y,156*s,156*s);dim(x,497,x+156*s,497,'156.00');dim(47,y,47,y+156*s,'156.00')
for ref,p in data.items():
 if not ref.startswith(('H','AE')):continue
 a=x+s*p['x'];b=y+s*(156-p['y']);col(light,teal)
 if ref.startswith('H'):c.circle(a,b,1.6*s);continue
 c.rect(a-20.5*s,b-13.815*s,s*41,s*27.63,fill=1);c.circle(a,b-9.35*s,2,fill=1)
 txt(a,b,ref,11,teal,True,True)
dim(x+26*s,60,x+78*s,60,'52 pitch X and Y')
notes(485,506,['#B.Cu seen through the board from F.Cu','Viewed from the electronics side, Y increases down.','Each patch 41.00 × 27.63, long edge along X.','Probe centred on X and +9.35 on Y.','PTH Ø0.35, land Ø0.75. See RF sheet for DC blocks.','4 × NPTH Ø3.20, 4.00 from each adjacent edge.','','#Requested stack    /    nominal 1.60','F.Cu     0.035             components and microstrip','7628     0.21040         reference dielectric','In1       0.0152           ground','FR-4     1.065             core','In2       0.0152           restricted crossovers','7628     0.21040         prepreg','B.Cu     0.035             printed patches','','#Finish and acceptance','Green mask both sides, ENIG. No added copper','balancing, order mark or legends in radiator field.','Confirm stack before CAM. Request coupon for','0.36 microstrip over In1. Do not scale artwork.','Drill and route to supplied Excellon and Edge.Cuts.'])
c.showPage()
title('A1','Assembly    /    component side')
# scaled focal view, XY datum at PCB upper left
s=7.1
for ref,p in data.items():
 if ref.startswith(('H','AE')):continue
 if p['y']<40:continue
 a=169+(p['x']-44)*s;b=512-(p['y']-42)*s
 w,h={'U1':(18,19.2),'U2':(1.6,1.6),'U4':(1.6,1.6),'U5':(1.6,1.6),'J1':(8.94,7.35),'J2':(3.2,3.8),'J3':(2.54,10.16),'SW1':(5,3.4),'SW2':(5,3.4),'L1':(3,3),'D1':(3,3),'U3':(3,3)}.get(ref,(1.5,1))
 if ref=='J3':a+=3.81*s
 if abs(p['angle'])%180==90:w,h=h,w
 col(gold if p['dnp'] else light,teal,.55);c.rect(a-w*s/2,b-h*s/2,w*s,h*s,fill=1)
 txt(a,b-2,ref,6.4 if w<4 else 10,ink,True,True)
 if ref in ('U1','U2','U3','U4','U5','D2'):
    ang=math.radians(p['angle']);dx=-.38;dy=.37 if ref!='D2' else 0
    c.circle(a+w*s*(dx*math.cos(ang)-dy*math.sin(ang)),b+h*s*(dx*math.sin(ang)+dy*math.cos(ang)),1.5,fill=1)
txt(44,111,'USB edge group     /     J1, D1, R5 and R6 shown in layer plots and placement schedule. Orange parts are omitted.',10,teal,True)
txt(44,86,'Dots indicate approximate pin 1 or D2 cathode. Use the land pattern and verify rotations in the placement viewer.',10)
txt(44,64,'Connect J2 to the antenna jack on U1 with a short 50 ohm jumper after reflow. J3 pin 1 is at the left.',10)
c.showPage()
title('A2','Assembly    /    placement schedule')
for j,(ref,p) in enumerate((q for q in data.items() if not q[0].startswith(('AE','H')))):
 if j==50:c.showPage();title("A3","Assembly    /    placement schedule continued")
 a=38+396*((j//25)%2);b=478-16*(j%25)
 if j%25==0:
    for i,t in enumerate(['ID','Part','X','Y','CCW','Fit']):txt(a+[0,40,196,241,286,330][i],502,t,9,teal,True)
 for i,t in enumerate([ref,p['value'],f"{p['x']:.2f}",f"{p['y']:.2f}",str(p['angle']),'DNP' if p['dnp'] else ('pad' if ref.startswith('TP') else 'yes')]):txt(a+[0,40,196,241,286,330][i],b,t,8.4,ink,not i)
txt(36,59,'XY here uses the top-left drawing datum with Y down. CPL uses the lower-left datum with Y up. All assembly is on F.Cu.',10,grey)
c.showPage();c.save()
