import json,uuid,re
from pathlib import Path
def uid(s):return str(uuid.uuid5(uuid.NAMESPACE_URL,'https://local.invalid/aoa/'+s))
parts=json.load(open('parts.json'))
root=uid('root')
names={'U1':'GND 3V3 EN IO4 IO5 IO6 IO7 IO15 IO16 IO17 IO18 IO8 IO19 IO20 IO3 IO46 IO9 IO10 IO11 IO12 IO13 IO14 IO21 IO47 IO48 IO45 IO0 IO35 IO36 IO37 IO38 IO39 IO40 IO41 IO42 RXD0 TXD0 IO2 IO1 GND EP','U2':'GND RFC GND GND RF4 GND RF3 VC1 VC2 VDD GND RF2 GND RF1 EP','U3':'EN GND SW VIN FB','D1':'IO1 GND IO2 IO2 VBUS IO1','D2':'K A','J2':'RF GND','J3':'3V3 TX1 RX1 GND'}
# Schematic coordinates in steps of 1.27 mm, Y positive down.
def q(a):return f'{a*1.27:.4f}'
def xy(x,y):return q(x)+' '+q(y)
def fx(size=1.27,hidden=False,align='',color='',bold=False):
 return f'(effects (font (size {size} {size})'+(' (bold yes)' if bold else '')+(f' (color {color} 1)' if color else '')+')'+(f' (justify {align})' if align else '')+(' (hide yes)' if hidden else '')+')'
def prop(k,v,x,y,hide=False,align='',size=1.27):
 return f'(property "{k}" "{v}" (at {xy(x,y)} 0) {fx(size,hide,align)})'
draw=[];lib={};placed=set();power_count=0
def put(s):draw.append(s+'\n')
def note(x,y,s,size=1.32,bold=False):
 col='25 84 99' if bold else '72 84 99'
 put(f'(text "{s}" (exclude_from_sim no) (at {xy(x,y)} 0) {fx(size,False,"left",col,bold)} (uuid "{uid(str((x,y,s)))}"))')
def heading(x,y,w,s):
 note(x,y,s,1.95,True)
 put(f'(polyline (pts (xy {xy(x,y+3)}) (xy {xy(x+w,y+3)})) (stroke (width 0.25) (type default) (color 99 148 154 1)) (fill (type none)) (uuid "{uid(s)}"))')
def wire(*path):
 for a,b in zip(path,path[1:]):
    if a==b:continue
    assert a[0]==b[0] or a[1]==b[1],(a,b)
    put(f'(wire (pts (xy {xy(*a)}) (xy {xy(*b)})) (stroke (width 0.254)(type default)) (uuid "{uid(str((a,b)))}"))')
def dot(x,y):
 put(f'(junction (at {xy(x,y)}) (diameter 0) (color 0 0 0 0) (uuid "{uid("dot"+str((x,y)))}"))')
def tag(x,y,s,left=False):
 put(f'(global_label "{s}" (shape bidirectional) (at {xy(x,y)} {180 if left else 0}) {fx(1.14,False,"right" if left else "left")} (uuid "{uid(str((s,x,y)))}"))')
def line(*pts,fill='none',w=.254):
 return '(polyline (pts '+' '.join('(xy '+xy(x,-y)+')' for x,y in pts)+f') (stroke (width {w}) (type default)) (fill (type {fill})))'
def rect(x,y,a,b,fill='background'):
 return f'(rectangle (start {xy(x,-y)}) (end {xy(a,-b)}) (stroke (width 0.254) (type default))(fill(type {fill})))'
def circle(x,y,r,fill='none'):
 return f'(circle (center {xy(x,-y)}) (radius {q(r)}) (stroke (width 0.254) (type default)) (fill (type {fill})))'
def pin(n,x,y,d,length=3,name='~',kind='passive'):
 return (str(n),x,y,dict(R=0,L=180,U=90,D=270)[d],length,name,kind)
