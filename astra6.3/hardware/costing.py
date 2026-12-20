from pathlib import Path
import json,csv
from collections import defaultdict
path=Path('fab/catalog.json')
groups={'U1':2980297,'U2 U4 U5':2654730,'U3':141836,'J1':165948,'J2':88373,'L1':354563,'D1':7519,'D2':12624,'FB1 FB2 FB3':19330,'SW1 SW2':221895,'C1 C2 C3 C4 C5 C18 C19 C20 C21 C30 C31':1555,'C10 C26 C28':15195,'C11 C17 C27 C29':52923,'C12':17024,'C13 C14':45783,'C15':19702,'C16':1525,'R1 R2 R14 R15 R18':11702,'R3 R4 R11 R12 R16 R17 R19':25744,'R5 R6':25905,'R7 R8':25092,'R9':25760,'R10':25893,'R13':25879}
if not path.exists():
 raise FileNotFoundError("Restore fab/catalog.json from this release")
catalog=json.load(open(path))
placed={i for key in groups for i in key.split()};parts=json.load(open('parts.json'))
def price(d,n):
 tiers=[t.split(':') for t in d['price'].split(',')]
 return max([(int(q.split('-')[0]),float(v)) for q,v in tiers if int(q.split('-')[0])<=n])[1]
def bomcost(n):return sum(len(k.split())*price(catalog[str(v)],len(k.split())*n) for k,v in groups.items())
def writer(name,headers):
 w=csv.writer(open('fab/'+name+'.csv','w',encoding='utf-8-sig'));w.writerow(headers);return w
bom=writer('BOM',['Comment','Designator','Footprint','LCSC Part #'])
cpl=writer('CPL',['Designator','Mid X','Mid Y','Layer','Rotation'])
source=writer('sourcing',['Designators','LCSC','Manufacturer code','Value','Stock (blank unknown)','USD each at 5 boards','Basic'])
for k,v in groups.items():
 d=catalog[str(v)];p=parts[k.split()[0]]
 bom.writerow([d['mfr'],k.replace(' ',','),p['fp'],'C'+str(v)])
 source.writerow([k,'C'+str(v),d['mfr'],p['value'],d['stock'],price(d,len(k.split())*5),d['is_basic']])
seen=set()
for a in csv.DictReader(open('fab/front.csv')):
 if a['Ref'] in placed:
    cpl.writerow([a['Ref'],'%.4fmm'%float(a['PosX']),'%.4fmm'%(156+float(a['PosY'])),'Top',float(a['Rot'])%360])
    seen.add(a['Ref'])
assert placed==seen=={r for r in parts if not parts[r]['dnp'] and not r.startswith(('AE','H','TP'))}
extra=sum(not d['is_basic'] for d in catalog.values())
out=writer('cost',['quantity','parts','pcb','placement','setup','feeders','pcba_usd','plus_coax_and_bridge'])
for n in [5,10,25,100]:
 costs=[bomcost(n),9.74+24/n,len(placed)*.015,25/n,extra*3/n]
 print(n,len(placed),extra,*[round(q,3) for q in costs],round(sum(costs),2))
 out.writerow([n,*costs,sum(costs),sum(costs)+5])
