import marimo

__generated_with = "0.26.1"
app = marimo.App(width="medium")

@app.cell
def _():
    import marimo as mo
    import numpy as np
    import matplotlib.pyplot as plt
    from scipy.special import ellipk
    from scipy.optimize import brentq
    from pathlib import Path
    import pint
    import csv
    u = pint.UnitRegistry()
    root = Path(__file__).resolve().parents[1]
    return Path, brentq, csv, ellipk, mo, np, plt, root, u

@app.cell
def _(mo):
    mo.md("""
    # Orbit   /   direction receiver
    **Engineering study   ·   revision 03**  
    Orange markers vary with the calculator. Stored openEMS curves describe the nominal panel and labelled sensitivity trials. Re-run the solver to change them. Live controls require Marimo. All RF powers, currents and room errors are scenario values unless explicitly labelled as solver results.
    """)
    return

@app.cell
def _(mo):
    def control(label,lo,hi,default,step):
        return mo.ui.slider(lo,hi,value=default,step=step,show_value=True,label=label)
    freq=control('MHz',2402,2480,2440,1)
    dk=control('Core effective Dk',4.,4.9,4.56,.01)
    depth=control('Patch height (mm)',1.,2.,1.2906,.0001)
    feed=control('Feed offset (mm)',4.,11.,9.35,.05)
    pitch=control('Pitch (mm)',40,85,52,1)
    mo.vstack([mo.md('## 01   /   Radiator and feed'),mo.hstack([freq,dk,depth],wrap=True),mo.hstack([feed,pitch])])
    return control, depth, dk, feed, freq, pitch

@app.cell
def _(brentq, depth, dk, ellipk, feed, freq, mo, np, pitch, u):
    c=299792458.
    f=(freq.value*u.MHz).to('Hz').magnitude
    h=(depth.value*u.mm).to('m').magnitude
    er=dk.value
    lam=c/f
    d=pitch.value*1e-3
    w=.041
    L=.02763
    def ee(r,e):
        return (e+1)/2+(e-1)/2/np.sqrt(1+12/r)
    eps=ee(w/h,er)
    dl=.412*h*(eps+.3)*(w/h+.264)/((eps-.258)*(w/h+.8))
    f0=c/(2*(L+2*dl)*np.sqrt(eps))
    w0=lam/2*np.sqrt(2/(er+1))
    l0=lam/(2*np.sqrt(eps))-2*dl
    rin=125*np.sin(np.pi*feed.value*1e-3/L)**2
    def micro(width):
        r=width/.0002104
        return (60*np.log(8/r+r/4) if r<1 else 120*np.pi/(r+1.393+.667*np.log(r+1.444)))/np.sqrt(ee(r,4.4))
    def cpw(width,gap=.00025,die=.0002104):
        k=width/(width+2*gap)
        k1=np.tanh(np.pi*width/(4*die))/np.tanh(np.pi*(width+2*gap)/(4*die))
        a=ellipk(k*k)/ellipk(1-k*k)
        b=ellipk(k1*k1)/ellipk(1-k1*k1)
        return 60*np.pi/(np.sqrt((a+4.4*b)/(a+b))*(a+b))
    ms,gcp=[brentq(lambda x:fn(x)-50,.00005,.001) for fn in (micro,cpw)]
    mo.md(f"""
    | Quantity | First-order result |
    |---|---:|
    | Wavelength / alias-free pitch over full hemisphere | {lam*1e3:.2f} / {lam*500:.2f} mm |
    | Effective permittivity / extension per edge | {eps:.3f} / {dl*1e3:.3f} mm |
    | Initial width / length using 41 mm fringing model | {w0*1e3:.2f} / {l0*1e3:.2f} mm |
    | 27.63 mm patch resonance / probe resistance | {f0/1e6:.0f} MHz / {rin:.1f} Ω |
    | Dk ±0.2 and etch ±0.10 mm shifts, magnitudes | {f0*.1/er/1e6:.1f} and {f0*.0001/(L+2*dl)/1e6:.1f} MHz |
    | 50 Ω microstrip / grounded CPW with 0.25 mm slot | {ms*1e3:.3f} / {gcp*1e3:.3f} mm |
    | Routed 0.36 mm, zero-thickness estimate | {micro(.00036):.1f} Ω |
    | Far field from square board diagonal, 2D²/λ | {2*.156**2*2/lam:.2f} m |
    | Pitch in wavelengths / ±45° scan limit | {d/lam:.3f} / {lam/(1+np.sin(np.pi/4))*1e3:.2f} mm |

    The probe estimate assumes a 125 Ω edge resistance. The line equations neglect copper thickness and coating. Confirm impedance with the fabricator. The patch model neglects the probe inductance and radome.
    """)
    return c, d, ee, f, f0, lam, rin