def sym(ref,x,y,typ,body,pins,rx,ry,align='',hide=False,pwr=''):
 power=bool(pwr)
 if not power:
    assert ref not in placed;placed.add(ref)
    p=parts[ref];v=p['value'];fp='Orbit:'+p['fp'];pref=re.sub('[0-9]','',ref)
    assert set(a[0] for a in pins)==set(p['pins']),ref
 else:v=pwr;fp='';pref='#FLG' if pwr=='PWR_FLAG' else '#PWR'
 sp='';ps=''
 for n,px,py,ang,l,nm,k in pins:
    sp+=f'(pin {k} line (at {xy(px,-py)} {ang}) (length {q(l)}) (name "{nm}" {fx(1.15)}) (number "{n}" {fx(1.05)}))'
    ps+=f'(pin "{n}" (uuid "{uid(ref+":"+n)}"))'
    if not power and not p['pins'][n]:
        put(f'(no_connect (at {xy(x+px,y+py)}) (uuid "{uid("NC"+ref+n)}"))')
 style=('(power)' if power and pwr!='PWR_FLAG' else '')+('(pin_numbers (hide yes)) (pin_names (offset 0) (hide yes))' if hide else '(pin_names (offset 1.016))')
 item=f'(symbol "Orbit:{typ}" {style} (exclude_from_sim no)(in_bom yes)(on_board yes) {prop("Reference",pref,0,5,power)} {prop("Value",typ,0,3)} {prop("Footprint","",0,0,True)} (symbol "{typ}_0_1" {body}) (symbol "{typ}_1_1" {sp}))\n'
 if typ in lib:assert item==lib[typ],typ
 lib[typ]=item
 props=prop('Reference',ref,x+rx,y+ry,power,align)+prop('Value',v,x+rx,y+ry+(0 if power else 1.85),False,align,1.16)+prop('Footprint',fp,x,y,True)
 dnp='yes' if not power and p['dnp'] else 'no'
 put(f'(symbol (lib_id "Orbit:{typ}") (at {xy(x,y)} 0) (unit 1) (exclude_from_sim no)(in_bom yes)(on_board yes)(dnp {dnp}) (uuid "{uid(ref)}") {props} {ps} (instances (project "Orbit" (path "/{root}" (reference "{ref}") (unit 1)))))')
def power(x,y,s='3V3'):
 global power_count
 power_count+=1;g=s=='GND'
 body=line((0,0),(0,1),(1.1,1),(0,2),(-1.1,1),(0,1)) if g else line((0,0),(0,-2))+line((-.8,-1),(0,-2),(.8,-1))
 sym('#PWR%03d'%power_count,x,y,s,body,[pin(1,0,0,'D' if g else 'U',0,'~','power_in')],0,3.1 if g else -3.2,hide=True,pwr=s)
def flag(i,x,y):
 body=line((0,-1),(-1.6,-1.8),(0,-2.6),(1.6,-1.8),(0,-1))
 sym('#FLG%03d'%i,x,y,'PWR_FLAG',body,[pin(1,0,0,'U',1,'~','power_out')],0,-4,hide=True,pwr='PWR_FLAG')
