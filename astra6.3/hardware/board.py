"""Generate with KiCad 9 pcbnew. All dimensions mm, viewed from component side."""
import pcbnew as k, math, os, csv,json,uuid,ctypes as ct,re
from collections import defaultdict
from pathlib import Path
mm=k.FromMM
def pt(x,y):return k.VECTOR2I(mm(x),mm(y))
B=k.BOARD();B.SetCopperLayerCount(4)
F,I,G,D=k.F_Cu,k.In2_Cu,k.In1_Cu,k.B_Cu
N={};parts={};pads=defaultdict(list);obs=[];length=defaultdict(float)
def net(n):
 if n not in N:
    v=k.NETINFO_ITEM(B,n);B.Add(v);N[n]=v
 return N[n]
def nid(n):return net(n).GetNetCode() if n else -1
def ob(n,l,x,y,w,h,r=0,pad=1):obs.extend([nid(n),l,x,y,w,h,r,pad])
def uid(s):return str(uuid.uuid5(uuid.NAMESPACE_URL,'https://local.invalid/aoa/'+s))
def track(n,w,*ps,l=F):
 for (x,y),(u,v) in zip(ps,ps[1:]):
    d=math.hypot(x-u,y-v)
    if d<.0001:continue
    t=k.PCB_TRACK(B);t.SetLayer(l);t.SetWidth(mm(w));t.SetStart(pt(x,y));t.SetEnd(pt(u,v));t.SetNet(net(n));B.Add(t);length[n]+=d
    for j in range(math.ceil(d*5)+1):
        f=j/math.ceil(d*5);ob(n,int(l==I),x+(u-x)*f,y+(v-y)*f,0,0,w/2,0)
def via(n,x,y,w=.55,h=.25):
 v=k.PCB_VIA(B);v.SetPosition(pt(x,y));v.SetWidth(F,mm(w));v.SetDrill(mm(h));v.SetLayerPair(F,D);v.SetNet(net(n));B.Add(v);ob(n,2,x,y,0,0,w/2)
def edge(a,b):
 e=k.PCB_SHAPE(B);e.SetShape(k.SHAPE_T_SEGMENT);e.SetStart(pt(*a));e.SetEnd(pt(*b));e.SetLayer(k.Edge_Cuts);e.SetWidth(mm(.05));B.Add(e)
corners=[(0,0),(156,0),(156,156),(0,156),(0,0)]
for a,b in zip(corners,corners[1:]):edge(a,b)
def text(s,x,y,size=.8):
 t=k.PCB_TEXT(B);t.SetText(s);t.SetTextSize(pt(size,size));t.SetTextThickness(mm(.14));t.SetPosition(pt(x,y));t.SetLayer(k.F_SilkS);B.Add(t)
text('ORBIT    /    AoA    03',97,12,1.6)
text('5 V    /    USB',65,5);text('J3    3V3    TX1    RX1    GND',88,66)
text('BOOT',45.5,79.6);text('EN',70,46)
def padnew(fp,num,layer,size,at,drill=0,mask=False):
 p=k.PAD(fp);p.SetNumber(num);p.SetSize(pt(*size));p.SetPosition(pt(*at))
 p.SetShape(k.PAD_SHAPE_RECT)
 p.SetAttribute(k.PAD_ATTRIB_SMD)
 ls=k.LSET();ls.AddLayer(layer)
 if mask:ls.AddLayer(k.F_Mask)
 p.SetLayerSet(ls)
 if drill:
    p.SetShape(k.PAD_SHAPE_CIRCLE);p.SetAttribute(k.PAD_ATTRIB_PTH if num else k.PAD_ATTRIB_NPTH)
    p.SetDrillSize(pt(drill,drill));p.SetLayerSet(k.PAD.PTHMask() if num else k.PAD.UnplatedHoleMask())
 fp.Add(p)
