"""Phase-referenced fields. The far-field arrays use axes frequency, theta, phi, excitation."""
from metrics import *
cases=[np.load('runs/'+x+'/fields.npz') for x in ports('ring')]
def series(k):return np.stack([d[k] for d in cases],-1)
freq,phi,theta=[cases[0][x] for x in ['f','phi','theta']]
Et,Ep=[series(k)/series('inc')[:,None,None,:] for k in ['Et','Ep']]
p=np.deg2rad(phi[:,None])
co=Et*np.sin(p)+Ep*np.cos(p)
cross=Et*np.cos(p)-Ep*np.sin(p)
eff=series('eff')
gain=series('gain')
assert np.isfinite(co).all() and np.isfinite(cross).all()
assert np.allclose(co[:,0,0],co[:,0,9],rtol=1e-4)
assert (eff>0).all() and (eff<=1).all()
np.savez_compressed('manifold.npz',f=freq,theta=theta,phi=phi,Et=Et,Ep=Ep,co=co,cross=cross,eff=eff,gain=gain)
power=abs(co)**2+abs(cross)**2
scale=gain[:,None,None,:]/power.max(axis=(1,2),keepdims=True)
def dB(v):return 10*np.log10(np.maximum(v,1.e-18))
with open('fields.csv','w') as out:
    w=csv.writer(out)
    w.writerow(['MHz','port','radiated_pct_of_accepted','peak_realised_dBi','broadside_co_dBi','min_co_in_cone_dBi','max_cross_in_cone_dBi','phase_at_boresight_deg'])
    for i,fr in enumerate(freq):
        c=dB(abs(co[i])**2*scale[i])
        x=dB(abs(cross[i])**2*scale[i])
        region=(theta<=45,slice(None))
        print(fr/1e6,'MHz, radiation/accepted %',100*eff[i].min(),100*eff[i].max(),'peak realised dBi',dB(gain[i]).min(),dB(gain[i]).max())
        for j in range(8):
            w.writerow([fr/1e6,j+1,100*eff[i,j],dB(gain[i,j]),c[0,0,j],c[region][:,:,j].min(),x[region][:,:,j].max(),np.angle(co[i,0,0,j],deg=True)])