def ground(x,y):power(x,y,'GND')
def passive(ref,x,y,vert=False,rev=False):
 symtype=ref.rstrip('0123456789')
 def tr(a,b):return (b,a) if vert else (a,b)
 def drawline(*points,**kw):return line(*(tr(*p) for p in points),**kw)
 reach=2
 if symtype=='R':
    body=rect(*tr(-2,-.78),*tr(2,.78),'none')
 elif symtype=='C':
    reach=.48;body=''.join(drawline((j,-1.5),(j,1.5),w=.45) for j in [-.48,.48])
 elif symtype=='L':
    body=''.join(f'(arc (start {xy(i,0)}) (mid {xy(i+.5,.64)}) (end {xy(i+1,0)}) (stroke (width 0.24) (type default)) (fill (type none)))' for i in range(-2,2))
 elif symtype=='FB':
    body=rect(-1.5,-.65,1.5,.65,'none')+line((-2,0),(2,0))+line((-.6,1.3),(.6,-1.3))
 elif symtype=='SW':
    body=circle(0,-1.8,.2)+circle(0,1.8,.2)+line((0,1.6),(-1.2,-1.5))+line((-.68,0),(-1.9,0))+line((-1.9,-1),(-1.9,1))
 elif symtype=='D':
    reach=1
    body=line((-1,-1),(-1,1),(1,0),(-1,-1),fill='outline')+line((1,-1),(1,1))
    for i in [0,1.15]:
        body+=line((i-.25,-1.45),(i+.7,-2.45),(i+.65,-1.86))+line((i+.7,-2.45),(i+.1,-2.42))
 pins=[pin(2 if rev else 1,*tr(-4,0),'D' if vert else 'R',4-reach),pin(1 if rev else 2,*tr(4,0),'U' if vert else 'L',4-reach)]

 sym(ref,x,y,symtype+('_V' if vert else '_H')+('_rev' if rev else ''),body,pins,2 if vert else 0,-1 if vert else (-5.6 if symtype=='D' else -4.1),'left' if vert else '',True)
def tp(i,x,y):
 sym('TP'+str(i),x,y,'TestPoint',circle(0,-1.6,.6),[pin(1,0,0,'U',1)],1.5,-2.3,'left',True)
def block(ref,x,y,w,h,loc):
 pins=[]
 for num,side,offset,name,kind in loc:
    dx,dy={'L':(-3,offset),'R':(w+3,offset),'T':(offset,-3),'B':(offset,h+3)}[side]
    pins.append(pin(num,dx,dy,dict(L='R',R='L',T='D',B='U')[side],3,name,kind))
 body=rect(0,0,w,h)
 if ref=='J1':
    # Keep unused pad net names stable while showing SBU functions on the symbol.
    for i in range(2):body+=f'(text "SBU{i+1}" (at {xy(23,-40-2*i)} 0) {fx(1.15,align="right")})'
 sym(ref,x,y,ref+'_unit',body,pins,0,-4.4,'left')
def side(ids,which,offsets,labels,kind='passive'):
 return [(n,which,off,label,kind) for n,off,label in zip(ids,offsets,labels)]
def bus(x,ys,xpin):
 for y in ys:wire((xpin,y),(x,y))
 wire(*[(x,y) for y in ys])
 for y in ys[1:-1]:dot(x,y)
def rail(xs,y,ypin):
 for x in xs:wire((x,ypin),(x,y))
 wire(*[(x,y) for x in xs])
 for x in xs[1:-1]:dot(x,y)
heading(15,15,140,'01    USB-C input and data protection')
# Connector pins grouped by function, with distinct physical pin numbers.
j=side(['A4','A9','B4','B9'],'R',[3,5,7,9],['VBUS']*4)
j+=side(['A7','B7','A6','B6','A5','B5','A8','B8'],'R',[15,17,24,26,32,36,40,42],['D−','D−','D+','D+','CC1','CC2','~','~'])
j+=side(['A1','A12','B1','B12','S1'],'B',[2,5,8,11,14],['GND']*4+['SH'])
j=[(*a[:-1],'power_out' if a[0] in ['A4','A1'] else a[-1]) for a in j]
block('J1',18,26,24,45,j)

rail([20,23,26,29,32],77,74);ground(26,77)
bus(51,[29,31,33,35],45);wire((51,29),(51,25));dot(51,29);power(51,25,'VBUS')
tp(5,60,27);wire((51,31),(60,31),(60,27))
wire((45,41),(51,41),(58,41),(72,41));wire((45,43),(51,43),(51,41));dot(51,41)
wire((45,50),(51,50),(58,50),(72,50));wire((45,52),(51,52),(51,50));dot(51,50)
for x,y,s in [(58,41,'USB_N'),(58,50,'USB_P')]:
 wire((x,y),(x,y-3));dot(x,y);tag(x,y-3,s)
