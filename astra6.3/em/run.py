"""openEMS 3D probe-fed patch experiment. Dimensions in mm."""
import numpy as np, os, json, argparse
np.float=float; np.int=int; np.complex=complex
from openEMS import openEMS
from CSXCAD import ContinuousStructure
p=argparse.ArgumentParser()
p.add_argument('name')
for k,v in dict(n=3,board=156.,drive=1,L=27.63,W=41.,feed=9.35,pitch=52.,er=4.56,h=1.2906,wall=1.6,gap=5.,mesh=2.5,steps=24000,far=0,detail=1,probe=1).items():p.add_argument('--'+k,default=v,type=type(v))
a=p.parse_args()
assert a.n==3 and 1<=a.drive<=8
path=os.path.abspath('runs/'+a.name)
os.makedirs(path,exist_ok=True)
json.dump(vars(a),open(path+'/inputs.json','w'),indent=2)
fd=openEMS(NrTS=a.steps,EndCriteria=1e-4)
fd.SetGaussExcite(2.44e9,0.65e9)
fd.SetBoundaryCond(['MUR']*6)
c=ContinuousStructure();fd.SetCSX(c);g=c.GetGrid();g.SetDeltaUnit(.001)
def mat(name,er,tan):return c.AddMaterial(name,epsilon=er,kappa=2*np.pi*2.44e9*8.854e-12*er*tan)
def box(m,pr,lo,hi):m.AddBox(lo,hi,priority=pr)
b=a.board/2
h=a.h;top=h+a.gap
metal=c.AddMetal('CopperPEC')
box(mat('FR4',a.er,.019),1,[-b,-b,0],[b,b,h])
box(metal,5,[-b,-b,0],[b,b,0])
if a.wall:box(mat('PETG',2.7,.012),1,[-b-7,-b-7,top],[b+7,b+7,top+a.wall])
if a.probe:
 for u in [4-b,b-4]:
    for v in [4-b,b-4]:
        box(c.AddMaterial("hole%d_%d"%(u,v),epsilon=1),8,[u-1.6,v-1.6,0],[u+1.6,v+1.6,h])
 box(metal,5,[-26,-24,-3.6],[-7,-6,-.3])
axis=np.arange(a.n)*a.pitch-(a.n-1)*a.pitch/2
X=[-b,b]; Y=X.copy(); P=[]
for y in axis:
 for x in axis:
    if x==0 and y==0:continue
    i=len(P)+1;z=y+a.feed
    box(metal,5,[x-a.W/2,y-a.L/2,h],[x+a.W/2,y+a.L/2,h])
    X.extend([x-a.W/2,x,x+a.W/2]);Y.extend([y-a.L/2,z,y+a.L/2])
    if a.probe:
        # radial gap at plane into thin-wire post
        air=c.AddMaterial('clearance'+str(i),epsilon=1)
        box(air,6,[x-.52,z-.52,0],[x+.52,z+.52,0])
        box(metal,7,[x,z,0],[x,z,h])
        P.append(fd.AddLumpedPort(i,50,[x-.55,z,0],[x,z,0],'x',excite=int(i==a.drive),priority=10))
    else:P.append(fd.AddLumpedPort(i,50,[x,z,0],[x,z,h],'z',excite=int(i==a.drive),priority=10))
if a.detail:
 def edge(lines,d):
    out=[]
    for j,v in enumerate(lines):
        if j<2 or (j-2)%3==1:out.append(v)
        else:
            sign=1 if (j-2)%3==0 else -1
            out.extend([v-.6*d*sign,v+.3*d*sign])
    return out
 X=edge(X,1/a.detail); Y=edge(Y,1/a.detail)
if a.probe:
 for x in axis:
    X.extend([x-.55,x+.55]);Y.extend([x+a.feed-.55,x+a.feed+.55])
Z=list(np.linspace(0,h,3 if a.mesh>=3 else 4))+[top,top+a.wall]
for d,lines,r in zip('xyz',[X,Y,Z],[b+36,b+36,40]):
 lines=sorted(set([-r,*lines,r]))
 grid=[]
 for lo,hi in zip(lines,lines[1:]):
    grid.extend(np.linspace(lo,hi,int(np.ceil((hi-lo)/a.mesh))+1)[:-1])
 g.AddLine(d,np.array(grid+[r]))
freq=np.arange(2100,2801)*1e6
ff=[2402e6,2440e6,2480e6]
if a.far:
 nf=fd.CreateNF2FFBox(frequency=ff)
 js=c.AddDump('Ht',dump_type=11,dump_mode=2,file_type=1,frequency=[2440e6])
 box(js,0,[-b,-b,h],[b,b,h])
c.Write2XML(path+'/model.xml')
fd.Run(path,numThreads=1)
for po in P:po.CalcPort(path,freq)
s=P[a.drive-1];S=np.array([po.uf_ref/s.uf_inc for po in P]);zin=s.uf_tot/s.if_tot
np.savez(path+'/ports.npz',f=freq,S=S,Z=zin)
db=20*np.log10(abs(S[a.drive-1]))
print('RESULT',a.name,freq[db.argmin()]/1e6,db.min(),db[[302,340,380]],zin[340],flush=True)
if a.far:
 theta=np.arange(0,181,5);phi=np.arange(0,361,10)
 far=nf.CalcNF2FF(path,ff,theta,phi)
 ii=[302,340,380]
 np.savez(path+'/fields.npz',f=ff,theta=theta,phi=phi,Et=far.E_theta,Ep=far.E_phi,inc=s.uf_inc[ii],pin=s.P_inc[ii],eff=far.Prad/s.P_acc[ii],gain=far.Dmax*far.Prad/s.P_inc[ii])
