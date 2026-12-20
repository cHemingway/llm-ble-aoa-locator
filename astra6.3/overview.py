import print_fonts
from reportlab.pdfgen.canvas import Canvas
from reportlab.lib.colors import HexColor as col
from reportlab.lib.utils import simpleSplit
c=Canvas('overview.pdf',pagesize=(842,595));c.setTitle('Orbit 03   |   Integrated receiver review')
navy='#142F44';teal='#00796F';grey='#495F70'
def tx(x,y,t,size=11,color=navy,b=False):
 c.setFillColor(col(color));c.setFont('OrbitSans-Bold' if b else 'OrbitSans',size);c.drawString(x,y,t)
def para(x,y,t,width):
 for line in simpleSplit(t,'OrbitSans',11,width):
    tx(x,y,line,11,grey);y-=15
def page(i,title):
 tx(36,554,'ORBIT     /     03            BLUETOOTH DIRECTION RECEIVER',10,teal,True)
 tx(741,554,'0'+str(i)+'    /    03',10,teal,True)
 tx(36,507,title,26,navy,True)
 tx(36,23,'ENGINEERING PROTOTYPE     /     VERIFY STACK AND RF PERFORMANCE BEFORE ORDERING',9,teal,True)
def block(x,y,title,t,w=325):
 tx(x,y,title,13,teal,True);para(x,y-22,t,w)
page(1,'Eight patches on one board')
c.drawImage('mechanical/exploded.png',36,98,423,371)
block(485,447,'Central electronics','The ESP32-S3, buck converter and three RF switches occupy the empty centre on the ceiling side. USB-C and protection sit at the edge. The separate C3 bridge connects to J3.',306)
block(485,328,'156 mm PCB   /   170 mm case','Four layers, 52 mm pitch, 41 × 27.63 mm patches. The case is 19.6 mm deep. A 1.6 mm PETG face leaves 5 mm of air above the radiators.',306)
block(485,220,'USD 38.98 at five, estimated','The estimate rises to USD 43.98 with a bridge and jumper. The 1.6 mm four-layer green board targets Economic assembly. Confirm stack, tooling, USB processing and price.',306)
tx(37,74,'Assembly view    /    removable ceiling plate above the electronics',10,grey)
c.showPage()
page(2,'RF paths and component placement')
for x,f in [(36,'components'),(441,'patches')]:
 c.drawImage('hardware/'+f+'.png',x,125,350,350)
tx(36,104,'Ceiling side    /    all 57 placements',12,teal,True)
tx(441,104,'Room side    /    eight mask-covered patches',12,teal,True)
para(36,83,'Two switch stages per path. Calculated trace lengths range from 87.985 to 87.998 mm before component bodies.',360)
para(441,83,'Read the port numbering from the component side. The bottom render is a view from the opposite face.',358)
c.showPage()
page(3,'What the prototype establishes')
c.drawImage('mechanical/connector.png',36,203,337,295)
block(401,455,'Electrical checks passed','KiCad 9.0.2 reports zero ERC or DRC violations, unconnected pads and schematic mismatches. The CAM check confirms all eight patch sizes, positions, feed drills and plane clearances.',390)
block(401,349,'Antenna tuning remains open','All eight simulated ports meet the -10 dB target at 2410 to 2470 MHz. The worst reflection is -8.23 dB at 2480 MHz. The strongest coupling is -17.23 dB. Material sensitivity remains significant.',390)
block(401,235,'Receiver timing remains open','Three RMT lines select eight elements in 32 microseconds. Switch order and synthetic angles pass host checks. Test the sample epoch, gain and phase continuity on the S3 before depending on this architecture.',390)
block(36,120,'First bench sequence','Confirm pressed thickness and laminate data. Measure a coupon and sweep all switch states at J2 with the module disconnected. Then test a known tone, the assembled case and the backhaul. No positioning accuracy or update rate has been measured.',745)
c.showPage();c.save()