block('D1',75,34,18,20,side([1,3],'L',[7,16],['I/O1','I/O2'])+side([6,4],'R',[7,16],['I/O1','I/O2'])+[(5,'T',14,'VBUS','power_in'),(2,'B',9,'GND','power_in')])
wire((89,31),(89,25));power(89,25,'VBUS')
wire((84,57),(84,60));ground(84,60)
for i,y,s in [(7,41,'DM'),(8,50,'DP')]:
 passive('R'+str(i),113,y)
 wire((96,y),(100,y),(109,y));wire((100,y),(100,y-3));dot(100,y);tag(100,y-3,'USB_N' if i==7 else 'USB_P');wire((117,y),(131,y));tag(131,y,s)
for i,x,y in [(5,58,58),(6,69,62)]:
 passive('R'+str(i),x,69,True);wire((45,y),(x,y),(x,65));wire((x,73),(x,77));ground(x,77)
 wire((x,y),(x+4,y));dot(x,y);tag(x+4,y,'CC'+str(i-4))
note(95,66,'USB 2.0 full speed   /   native Serial-JTAG',1.43,True)
note(95,70,'DM to GPIO19, DP to GPIO20. Fit both CC pull-downs.')
note(95,74,'Use a dedicated 5 V source for dual-radio tests.')
heading(166,15,149,'02    3.3 V synchronous buck')
block('U3',197,35,20,21,[(4,'L',4,'VIN','power_in'),(1,'L',13,'EN','input'),(3,'R',4,'SW','output'),(5,'R',15,'FB','input'),(2,'B',10,'GND','power_in')])
power(174,31,'VBUS');wire((174,31),(174,39),(187,39),(194,39));wire((187,39),(187,48),(194,48));dot(187,39)
passive('C12',174,51,True);wire((174,39),(174,47));dot(174,39);wire((174,55),(174,66));ground(174,66)
wire((207,59),(207,66));ground(207,66)
passive('L1',241,39);wire((220,39),(226,39),(237,39));wire((226,39),(226,34));tag(226,34,'LX');dot(226,39)
wire((245,39),(260,39),(277,39),(293,39),(305,39),(305,30));power(305,30)
flag(1,277,32);wire((277,32),(277,39))
tp(3,293,30);wire((293,30),(293,39));dot(293,39)
for i,x in [(13,277),(14,305)]:
 passive('C'+str(i),x,52,True);wire((x,39),(x,48));dot(x,39);wire((x,56),(x,66));ground(x,66)
passive('R9',260,46,True);passive('R10',260,59,True)
wire((260,39),(260,42));dot(260,39);wire((260,50),(260,52),(260,55));wire((260,63),(260,66));ground(260,66)
wire((220,50),(226,50),(226,52),(241,52),(260,52));dot(260,52);dot(241,52)
wire((241,52),(241,49));tag(241,49,'FB')
tp(4,293,61);wire((293,61),(293,66));ground(293,66)
note(171,77,'VOUT = 0.6 V × (1 + 180 kΩ / 40.2 kΩ) = 3.287 V nominal.    L1 is a shielded 2.2 µH inductor.')
heading(15,87,140,'03    ESP32-S3 receiver and service interfaces')
# Spread the unbonded GPIOs over the lower half of the module symbol.
ns=names['U1'].split()
left=[3,27,13,14,37,36,5,6,7,8,9,12,15,16,17,18,19,20]
right=[31,32,33,4,10,11,21,22,23,24,25,26,28,29,30,34,35,38,39]
def io(ids,which,offsets):
 dest=[]
 for n,t in zip(ids,offsets):
    k={3:'input',4:'output',10:'output',11:'input',31:'output',32:'output',33:'output',36:'input',37:'output'}.get(n,'bidirectional')
    dest.append((n,which,t,ns[n-1],k))
 return dest
