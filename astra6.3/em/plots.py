from metrics import *
import matplotlib as mpl
mpl.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages
from matplotlib.colors import Normalize
m=np.load('manifold.npz')
co=m['co'];cross=m['cross'];gain=m['gain']
S=matrix('ring');D=diagonal(S)
z=50*(1+D)/(1-D)
p=m['phi'];t=m['theta']
teal='#007565';navy='#183348';gold='#c25c20'
mpl.rcParams.update({'font.size':9,'axes.spines.top':False,'axes.spines.right':False,'axes.grid':True,'grid.alpha':.18,'text.color':navy,'axes.labelcolor':navy,'pdf.fonttype':42})
def save(title,sub):
 fig.text(.055,.93,title,fontsize=19,weight='bold')
 fig.text(.055,.884,sub,fontsize=10,color=teal)
 fig.text(.055,.034,'ORBIT   /   03      •      INTEGRATED EIGHT-PORT PANEL                 SIMULATION     /     PROBE PLANE     /     50 Ω',fontsize=8,color=teal,weight='bold')
 fig.tight_layout(rect=[.033,.055,.97,.85]);pdf.savefig(fig);plt.close(fig)
def grid():
 return plt.subplots(2,2,figsize=(11.69,8.27))
with PdfPages('array.pdf') as pdf:
 fig,ax=grid()
 for i in range(8):
    for a,y,unit in zip(ax.flat,[db(D), (1+abs(D))/(1-abs(D)),z.real,z.imag],['Reflection  /  dB','VSWR','Resistance  /  Ω','Reactance  /  Ω']):
        a.plot(f,y[:,i],label='AE'+str(i+1))
        a.set(xlim=(2340,2540),xlabel='Frequency  /  MHz',ylabel=unit)
 for a in ax.flat:a.axvspan(2402,2480,fc='#daf0ee',zorder=-2)
 ax[0,0].legend(ncol=4,fontsize=7,loc='lower left');ax[0,0].set_ylim(-25,0);ax[0,0].axhline(-10,color=gold,ls=':')
 ax[0,1].set_ylim(1,6)
 save('Integrated panel    /    embedded match',f'41 × 27.63 mm patches on 52 mm centres. Worst in-band Sii {db(D[band]).max():.2f} dB. The shaded interval spans 2402 to 2480 MHz.')
 fig,ax=grid()
 for a,ii in zip(ax.flat[:2],[[1,2,3,4],[5,6,7,8]]):
    for i in ii:
        a.plot(f[band],db(np.delete(S[band,:,i-1],i-1,1)).max(1),label='AE'+str(i))
    a.axhline(-15,color=gold,ls=':');a.set(xlabel='Frequency  /  MHz',ylabel='Strongest coupling  /  dB');a.legend(ncol=2)
 for a,ii in zip(ax.flat[2:],[2,7]):
    for key,lab in [('ring','2.50 mm'),('test','1.95 mm' if ii==7 else 'Dk 4.45 sensitivity')]:
        y=db(data(key+str(ii))[ii-1])
        a.plot(f,y,label=lab)
    a.axhline(-10,color=gold,ls=':');a.set(xlim=(2360,2530),xlabel='Frequency  /  MHz',ylabel=f'AE{ii} reflection  /  dB')
    a.axvspan(2402,2480,fc='#daf0ee',zorder=-2);a.legend()
 save('Coupling and numerical sensitivity','Top curves show the strongest path to any inactive port. AE2 varies Dk from 4.56 to 4.45. Only AE7 was refined. Mesh convergence remains open.')
 for k,fr in enumerate(m['f']):
    fig,ax=plt.subplots(2,4,figsize=(11.69,8.27))
    for i,a in enumerate(ax.flat):
        sc=np.sqrt(gain[k,i]/(abs(co[k,:,:,i])**2+abs(cross[k,:,:,i])**2).max())
        for j,label,c in [(9,'E',teal),(0,'H',gold)]:
            for field,ls,pol in [(co,'-','co'),(cross,':','cross')]:
                u=field[k,:,:,i]
                a.plot(np.r_[-t[:0:-1],t],db(sc*np.r_[u[:0:-1,j+18],u[:,j]]),color=c,ls=ls,label=label+' '+pol)
        a.set(xlim=(-90,90),ylim=(-32,6),xticks=[-90,-45,0,45,90],title='AE'+str(i+1),xlabel='Angle  /  °',ylabel='Gain  /  dBi' if i%4==0 else '')
    ax[0,0].legend(fontsize=7)
    save(f'Embedded patterns    /    {fr/1e6:.0f} MHz','Teal shows the Y plane, orange the X plane. Solid lines show co-polarisation and dotted lines show cross-polarisation.')
 for kind in ['phase','current','3D']:
    fig=plt.figure(figsize=(11.69,8.27))
    for i in range(8):
        a=fig.add_subplot(2,4,i+1,projection='3d' if kind=='3D' else None)
        a.grid(False);a.set_title('AE'+str(i+1))
        if kind=='phase':
            im=a.pcolormesh(p,t[:19],np.angle(co[1,:19,:,i],deg=True),vmin=-180,vmax=180,cmap='twilight',shading='nearest',rasterized=True)
            a.set(xlabel='Azimuth  /  °',ylabel='From normal  /  °')
        elif kind=='current':
            h=np.load(f'runs/ring{i+1}/Ht.npz');J=np.linalg.norm(h['H'][:2,0],axis=0)
            im=a.pcolormesh(h['x']*1000,h['y']*1000,db(J/J.max()),cmap='magma',vmin=-55,vmax=0,shading='nearest',rasterized=True)
            a.set(xlabel='X  /  mm',ylabel='Y  /  mm',aspect='equal',ylim=(78,-78))
        else:
            P,T=np.meshgrid(np.deg2rad(p),np.deg2rad(t))
            r=np.sqrt(abs(co[1,:,:,i])**2+abs(cross[1,:,:,i])**2);r/=r.max()
            a.plot_surface(r*np.sin(T)*np.cos(P),r*np.sin(T)*np.sin(P),r*np.cos(T),facecolors=plt.cm.viridis(r),linewidth=0)
            a.set(xlim=(-1,1),ylim=(-1,1),zlim=(-.5,1));a.set_box_aspect((2,2,1.5))
        if kind!='3D':fig.colorbar(im,ax=a,orientation='horizontal',pad=.22)
    save({'phase':'Co-polar phase    /    degrees','current':'Surface current proxy    /    relative dB','3D':'Normalised field magnitude'}[kind],'2440 MHz. Each element driven independently. Fields exclude the rear distribution network, switches and cable.')