@app.cell
def _(f0, mo, np, plt, rin, root):
    _fig,_ax=plt.subplots(1,2,figsize=(10,3.6))
    for _name in ('ring1','ring2','ring4','ring7','test7'):
        _a=np.load(root/'em/runs'/_name/'ports.npz')
        _hz=_a['f']
        _ax[0].plot(_hz/1e6,20*np.log10(abs(_a['S'][int(_name[-1])-1])),label=_name)
    _z=rin/(1+22j*(_hz/f0-f0/_hz))
    _ax[0].plot(_hz/1e6,20*np.log10(abs((_z-50)/(_z+50))),'--',color='orange',label='cavity Q=22')
    _ax[0].set(xlim=(2300,2690),ylim=(-35,0),ylabel='Sii (dB)',xlabel='MHz')
    _ax[0].axvspan(2402,2480,alpha=.12)
    _ax[0].legend(fontsize=7)
    fields=np.load(root/'em/manifold.npz')
    for _i in range(8):
        _a=fields['co'][1,:,9,_i]
        _ax[1].plot(fields['theta'],20*np.log10(abs(_a/_a[0])),label='AE%d'%(_i+1))
    _ax[1].set(xlim=(0,90),ylim=(-25,5),ylabel='Co-polar E cut (dB re normal)',xlabel='Angle from normal (°)')
    _ax[1].legend()
    _fig.tight_layout()
    mo.vstack([mo.md("**Recorded solver output**   /   selected ports and finer AE7 grid, then embedded fields at 2440 MHz"),_fig])
    return (fields,)

@app.cell
def _(control,mo):
    distance=control('Range (m)',1,15,5,1)
    temperature=control('Temperature swing (K)',0,70,25,1)
    noise=control('Assumed NF (dB)',4,20,10,1)
    tx=control('Beacon EIRP (dBm)',-30,4,-4,1)
    mo.vstack([mo.md('## 02   /   Link and phase budgets'),mo.hstack([distance,temperature,noise,tx],wrap=True)])
    return distance,noise,temperature,tx

@app.cell
def _(distance,ee,f,fields,lam,mo,noise,np,temperature,tx):
    _fspl=20*np.log10(4*np.pi*distance.value/lam)
    _gain=10*np.log10(np.interp(f,fields['f'],fields['gain'][:,0]))
    _e=ee(.36/.2104,4.4)
    _line=.088*(8.686*np.pi*np.sqrt(_e)*.019/lam+2)
    _rx=tx.value-_fspl+_gain-3-1.2-_line-1.0
    _floor=-174+10*np.log10(2e6)+noise.value
    _phi=360*.000012893*np.sqrt(_e)/lam
    mo.md(f"""
    Assume 3 dB polarization penalty, two 0.6 dB switches, 1 dB jumper and transition allowance. The 88 mm microstrip estimate includes bulk dielectric loss plus 2 dB/m conductor loss. Arbitrary linear polarization can fade much deeper.

    * FSPL {_fspl:.1f} dB, simulated AE1 peak {_gain:.2f} dBi, line {_line:.2f} dB.
    * Input {_rx:.1f} dBm, 2 MHz noise {_floor:.1f} dBm, SNR **{_rx-_floor:.1f} dB** before interference and quantization.
    * Trace differential {_phi:.1f}°, slope {_phi/f*1e6:.3f}°/MHz, thermal change {_phi*temperature.value*90e-6:.2f}° at an assumed 90 ppm/K delay coefficient. Calibrate switch paths independently.
    """)
    return