lib=Path('Orbit.pretty');lib.mkdir(exist_ok=True)
def part(ref,val,fp,x,y,ang,pins,stock='',z=1.,dnp=False):
 if '/' in fp:
    l,fp=fp.split('/');m=k.FootprintLoad('/usr/share/kicad/footprints/'+l+'.pretty',fp)
 else:
    m=k.FOOTPRINT(None)
    if fp=='Patch':
        padnew(m,'1',D,(41,27.63),(0,0));padnew(m,'1',F,(.75,.75),(0,9.35),.35)
    if fp=='Test':padnew(m,'1',F,(1.2,1.2),(0,0),mask=True)
    if fp=='Hole':padnew(m,'',F,(3.2,3.2),(0,0),3.2)
 m.SetFPID(k.LIB_ID('Orbit',fp))
 m.Reference().SetVisible(False);m.Value().SetVisible(False)
 if ref=='J1':
    for item in list(m.GraphicalItems()):
        if item.GetLayer()==k.F_SilkS:m.Remove(item)
 if ref in ('J1','AE1') or not (lib/(fp+'.kicad_mod')).exists():k.PCB_IO_MGR.PluginFind(k.PCB_IO_MGR.KICAD_SEXP).FootprintSave(str(lib.absolute()),m)
 m.SetReference(ref);m.SetValue(val);m.SetPosition(pt(x,y));m.SetOrientationDegrees(ang);m.SetDNP(dnp)
 m.SetPath(k.KIID_PATH('/'+uid('root')+'/'+uid(ref)))
 B.Add(m)
 if type(pins)==list:pins={str(i+1):a for i,a in enumerate(pins)}
 pins={str(j):n for j,n in pins.items()}
 for p in m.Pads():
    num=p.GetNumber();n=pins.get(num,'')
    if n:p.SetNet(net(n))
    elif num:
        fn=('IO5 IO6 IO7 IO15 IO16 IO17 IO18 IO8 IO19 IO20 IO3 IO46 IO9 IO10 IO11 IO12 IO13 IO14 IO21 IO47 IO48 IO45 IO0 IO35 IO36 IO37 IO38 IO39 IO40 IO41 IO42 RXD0 TXD0 IO2 IO1'.split()[int(num)-5]+'-') if ref=='U1' else ({'5':'RF4-','12':'RF2-'}.get(num,'') if ref=='U2' else '')
        p.SetNet(net(f'unconnected-({ref}-{fn}Pad{num})'))
    if num:pins[num]=n
    a,b=k.ToMM(p.GetPosition());bb=p.GetBoundingBox();w,h=k.ToMM(bb.GetSize())
    if p.IsOnLayer(F):
        if n:pads[n].append((ref,num,a,b))
        ob(n,2 if p.IsOnLayer(D) else 0,a,b,w,h)
 parts[ref]=dict(value=val,fp=fp,x=x,y=y,angle=ang,pins=pins,lcsc=stock,z=z,dnp=dnp)
def r(i,val,x,y,n,t,ang=0,stock=''):
 part('R'+str(i),val,'Resistor_SMD/R_0402_1005Metric',x,y,ang,[n,t],stock,.45)
def cap(i,val,x,y,n,t='GND',ang=0,size='04',dnp=False):
 fp={'04':'0402_1005','06':'0603_1608','08':'0805_2012'}[size]
 part('C'+str(i),val,'Capacitor_SMD/C_'+fp+'Metric',x,y,ang,[n,t],'',{'04':.55,'06':.9,'08':1.4}[size],dnp)
g='GND';v='3V3';u='VBUS'
for i,(x,y) in enumerate([(4,4),(152,4),(152,152),(4,152)]):part('H'+str(i+1),'M3','Hole',x,y,0,{},z=0)
part('U1','ESP32-S3-WROOM-1U-N8','RF_Module/ESP32-S3-WROOM-1U',62,63,-90,{1:g,2:v,3:'EN',4:'LED',10:'TX1',11:'RX1',13:'DM',14:'DP',27:'BOOT',31:'SEL1',32:'SEL2',33:'BANK',36:'RX0',37:'TX0',40:g,41:g},z=3.6)
def xf(x,y,a):
 def coord(dx,dy):
    t=math.radians(a)
    return (round(x+dx*math.cos(t)+dy*math.sin(t),5),round(y-dx*math.sin(t)+dy*math.cos(t),5))
 return coord