m=io(left,'L',[6,15,23,27,34,39]+list(range(44,68,2)))+io(right,'R',[6,10,14,19,36,41]+list(range(46,72,2)))
m+=[(2,'T',24,'3V3','power_in')]+side([1,40,41],'B',[10,15,20],['GND','GND','EP'],'power_in')
block('U1',65,111,30,73,m);rail([75,80,85],190,187);ground(80,190)
wire((89,108),(89,102),(89,99));power(89,99);dot(89,102)
wire((89,102),(105,102),(116,102));dot(105,102)
for i,x in [(15,105),(16,116)]:
 passive('C'+str(i),x,107,True);wire((x,102),(x,103));wire((x,111),(x,112));ground(x,112)
# Individual boot and reset controls, kept off the native USB pair
passive('R11',41,108,True);wire((41,104),(41,101));power(41,101)
wire((41,112),(41,117),(62,117));dot(41,117)
wire((41,117),(29,117),(18,117));dot(29,117)
passive('SW1',18,124,True);passive('C17',29,124,True)
for x in [18,29]:
 wire((x,117),(x,120));wire((x,128),(x,131));ground(x,131)
wire((18,117),(18,114));tag(18,114,'EN')
passive('R12',51,108,True,True);wire((51,104),(51,101));power(51,101)
wire((51,112),(51,126),(62,126));dot(51,126)
passive('SW2',41,133,True);wire((51,126),(41,126),(41,129));wire((41,137),(41,140));ground(41,140)
wire((41,126),(41,122));tag(41,122,'BOOT');dot(41,126)
for y,s in [(134,'DM'),(138,'DP')]:wire((57,y),(62,y));tag(57,y,s,True)
for i,y,s in [(1,145,'TX0'),(2,150,'RX0')]:
 x=51 if i==1 else 32
 tp(i,x,y-1);wire((x,y-1),(x,y),(62,y));wire((x,y),(x-4,y));dot(x,y);tag(x-4,y,s,True)
for y,s in [(117,'SEL1'),(121,'SEL2'),(125,'BANK')]:wire((98,y),(123,y));tag(123,y,s)
passive('R13',115,130);passive('D2',140,130,False,True)
wire((98,130),(106,130),(111,130));wire((106,130),(106,127));dot(106,130);tag(106,127,'LED')
wire((119,130),(130,130),(136,130));wire((130,130),(130,127));dot(130,130);tag(130,127,'LIGHT')
wire((144,130),(150,130),(150,133));ground(150,133)
block('J3',139,142,12,19,side([1,2,3,4],'L',[2,5,10,16],['3V3','TX1','RX1','GND']))
wire((136,144),(129,144),(129,140));power(129,140)
for y,s in [(147,'TX1'),(152,'RX1')]:
 wire((98,y),(110,y),(136,y));wire((110,y),(110,y-2));dot(110,y);tag(110,y-2,s)
wire((136,158),(129,158),(129,161));ground(129,161)
note(106,171,'J3   /   optional Wi-Fi bridge',1.43,True)
note(106,175,'TX1 → C3 RX      RX1 ← C3 TX')
note(106,179,'3.3 V logic only. Do not backfeed.')
note(16,161,'Programming',1.43,True)
note(16,165,'Hold SW2 and pulse SW1 for ROM download.')
note(16,169,'TP1 and TP2 carry the UART0 console.')
note(16,173,'GPIO4 high lights D2.')
heading(166,87,149,'04    Switched antenna array   /   2.4 GHz')
# Four independent AC-coupled paths, each with an unpopulated shunt pad.
rf=side([14,12,7,5],'R',[5,21,37,53],['RF1','RF2','RF3','RF4'])
rf+=side([2,8,9],'L',[13,34,50],['RFC','VC1','VC2'])
rf+=[(10,'T',20,'VDD','power_in')]+side([1,3,4,6,11,13,15],'B',list(range(3,24,3)),['G']*6+['EP'],'power_in')
block('U2',221,119,25,59,rf);rail(list(range(224,245,3)),185,181);ground(233,185)
power(181,100);wire((181,100),(181,104),(192,104));passive('FB1',196,104)
wire((200,104),(205,104),(216,104),(241,104),(241,116))
for i,x in [(10,205),(11,216)]:
 passive('C'+str(i),x,109,True);wire((x,104),(x,105));dot(x,104);wire((x,113),(x,114));ground(x,114)
