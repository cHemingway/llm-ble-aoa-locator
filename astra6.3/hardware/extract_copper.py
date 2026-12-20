"""KiCad 9 top copper drawing data for engineering review."""
import json,pcbnew as k
b=k.LoadBoard('Orbit.kicad_pcb')
tracks=[]; pads=[]; pours=[]
for z in b.Zones():
 if z.GetLayer()!=k.F_Cu:continue
 s=z.GetFilledPolysList(k.F_Cu)
 for j in range(s.OutlineCount()):
    p=s.COutline(j)
    pours.append([k.ToMM(p.CPoint(i)) for i in range(p.PointCount())])
for t in b.GetTracks():
 via=isinstance(t,k.PCB_VIA)
 tracks.append([t.GetNetname(),k.ToMM(t.GetStart()),k.ToMM(t.GetEnd()),k.ToMM(t.GetWidth(k.F_Cu) if via else t.GetWidth()),k.ToMM(t.GetDrillValue()) if via else 0,t.GetLayerName()])
for m in b.GetFootprints():
 for p in m.Pads():
    if not p.IsOnLayer(k.F_Cu):continue
    bb=p.GetBoundingBox()
    pads.append([m.GetReference(),p.GetNumber(),p.GetNetname(),k.ToMM(p.GetPosition()),k.ToMM(bb.GetSize())])
json.dump([tracks,pads,pours],open('copper.json','w'))
print(len(tracks),len(pads),len(pours))