def switch(ref,x,y,a,paths,common,c1,c2,rail,ci):
 d=xf(x,y,a)
 part(ref,'SKY13575-639LF','RF/Skyworks_SKY13575_639LF',x,y,a,[g,common,g,g,paths[3],g,paths[2],c1,c2,rail,g,paths[1],g,paths[0],g],z=.65)
 track(g,.18,d(0,-1.62),d(0,1.62))
 for yy in (-1.62,1.62):via(g,*d(0,yy),.5,.25)
 track(g,.15,d(-.87,-.6),d(-1.13,-.86),d(-1.38,-.86))
 track(g,.15,d(-.77,.2),d(-.77,.6),d(-1.38,.6))
 via(g,*d(-1.38,-.86),.5);via(g,*d(-1.38,.6),.5)
 cap(ci,'10n',*d(2.95,-1.2),rail,g,90+a)
 cap(ci+1,'1u',*d(4.25,-1.2),rail,g,90+a)
 return d
root=switch('U2',78,82,90,['WEST','','EAST',''],'RFC','VCB',g,'VSW',10)
part('J2','U.FL-R-SMT-1','Connector_Coaxial/U.FL_Hirose_U.FL-R-SMT-1_Vertical',*root(-6,-.2),270,['COAX',g],z=2.5)
cap(5,'22p C0G',*root(-2.75,-.2),'COAX','RFC',90)
track('COAX',.36,root(-4.95,-.2),root(-3.23,-.2))
track('RFC',.18,root(-2.27,-.2),root(-.772,-.2))
ob(None,0,*root(-6.4,-.2),1.56,2.8)
for i,s,n,dx in [(30,'WEST','INW',-1),(31,'EAST','INE',1)]:
 cap(i,'22p C0G',*root(dx*1.45,dx*2.7),s,n,90-90*dx)
 track(s,.18,root(.4*dx,.87*dx),root(.4*dx,1.17*dx),root(dx*1.45,dx*2.22))
# RF paths from the centre switch to the banks
track('INW',.36,root(-1.45,-3.18),(70,83.45),(65.25,88.2),(61.6,88.2))
track('INE',.36,root(1.45,3.18),(86,80.55),(93.25,87.8),(94.4,87.8))
track('INW',.18,(61.6,88.2),(60.772,88.2))
track('INE',.18,(94.4,87.8),(95.228,87.8))
def bank(ref,x,a,order,ci,side,rail):
 d=switch(ref,x,88,a,['RF'+str(i) for i in order],'IN'+side,'V1'+side,'V2'+side,rail,ci)
 for i,(dx,dy) in zip(order,[(-1,-1),(1,-1),(1,1),(-1,1)]):
    n='ANT'+str(i);s='RF'+str(i)
    cx=dx*1.45;cy=dy*2.7
    cap(i if i<=4 else i+13,'22p C0G',*d(cx,cy),s,n,a-90*dy)
    track(s,.18,d(.4*dx,.87*dy),d(.4*dx,1.17*dy),d(cx,cy-dy*.48))
    cap(i+5 if i<=4 else i+17,'DNP trim',*d(cx+dx*1.6,dy*4.3),n,g,a+(180 if dx<0 else 0),dnp=True)
    track(n,.18,d(cx,dy*4.3),d(cx+dx*1.12,dy*4.3))
    paths={
    1:[(58.55,80),(41.55,63),(37.73,63),(26,51.27),(26,35.35)],
    2:[(61.45,83),(73.5,70.95),(73.5,68),(78,63.5),(78,46),(82,42),(83.855,42),(85.155,40.7),(85.155,39.35),(81.155,35.35),(78,35.35)],
    3:[(94.55,78),(112,60.55),(112,53.35),(130,35.35)],
    5:[(97.45,77.69),(110,65.14),(125,65.14),(130,70.14),(130,87.35)],
    4:[(58.55,104.05),(51,111.6),(39,111.6),(26,98.6),(26,87.35)],
    6:[(61.45,107.88),(29.98,139.35),(26,139.35)],
    7:[(94.55,94),(83.53,105.02),(83.53,109),(94.55,120.02),(94.55,122.8),(78,139.35)],
    8:[(97.45,111.07),(125.73,139.35),(130,139.35)]}
    track(n,.36,d(cx,dy*3.18),*paths[i])
    xx,yy=paths[i][-1]
    part('AE'+str(i),'2440 MHz','Patch',xx,round(yy-9.35,3),0,[n],z=0)