flag(2,216,100);wire((216,100),(216,104))
wire((241,104),(241,101));tag(241,101,'VSW');dot(241,104)
note(257,101,'J2  /  U.FL to U1 or LiteVNA',1.43,True)
note(257,105,'Keep all eleven series DC blocks fitted.')
note(257,109,'C6–C9 and C22–C25 are optional shunts.')
sym('J2',178,132,'UFL',circle(0,0,2.5)+circle(0,0,.55,'outline')+line((.55,0),(2.5,0)),[pin(1,5,0,'L',2.5),pin(2,0,5,'U',2.5)],0,-7,hide=True)
wire((178,137),(178,140));ground(178,140)
passive('C5',200,132);wire((183,132),(186,132),(196,132));wire((204,132),(209,132),(218,132))
for x,s in [(186,'COAX'),(209,'RFC')]:
 wire((x,132),(x,129));dot(x,132);tag(x,129,s)
tag(178,153,'BANK',True);wire((178,153),(185,153));passive('R18',189,153)
wire((193,153),(201,153),(209,153),(218,153));dot(201,153);dot(209,153)
passive('R19',201,159,True);wire((201,153),(201,155));wire((201,163),(201,164));ground(201,164)
wire((209,153),(209,150));tag(209,150,'VCB')
wire((218,169),(210,169),(210,172));ground(210,172)
for i,y,s,n in [(30,124,'WEST','INW'),(31,156,'EAST','INE')]:
 passive('C'+str(i),272,y);wire((249,y),(254,y),(268,y));wire((254,y),(254,y-3));tag(254,y-3,s);dot(254,y)
 wire((276,y),(290,y));tag(290,y,n)
note(258,140,'RF2 unused')
note(258,172,'RF4 unused')
note(168,196,'U2 VC2 is grounded. GPIO40 selects RF1 or RF3 via VC1.',1.42,True)
note(168,201,'All switches require DC blocks. C30 and C31 separate the two stages.')
for j,(o,bank,order) in enumerate([(15,'W',[6,4,1,2]),(123,'E',[3,5,8,7])]):
 heading(325,o,126,'0'+str(5+j)+'    '+('West' if j==0 else 'East')+' antenna bank')
 y=o+29
 block('U'+str(4+j),366,y,25,59,rf)
 rail(list(range(369,390,3)),y+66,y+62);ground(378,y+66)
 power(328,o+11);wire((328,o+11),(328,o+15),(333,o+15));passive('FB'+str(2+j),337,o+15)
 wire((341,o+15),(348,o+15),(361,o+15),(386,o+15),(386,y-3))
 for k,x in enumerate([348,361]):
    passive('C'+str(26+j*2+k),x,o+20,True);wire((x,o+15),(x,o+16));dot(x,o+15);wire((x,o+24),(x,o+25));ground(x,o+25)
 flag(3+j,361,o+11);wire((361,o+11),(361,o+15))
 wire((386,o+15),(386,o+12));tag(386,o+12,'V'+bank);dot(386,o+15)
 tag(340,y+13,'IN'+bank,True);wire((340,y+13),(363,y+13))
 for i,t in [(1,y+34),(2,y+50)]:
    tag(333,t,'SEL'+str(i),True);wire((333,t),(337,t));passive('R'+str(i+13*j),341,t)
    wire((345,t),(349,t),(355,t),(363,t));dot(349,t);dot(355,t)
    passive('R'+str(i+2+13*j),349,t+6,True);wire((349,t),(349,t+2));wire((349,t+10),(349,t+11));ground(349,t+11)
    wire((355,t),(355,t-3));tag(355,t-3,'V'+str(i)+bank)
 for k,i in enumerate(order):
    t=y+5+16*k
    passive('C'+str(i if i<=4 else i+13),411,t);passive('C'+str(i+5 if i<=4 else i+17),425,t+6,True)
    wire((394,t),(398,t),(407,t));wire((398,t),(398,t-3));tag(398,t-3,'RF'+str(i));dot(398,t)
    wire((415,t),(425,t),(432,t),(441,t));dot(432,t);wire((425,t),(425,t+2));dot(425,t);wire((425,t+10),(425,t+11));ground(425,t+11)
    wire((432,t),(432,t-3));tag(432,t-3,'ANT'+str(i))
    sym('AE'+str(i),441,t,'Patch',line((0,-2),(0,-6))+line((-2,-6),(0,-3),(2,-6)),[pin(1,0,0,'U',2)],3,-4,'left',True)
