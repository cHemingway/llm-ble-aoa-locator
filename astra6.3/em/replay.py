"""Run from em. Recover each command from its recorded inputs, including early trials."""
import json, subprocess, sys
from pathlib import Path
cases=list(sorted(Path('runs').glob('*/inputs.json')))
for p in cases:
    x=json.load(open(p))
    name=x.pop('name')
    if len(sys.argv)>1 and name not in sys.argv[1:]:continue
    args=[s for k,v in x.items() for s in ('--'+k,str(v))]
    print(name,*args,flush=True)
    with (p.parent/'log').open('w') as log:
        subprocess.run([sys.executable,'-u','run.py',name,*args],stdout=log,stderr=subprocess.STDOUT,check=True)