bank('U4',60,180,[6,4,1,2],26,'W','VW')
bank('U5',96,0,[3,5,8,7],28,'E','VE')
for j,(x,y,rail) in enumerate([(77,74,'VSW'),(53,89,'VW'),(103,87,'VE')],1):
 part('FB'+str(j),'BLM18AG601SN1D','Inductor_SMD/L_0603_1608Metric',x,y,0 if j==2 else 180,[v,rail],z=.95)
for j,(x,y,net1,net2,s) in enumerate([(54,85,'V1W','V2W',-1),(102,91,'V1E','V2E',1)]):
 for idx,n in enumerate([net1,net2]):
    r(1+13*j+idx,'1k',x,y+idx*1.5,'SEL'+str(idx+1),n,180 if s==1 else 0)
    r(3+13*j+idx,'10k',x+s*2.4,y+idx*1.5,n,g,0 if s==1 else 180)
r(18,'1k',81,77,'BANK','VCB',180);r(19,'10k',83.5,77,'VCB',g)
# USB-C top edge. Transform the ESD circuit clockwise.
def usb(x,y):return round(111-y,4),x
part('J1','TYPE-C-31-M-12','Connector_USB/USB_C_Receptacle_HRO_TYPE-C-31-M-12',*usb(2.7,56),-180,{'A1':g,'A4':u,'A5':'CC1','A6':'USB_P','A7':'USB_N','A9':u,'A12':g,'B1':g,'B4':u,'B5':'CC2','B6':'USB_P','B7':'USB_N','B9':u,'B12':g,'S1':g},'C165948',3.4)
part('D1','USBLC6-2SC6','Package_TO_SOT_SMD/SOT-23-6',*usb(12,56),-90,['USB_N',g,'USB_P','USB_P',u,'USB_N'],'C7519',1.5)
r(5,'5.1k',*usb(9.2,53.5),'CC1',g,0);r(6,'5.1k',*usb(9.2,58.6),'CC2',g,180)
r(7,'22R',*usb(51.6,55.83),'USB_N','DM',-90);r(8,'22R',*usb(51.6,57.1),'USB_P','DP',-90)
def pair(n,w,*points):track(n,w,*[usb(*p) for p in points])
pair('USB_N',.2,(6.745,55.25),(5.74,55.25),(5.74,56.25),(6.745,56.25))
pair('USB_P',.2,(6.745,55.75),(7.7,55.75),(7.7,56.75),(6.745,56.75))
for n,sy,ey,by,s,nn in [('USB_N',55.25,55.05,55.83,-1,'DM'),('USB_P',56.75,56.95,57.1,1,'DP')]:
 t=56+s*.25
 pair(n,.24,(7.7 if s>0 else 6.745,sy),(8,sy),(8.2,ey),(14.2,ey),(14.9,t),(49,t),(49+abs(by-t),by),(51.09,by))
 pair(nn,.24,(52.11,by),(54.25,by))
exec(Path('buck.py').read_text())
cap(15,'10u 10V',*usb(51,41.6),v,g,0,'06');cap(16,'100n',*usb(52.4,41.6),v,g,0)
r(11,'10k',*usb(51.5,44.1),v,'EN',-90);cap(17,'1u',*usb(51.5,45.4),'EN',g,-90)
part('SW1','PTS810','Button_Switch_SMD/SW_SPST_PTS810',66,46,0,['EN',g],z=2.6)
part('SW2','PTS810','Button_Switch_SMD/SW_SPST_PTS810',50.3,79.6,90,['BOOT',g],z=2.6)
r(12,'10k',52.9,79.6,'BOOT',v,-90)
r(13,'2.2k',64.3,51.5,'LED','LIGHT',-90)
part('D2','Green','LED_SMD/LED_0603_1608Metric',60.5,46,90,[g,'LIGHT'],z=1)
part('J3','C3 UART','Connector_PinHeader_2.54mm/PinHeader_1x04_P2.54mm_Vertical',84,63,90,[v,'TX1','RX1',g],z=0,dnp=True)
for i,n in enumerate(['TX0','RX0',v,g,u]):
 tx,ty=[(64.5,75.5),(61,75.5),(84,46),(88,46),(92,46)][i]
 part('TP'+str(i+1),n,'Test',tx,ty,0,[n],z=0)
 text(n,tx,ty-1.6,.8)