heading(15,232,140,'08    Antenna positions    /    component view')
for i,(x,y) in enumerate([(0,0),(1,0),(2,0),(0,1),(2,1),(0,2),(1,2),(2,2)],1):
 note(30+43*x,246+20*y,'AE'+str(i),2,True)
note(64,266,'Electronics')
note(18,302,'52 mm pitch along both axes. All probes offset +9.35 mm in Y.')
heading(166,232,149,'09    Sequencer    /    4 µs per slot')
for x,label in zip([170,195,222,249,271,295],['Slot','GPIO40','GPIO38','GPIO39','Bank','Port']):note(x,243,label,1.55,True)
for i,(pins,ae) in enumerate(zip(['000','001','011','010','110','111','101','100'],[6,4,2,1,8,7,5,3])):
 for x,label in zip([170,195,222,249,271,295],[i,*pins,'U4' if i<4 else 'U5','AE'+str(ae)]):note(x,250+i*7,str(label),1.5)
heading(325,232,126,'10    Test configuration')
note(326,244,'Hold a fixed antenna during any transmit test.')
note(326,250,'GPIO38 and GPIO39 set VC1 and VC2 on both banks.')
note(326,256,'A low on all three controls selects AE6.')
note(326,262,'Use J2 as the VNA reference with U1 disconnected.')
heading(15,196,140,'07    Board mounting')
for i,x in enumerate([21,43,65,87],1):
 sym('H'+str(i),x,204,'NPTH',circle(0,0,2)+circle(0,0,1.25),[],4,-1,'left',True)
note(104,204,'4 × Ø3.2 mm unplated holes   /   nylon screws')
note(15,216,'ORBIT    /    Bluetooth direction receiver     •     156 mm × 156 mm     •     engineering sample',1.45,True)
assert placed==set(parts),placed^set(parts)
libs=''.join(lib.values())
Path('Orbit.kicad_sym').write_text('(kicad_symbol_lib (version 20231120) (generator "Orbit") '+libs.replace('(symbol "Orbit:','(symbol "')+')')
title='(title_block (title "Orbit 03   /   Bluetooth AoA receiver") (rev "03") (company "Open hardware   •   8-port array") (comment 1 "Integrated array   /   engineering sample") (comment 2 "DNP = do not populate. RF paths use 50 Ω ports."))'
Path('Orbit.kicad_sch').write_text(f'(kicad_sch (version 20231120)(generator "Orbit")(uuid "{root}")(paper "A2"){title}(lib_symbols {libs}) '+''.join(draw)+'(sheet_instances(path "/" (page "1"))))')
