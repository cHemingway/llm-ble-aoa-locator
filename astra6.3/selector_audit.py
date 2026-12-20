"""Audit every selector state and derive the antenna order directly from the net assignments."""
import re,csv,json,math
from pathlib import Path
parts=json.load(open('hardware/parts.json'))
length=json.load(open('hardware/lengths.json'))
def pin(ref,k):return parts[ref]['pins'][str(k)]
def other(ref,s):
    a,b=pin(ref,1),pin(ref,2)
    assert s in (a,b)
    return b if s==a else a
def path(s):
    # SKY13575-639LF 203270E Table 6, index from binary VC1 and VC2.
    output=[14,12,7,5]
    root=pin('U2',output[s[0]*2])
    common=other('C30' if root=='WEST' else 'C31',root)
    leaf=next(q for q in ['U4','U5'] if pin(q,2)==common)
    idx=2*s[1]+s[2]
    rf=pin(leaf,output[idx])
    i=int(rf[2:])
    cap='C'+str(i if i<5 else i+13)
    ant=other(cap,rf)
    assert ant==pin('AE'+str(i),1)
    total=sum(length[k] for k in ['COAX','RFC',root,common,rf,ant])-1.12
    return leaf,idx+1,i,total
assert pin('U2',9)=='GND' and other('R18',pin('U1',33))==pin('U2',8)
for bank,offset in [('U4',0),('U5',13)]:
 for j in range(2):assert other('R'+str(offset+j+1),pin('U1',31+j))==pin(bank,8+j)
rmt=Path('software/selector.c').read_text()
channels=[[int(c) for item in re.findall(r'PAIR\(([01]),([01])\)',row) for c in item] for row in rmt.splitlines() if '{PAIR' in row]
states=list(zip(channels[2],channels[0],channels[1]))
assert len(set(states))==8 and all(sum(a!=b for a,b in zip(st,states[i-1]))==1 for i,st in enumerate(states))
values=list(map(path,states));paths=[v[-1] for v in values]
assert [v[2] for v in values]==[6,4,2,1,8,7,5,3]
with open('hardware/timing.csv','w') as o:
 w=csv.writer(o)
 w.writerow(['start_us','valid_start_us','stop_us','GPIO40','GPIO38','GPIO39','bank','throw','AE','trace_mm','lag_from_shortest_deg_2440'])
 for j,(s,v) in enumerate(zip(states,values)):
    w.writerow([j*4,j*4+2,j*4+4,*s,*v,(v[-1]-min(paths))*360*2.44*math.sqrt(3.35)/299.792458])
print('RF centreline min/max mm',min(paths),max(paths),'spread',max(paths)-min(paths))
print('Slot order verified through both RF switches and all DC blocks.',[v[2] for v in values])