route=ct.CDLL(os.environ.get('ROUTE','./route.so')).route
def pix(p):return round(p[2]*10)+1600*round(p[3]*10)
def pos(t):return (t%1600/10,t%2560000//1600/10)
def join(n,p,ends,width=.16,mode=4):
 result=(ct.c_int*15000)()
 count=route((ct.c_double*len(obs))(*obs),len(obs)//8,nid(n),ct.c_double(width),pix(p),(ct.c_int*len(ends))(*ends),len(ends),result,int(n==g),mode)
 if not count:return False
 path=result[:count]
 if n==g:via(n,*pos(path[0]))
 last=path[0]
 for j,t in enumerate(path[1:],1):
    if j<len(path)-1 and t-path[j-1]==path[j+1]-t:continue
    if last//2560000!=t//2560000:via(n,*pos(t))
    else:track(n,width,pos(last),pos(t),l=I if t>=2560000 else F)
    last=t
 return True
def connect(n,w=.16,mode=4):
 pending=pads[n].copy();done=[pending.pop(0)]
 while pending:
    p=min(pending,key=lambda p:min(math.dist(p[2:],t[2:]) for t in done))
    ends=list(map(pix,done))
    if not join(n,p,ends,w,mode) and not join(n,p,ends,.16,4):print('OPEN',n,p)
    done.append(p);pending.remove(p)
for n in ['VCB','V1E','V2E','V1W','V2W','VSW','VW','VE','CC1','CC2','LIGHT']:connect(n,.16,1)
for p in pads[g]:
 if p[0] in ('U3','C12','C13','C14','R10'):continue
 if p[0] in ('U2','U4','U5') and p[1] not in ('9','11') or p[0]=='U1' and p[1]=='41' or p[0]=='J1' and p[1]=='S1' or p[0]=='J3':continue
 if not join(g,p,[],.28) and not join(g,p,[],.16):print('NO GND',p)
for n in [u,v]:connect(n,.45)
for n in ['EN','LED','TX1','RX1','BOOT','TX0','RX0','SEL1','SEL2','BANK']:connect(n)
z=k.ZONE(B);z.SetLayer(G);z.SetNet(net(g));z.SetLocalClearance(mm(.175));z.SetMinThickness(mm(.13));z.SetPadConnection(k.ZONE_CONNECTION_FULL)
for x,y in corners[:-1]:z.AppendCorner(pt(.35 if x==0 else 155.65,.35 if y==0 else 155.65),-1)
B.Add(z)
B.BuildListOfNets();B.BuildConnectivity()
k.SaveBoard('Orbit.kicad_pcb',B)
json.dump(parts,open('parts.json','w'),indent=2);json.dump(length,open('lengths.json','w'),indent=2)
open('fp-lib-table','w').write('(fp_lib_table (version 7) (lib (name "Orbit")(type "KiCad")(uri "${KIPRJMOD}/Orbit.pretty")(options "")(descr "")))')
pro=json.load(open('/usr/share/kicad/template/kicad.kicad_pro'))
pro['meta']['filename']='Orbit.kicad_pro'
ds=pro['board']['design_settings'];ds['rules']=dict(min_text_height=.8,min_clearance=.127,min_track_width=.127,min_hole_clearance=.2,min_via_diameter=.45,min_through_hole_diameter=.2,min_copper_edge_clearance=.3,min_via_annular_width=.1)
ns=pro['net_settings'];ns['meta']['version']=3
ns['classes']=[dict(name=name,clearance=.127,track_width=w,via_diameter=.55,via_drill=.25,diff_pair_width=.24,diff_pair_gap=.25) for name,w in [('Default',.16),('RF',.36),('Power',.45),('USB',.24)]]
ns['netclass_patterns']=[dict(netclass=n,pattern=s) for n,s in [('RF','RF*'),('RF','ANT*'),('RF','COAX'),('Power','VBUS'),('Power','3V3'),('USB','USB_*')]]

board=k.LoadBoard('Orbit.kicad_pcb')
filler=k.ZONE_FILLER(board)
filler.Fill(board.Zones())
k.SaveBoard('Orbit.kicad_pcb',board)

import atexit
atexit.register(lambda:json.dump(pro,open('Orbit.kicad_pro','w'),indent=2))