@app.cell
def _(control,mo):
    guard=control('Guard (µs)',.5,3.5,2.,.25)
    offset=control('Residual CFO (Hz)',0,8000,1000,100)
    phase=control('Phase RMS (°)',1,30,6,1)
    mo.vstack([mo.md('## 03   /   Capture and steering'),mo.hstack([guard,offset,phase],wrap=True)])
    return guard,offset,phase

@app.cell
def _(d,guard,lam,mo,np,offset,phase,plt):
    _rate=16e6
    _slot=4e-6
    _angle=np.linspace(-90,90,721)
    _a=np.deg2rad(_angle)
    _fig,_ax=plt.subplots(1,2,figsize=(10,3.4))
    _phi=2*np.pi*d/lam*np.sin(_a)
    _ax[0].plot(_angle,np.angle(np.exp(1j*_phi),deg=True))
    _ax[0].set(xlabel='Incidence (°)',ylabel='Wrapped pair phase (°)')
    _notes=[]
    for _n in (2,3):
        _xy=np.indices((_n,_n)).reshape(2,-1).T-(_n-1)/2
        if _n==3: _xy=_xy[np.any(_xy!=0,axis=1)]
        _steer=np.exp(1j*_xy[:,0,None]*(_phi-2*np.pi*d/lam*np.sin(np.pi/4)))
        _ax[1].plot(_angle,20*np.log10(np.maximum(1e-4,abs(_steer.mean(0)))),label=f'{len(_xy)} elements')
        _notes.append(f'{len(_xy)} elements scan in {_slot*len(_xy)*1e6:.0f} µs, ideal normal-angle RMS {phase.value/(2*np.pi*d/lam*np.linalg.norm(_xy[:,0])):.2f}°')
    _ax[1].set(xlabel='Incidence (°)',ylabel='Steered to 45° (dB)',ylim=(-35,1));_ax[1].legend()
    _fig.tight_layout()
    mo.vstack([mo.md(f"""
    A 62.5 ns sample clock yields 64 samples per slot, **{int(round((_slot-guard.value*1e-6)*_rate))} usable**. The selected guard exceeds the switch amplitude specification by {guard.value-.5:.2f} µs. Establish phase settling separately. Residual rotation per slot is {360*offset.value*_slot:.2f}°. Mix by exp(−j2πft) before integration and refine f from repeated port phases.

    16,380 words occupy {16380*4:,} bytes over {16380/_rate*1e3:.4f} ms. Sustained input is {_rate*4/1e6:.0f} MB/s. Each 240 MHz core has {240e6/_rate:.0f} cycles/sample. At five scheduled captures per second per tag, budget {5*16380*4/1e3:.1f} kB/s per tag internally, before any acquisition overhead.

    {' · '.join(_notes)}. Independent phase noise only. Sensitivity degrades as 1/cos(angle).
    """),_fig])
    return

@app.cell
def _(control,mo):
    height=control('Ceiling (m)',2.3,4.,2.7,.1)
    separation=control('Receiver separation (m)',.4,5.,2.4,.2)
    sigma=control('Angular RMS (°)',1,12,3,1)
    echo=control('Biased rays (%)',0,50,10,5)
    mo.vstack([mo.md('## 04   /   Two receivers in a 6 × 4 m room'),mo.hstack([height,separation,sigma,echo],wrap=True)])
    return echo,height,separation,sigma

