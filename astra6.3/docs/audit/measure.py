"""Run from the project workspace, with tiktoken and an o200k_base vocabulary."""
import sys,zipfile,hashlib,json,datetime as dt,re,csv
from pathlib import Path
from collections import Counter
from difflib import SequenceMatcher
import tiktoken,tiktoken_ext.openai_public as pub
out=Path(__file__).resolve().parent
if len(sys.argv)>1:
    from tiktoken.load import load_tiktoken_bpe
    pub.load_tiktoken_bpe=lambda url,expected_hash: load_tiktoken_bpe(sys.argv[1],expected_hash=expected_hash)
enc=tiktoken.Encoding(**pub.o200k_base())
def save(name,head,rows):
 with (out/(name+'.csv')).open('w',newline='') as f:
    w=csv.writer(f);w.writerow(head);w.writerows(rows)
def utc(t):return dt.datetime.fromtimestamp(t,dt.timezone.utc).strftime('%Y-%m-%d %H:%M:%S.%f')[:-3]
def m(p):return Path(p).stat().st_mtime
def merged(l):
 a=[]
 for b,e in sorted(l):
    if not a or a[-1][1]<b:a.append([b,e])
    else:a[-1][1]=max(e,a[-1][1])
 return sum(e-b for b,e in a)
def fmt(t):
 t=round(t);return f'{t//3600}:{t//60%60:02}:{t%60:02}'
def cat(s):
 if s.startswith(('em/','ring/')) or s=='docs/RF.md':return 'EM / RF'
 if s in ('hardware/erc','hardware/schema.py'):return 'Schematic'
 if s.startswith('mechanical/'):return 'Case'
 if s.startswith('analysis/') or s=='hardware/costing.py':return 'Other calculations'
 if s.startswith('hardware/') or s=='selector_audit.py':return 'PCB'
 if s.startswith('software/'):return 'Software'
 return 'Integration / docs'
versions=['01','01B','02','03']
# Derive activity windows from gaps between writes, ignoring analysis after 03 release.
writes=[]
for v in versions:writes.append((m('Orbit-'+v+'.zip'),'Orbit-'+v+'.zip'))
writes.append((m('Orbit-03-bench.zip'),'Orbit-03-bench.zip'))
lo=dt.datetime(2026,12,19,12,30,tzinfo=dt.timezone.utc).timestamp()
hi=max(writes)[0]
for sub in ['AoA','Orbit02','Orbit03','scratch']:
 for p in Path(sub).rglob('*'):
    if p.is_symlink() or not p.is_file():continue
    t=m(p)
    if lo<=t<=hi:writes.append((t,str(p)))
spans=[]
for t,p in sorted(writes):
 if not spans or t-spans[-1][1]>300:spans.append([t,t,p,p])
 spans[-1][1]=t;spans[-1][3]=p
save('windows',['First write UTC','Last write UTC','Seconds','First artifact','Last artifact'],[(utc(b),utc(e),round(e-b,3),f,l) for b,e,f,l in spans])
intervals=[]
def add(v,k,n,t,d):
 intervals.append((v,k,n,t-d,t,d))
for v,root in zip(versions,['AoA/em','AoA/ring','Orbit02/em','Orbit03/em']):
 for p in sorted(Path(root+'/runs').iterdir()):
    log=(p/'log').read_text()
    sec=float(re.search('Time for .* : ([.0-9]+) sec',log)[1])
    assert 'RESULT' in log
    add(v,'EM / RF',str(p/'log'),m(p/'ports.npz'),sec)
 if v=='01B':continue
 repo=Path(root).parent
 for path in (repo/'hardware').glob('*.log'):
    log=path.read_text()
    for line in re.findall('Export time ([.0-9]+) s',log):
        add(v,'PCB',str(path)+' STEP',m(path.parent/'Orbit.step'),float(line))
    seconds=list(map(float,re.findall('Rendering time ([.0-9]+) s',log)))
    if seconds:
        assert len(seconds)==2
        for j,d in enumerate(seconds):
            stamp=m(path.parent/['components.png','patches.png'][j]) if v!='01' or path.name=='render.log' else m(path)-sum(seconds[j+1:])
            add(v,'PCB',str(path)+' '+str(j+1),stamp,d)
 for p,mi,s in re.findall(r"Saved: '([^']+)'\s+Time: (\d+):([\d.]+)",(repo/'mechanical/render.log').read_text()):
    add(v,'Case',str(Path(p).relative_to('/workspace')),m(p),int(mi)*60+float(s))
save('timers',['Revision','Category','Artifact','Approx. start UTC','Approx. end UTC','Logged seconds'],[(v,k,p,utc(b),utc(e),s) for v,k,p,b,e,s in sorted(intervals,key=lambda i:i[3])])
# Compare successive archive snapshots by relative path. Count only inserted/replaced lines.
old={};src=[]
for v in versions:
 z=zipfile.ZipFile('Orbit-'+v+'.zip')
 for name in sorted(z.namelist()):
    if '/' not in name:continue
    p=name.split('/',1)[-1]
    if Path(p).suffix not in ('.py','.cpp','.c','.ino','.md','.patch') and Path(p).name not in ('build','check','export','erc','post','launch','CMakeLists.txt','sdkconfig.defaults','sweep','final'):continue
    lines=z.read(name).decode().splitlines(keepends=True)
    if old.get(p)==lines:continue
    delta=''.join(''.join(lines[j:k]) for tag,_,__,j,k in SequenceMatcher(None,old.get(p,[]),lines,autojunk=False).get_opcodes() if tag in ['insert','replace'])
    old[p]=lines
    src.append([v,cat(p),p,len(enc.encode_ordinary(delta))])
save('source',['Revision','Category','File','New or changed line tokens'],src)
active=sum(e-b for b,e,_,__ in spans)
print([(utc(b),utc(e),fmt(e-b)) for b,e,_,__ in spans],fmt(active))
summary=[]
for group in versions+['EM / RF','PCB','Case','Other calculations','Schematic','Software','Integration / docs','All']:
 rows=[r for r in intervals if group in [*r[:2],'All']]
 duration=sum(s for *_,s in rows)
 wall=merged((b,e) for _,__,p,b,e,s in rows)
 ac=sum(e-b for b,e,_,__ in spans if (group=='All' or group in versions and next(v for v in versions if b<=m('Orbit-'+v+'.zip'))==group))
 tok=sum(x[3] for x in src if group in [*x[:2],'All'])
 print(group,'window',fmt(ac),'timers',len(rows),'sum',fmt(duration),'union',fmt(wall),'tokens',tok)
 summary.append([group,ac,wall,duration,len(rows),tok])
save('summary',['Group','Window seconds (0 if unknown)','Union seconds','Summed seconds','Timers','Text tokens'],summary)
