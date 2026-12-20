"""CadQuery 2.7. Print both broad external surfaces on the bed. Units mm."""
import cadquery as q,json
from pathlib import Path
plane=q.Workplane
meta=json.load(open('../hardware/parts.json'))
width=170;rad=10;face=1.6;gap=5;wall=2.4;pcb_z=face+gap;seam=16.8;lid=2.8
def slab(w,d,h,z,x=0,y=0,fillet=0):
 s=plane('XY').box(w,d,h,centered=(True,True,False))
 if fillet:s=s.edges('|Z').fillet(fillet)
 return s.translate((x,y,z))
def post(x,y,z,d,h):return plane('XY').center(x,y).circle(d/2).extrude(h).translate((0,0,z))
def side(x,y,z,d,length):return plane('YZ').center(x,z).circle(d/2).extrude(-length).translate((y,0,0))
def at(ref):return meta[ref]['x']-78,78-meta[ref]['y']
tray=slab(width,width,seam,0,fillet=rad).edges('<Z').fillet(1.4)
tray=tray.cut(slab(width-2*wall,width-2*wall,seam,face,fillet=rad-wall))
plate=slab(width,width,lid,seam,fillet=rad).edges('>Z').chamfer(.6)
# datum lands and nylon M3 fasteners
fast=[]
for j in range(4):
 x,y=at('H'+str(j+1))
 tray=tray.union(post(x,y,face,7.2,gap)).cut(post(x,y,2,2.5,6))
 fast.append(post(x,y,pcb_z+1.6,5.7,2.5).union(post(x,y,pcb_z,2.9,1.6)))
for sg in [-1,1]:
 plate=plate.union(slab(3.6,87,6.8,10,sg*80.4,0))
 for x in [-30,30]:
    tray=tray.cut(side(x,sg*83.8+4,13.4,2.9,8))
    plate=plate.cut(side(x,sg*83.8+4,13.4,2.05,8))
    fast.append(side(x,sg*82.25+2.75,13.4,2.5,5.5))
 # ceiling screw holes at 70 mm centres
 plate=plate.cut(post(0,sg*35,16,4.6,5))
 fast.append(post(0,sg*35,13.6,9,3.2))
# USB cable, plug overmould keepout, two tie slots in top
x,y=at('J1')
plug=slab(14,20,8.2,5.7,x,88)
tray=tray.cut(slab(16,15,9.6,5.1,x,83))
for xx in [x-5,x+5]:plate=plate.cut(slab(2.4,4,6,16,xx,80))
plate=plate.cut(slab(13,4,1.3,seam+lid-1,x,80))
for off in [-1,1]:
 for i in range(5):
    tray=tray.cut(slab(4,4,1.8,12.4,off*84,48+6*i))
tray=tray.cut(slab(2.4,4,1.5,10,-17.5,84))
board=q.importers.importStep('../hardware/Orbit.step').translate((-78,78,pcb_z))
# Collision volume checks, including clearances for any nominal board thickness discrepancy
def export(s,n):
 assert s.val().isValid()
 q.exporters.export(s,n+'.step')
 q.exporters.export(s,n+'.stl',tolerance=.025,angularTolerance=.12)
export(tray,'shell');export(plate,'plate')
def compound(shapes):return q.Compound.makeCompound([s.val() for s in shapes])
fasteners=compound(fast)
# PCB shape is a STEP compound, retain all shells
B=board.val();T=tray.val();P=plate.val()
for name,delta in [('assembled',0),('exploded',29)]:
 a=q.Assembly(name='Orbit')
 for n,s,h,color in [('shell',T,0,(.94,.94,.91)),('electronics',B,delta,(.11,.32,.27)),('mount',P,delta*2,(.83,.84,.82)),('hardware_envelopes',fasteners,delta,(.47,.49,.51))]:
    a.add(s,name=n,loc=q.Location(q.Vector(0,0,h)),color=q.Color(*color))
 a.save(name+'.step')
q.exporters.export(B,'electronics.stl',tolerance=.05)

# Broad-phase checks use exact STEP solid bounds for all components and the actual
# USB envelope. Handle the four mounting screws through the PCB separately.
bounds=[o.BoundingBox() for o in B.Solids()]
base=max(bounds,key=lambda bb:bb.xlen*bb.ylen)
def xyz(bb):return [getattr(bb,a) for a in ('xmin','xmax','ymin','ymax','zmin','zmax')]
out={'pcb_bounds':xyz(base),'pcb_parts':len(bounds)}
ls=[b for b in bounds if b is not base]
out['roof_min']=seam-max(b.zmax for b in ls)
out['skirt_min']=78.6-max(max(abs(b.xmin),abs(b.xmax)) for b in bounds)
out['head_min']=13.6-max(b.zmax for b in ls)
out['fastener_radial_gap']=(3.2-2.9)/2
out['screw_component_gap']=71.15-max(max(abs(b.xmin),abs(b.xmax)) for b in ls)
out['board_wall_gap']=82.6-max(abs(a) for a in xyz(base)[:4])
out['usb_wall_gap']=82.6-max(b.ymax for b in ls)
out['face_gap']=base.zmin-face
out['boss_contact']=base.zmin-pcb_z
out['jumper_headroom']=seam-pcb_z-1.6
out['plug_shell_common']=plug.val().intersect(T).Volume()
out['plug_plate_common']=plug.val().intersect(P).Volume()
out['plate_shell_common']=P.intersect(T).Volume()
print(out)
json.dump(out,open('clearances.json','w'),indent=2)