@app.cell
def _(echo,height,mo,np,plt,separation,sigma):
    _rng=np.random.default_rng(43)
    _h=height.value-1
    _r=np.array([[3-separation.value/2,2,height.value],[3+separation.value/2,2,height.value]])
    _pos=_rng.uniform([0,0,1],[6,4,1],(4000,3))
    _v=_pos[:,None,:]-_r
    _valid=(np.linalg.norm(_v[:,:,:2],axis=-1)<=_h).all(axis=1)
    _fig,_ax=plt.subplots(1,2,figsize=(10,3.4))
    _ax[0].set(xlim=(0,6),ylim=(0,4),aspect='equal',xlabel='X (m)',ylabel='Y (m)')
    for _x,_y,_ in _r:
        _ax[0].add_patch(plt.Circle((_x,_y),_h,alpha=.2));_ax[0].plot(_x,_y,'ko')
    _msg='No two-receiver coverage in this sample'
    if _valid.any():
        _u=_v[_valid]/np.linalg.norm(_v[_valid],axis=-1,keepdims=True)
        _u+=_rng.normal(0,np.deg2rad(sigma.value),_u.shape)
        _u[:,:,0]+=np.deg2rad(14)*(_rng.random(_u.shape[:2])<echo.value/100)
        _u/=np.linalg.norm(_u,axis=-1,keepdims=True)
        _P=np.eye(3)-_u[:,:,:,None]*_u[:,:,None,:]
        _est=np.linalg.solve(_P.sum(1),(_P@_r[:,:,None]).sum(1))[:,:,0]
        _err=np.linalg.norm(_est-_pos[_valid],axis=1)
        _msg=f'Median 3D error {np.median(_err):.2f} m, P90 {np.percentile(_err,90):.2f} m, {100*np.mean(_err<=.5):.1f}% within 0.5 m'
        _ax[1].plot(np.sort(_err),np.arange(1,len(_err)+1)/len(_err))
    _ax[1].set(xlabel='3D error (m)',ylabel='Conditional CDF',xlim=(0,2),ylim=(0,1));_ax[1].axvline(.5,color='orange')
    _fig.tight_layout()
    mo.vstack([mo.md(f"""4,000 uniform locations at 1 m height. Both ±45° cones see **{100*_valid.mean():.1f}%** of the floor sample. One cone covers {np.pi*_h**2:.1f} m² before wall clipping. Normal single-ray lateral scale {_h*np.tan(np.deg2rad(sigma.value)):.2f} m.

    {_msg}. Least-squares line intersection, independent tangent perturbations and intermittent 14° equivalent horizontal bias. This excludes missed packets, room geometry and correlated reflections."""),_fig])
    return

@app.cell
def _(control,mo):
    eff=control('Buck efficiency (%)',75,96,90,1)
    fee=control('USD per extended feeder',0,10,3,1)
    mo.vstack([mo.md('## 05   /   Power and procurement'),mo.hstack([eff,fee])])
    return eff,fee

@app.cell
def _(csv,eff,fee,mo,root):
    _p=.85*3.3
    _loss=_p*(100/eff.value-1)
    _rows=list(csv.DictReader(open(root/'hardware/fab/cost.csv',encoding='utf-8-sig')))
    _tab=['| Boards | Parts | PCB | Placement | Setup | Feeders | PCBA | With jumper + C3 |','|---|---:|---:|---:|---:|---:|---:|---:|']
    for _r in _rows:
        _q=int(_r['quantity'])
        _vals=[float(_r[k]) for k in ['parts','pcb','placement','setup']]+[13*fee.value/_q]
        _tab.append('| '+str(_q)+' | '+' | '.join(f'{v:.2f}' for v in _vals+[sum(_vals),sum(_vals)+5])+' |')
    mo.vstack([mo.md(f"""Assumed 500 mA S3 plus 350 mA bridge peak. The 3.3 V rail delivers {_p:.2f} W. At 5 V the source supplies {_p*100/eff.value/5:.2f} A, with {_loss:.2f} W converter loss and {_loss*100:.0f} K rise at an illustrative 100 K/W. Use a dedicated source advertising at least 1.5 A. Passive Rd alone cannot establish the host current allowance.

    **USD per board, scenario only.** Catalogue tiers plus USD 9.74 per PCB and 24 per lot, 25 setup, 57 placements at 0.015, 13 extended feeders. Excludes minimum buys, shipping, tax, case and rework. Replace with a current quotation."""),mo.md('\n'.join(_tab))])
    return

if __name__ == "__main__":
    app.run()
