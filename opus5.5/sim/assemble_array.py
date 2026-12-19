"""Assemble the 8x8 S-matrix and embedded element patterns from the four
C2-symmetric excitations (run_array.py), and estimate phase centres.

usage: python assemble_array.py [lid|nolid]
outputs in results/array/<name>/: array.s8p, embedded_patterns.npz, summary.json
"""
import json, os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(__file__))
import geom, model
from run_patch import write_touchstone

HERE = os.path.dirname(os.path.abspath(__file__))
name = sys.argv[1] if len(sys.argv) > 1 else "lid"
d_dir = os.path.join(HERE, "results", "array", name)
EL = geom.ELEMENT_ORDER
idx = {n: i for i, n in enumerate(EL)}
perm = np.array([idx[geom.C2_IMAGE[n]] for n in EL])       # element -> its C2 image

runs = {}
for n in ("NW", "N", "NE", "E"):
    fn = os.path.join(d_dir, f"exc_{n}.npz")
    if os.path.exists(fn):
        runs[n] = dict(np.load(fn))
if len(runs) < 4:
    sys.exit(f"only {sorted(runs)} available")
f = runs["NW"]["f"]
nf = len(f)
S = np.full((nf, 8, 8), np.nan + 0j)
for n, r in runs.items():
    j = idx[n]
    S[:, :, j] = r["scol"].T
    S[:, perm, perm[j]] = r["scol"].T                      # S[s(a), s(j)] = S[a, j]
assert not np.isnan(S).any()
recip = np.nanmax(np.abs(S - S.transpose(0, 2, 1)))
th, ph, ff = runs["NW"]["theta"], runs["NW"]["phi"], runs["NW"]["ff_freqs"]
Et = np.zeros((8, len(ff), len(th), len(ph)), complex)
Ep = np.zeros_like(Et)
Pinc = np.zeros((8, len(ff)))
p0 = geom.Params()
for n, r in runs.items():
    # runs made before the fix passed the nf2ff centre in mm to an argument that takes metres
    # (centre at z = h metres). Move the phase reference back to z = h mm: the far field of a
    # reference point shifted by dz along z changes by exp(-j k dz (1 - cos theta)) (up to a constant).
    if "nf2ff_center_m" not in r:
        dz = (p0.h - p0.h * 1e-3) * 1e3                               # mm
        tt = np.radians(r["theta"])[None, :, None]
        kk = (2 * np.pi * r["ff_freqs"] / model.C0 * 1e-3)[:, None, None]
        corr = np.exp(-1j * kk * dz * (1 - np.cos(tt)))
        r["E_theta"] = r["E_theta"] * corr
        r["E_phi"] = r["E_phi"] * corr
    j = idx[n]
    Et[j], Ep[j], Pinc[j] = r["E_theta"], r["E_phi"], r["P_inc"]
    # rotation by 180 deg about z: E(theta, phi) of the image = E(theta, phi - 180) of the original
    k = len(ph) // 2
    assert abs(ph[k] - 180) < 1e-9
    Et[perm[j]] = np.roll(r["E_theta"], k, axis=-1)
    Ep[perm[j]] = np.roll(r["E_phi"], k, axis=-1)
    Pinc[perm[j]] = r["P_inc"]

# co-pol (Ludwig-3, y-polarised): E_co = E_theta sin(phi) + E_phi cos(phi)
PH = np.radians(ph)[None, None, :]
Eco = Et * np.sin(PH) + Ep * np.cos(PH)
Ecx = Et * np.cos(PH) - Ep * np.sin(PH)
U = (np.abs(Et) ** 2 + np.abs(Ep) ** 2) / (2 * 376.730313668)
Greal = 4 * np.pi * U / Pinc[:, :, None, None]

# phase centre (in-plane): fit arg(E_co) = a + k0 (x sin(t) cos(p) + y sin(t) sin(p)) over theta <= 40 deg.
# A z term is not fitted: over a +-40 deg cone cos(theta) is nearly constant and z trades off against
# the constant phase (an earlier fit with z returned meaningless ~200 mm values).
T, P = np.meshgrid(np.radians(th), np.radians(ph), indexing="ij")
sel = np.degrees(T) <= 40
pc = np.zeros((8, len(ff), 3))
pc_rms = np.zeros((8, len(ff)))
lay0 = geom.array_layout(geom.Params())
centres = {c[0]: (c[1], c[2]) for c in lay0.patches}
for e in range(8):
    cx, cy = centres[EL[e]]
    for fi, fr in enumerate(ff):
        k0 = 2 * np.pi * fr / model.C0 * 1e-3       # rad/mm
        ref = k0 * (cx * np.sin(T) * np.cos(P) + cy * np.sin(T) * np.sin(P))
        res = np.angle(Eco[e, fi] * np.exp(-1j * ref))[sel]
        res = np.angle(np.exp(1j * (res - np.angle(np.mean(np.exp(1j * res))))))   # centre the wrap
        A = np.stack([np.ones(sel.sum()), k0 * (np.sin(T) * np.cos(P))[sel], k0 * (np.sin(T) * np.sin(P))[sel]], 1)
        sol, *_ = np.linalg.lstsq(A, res, rcond=None)
        pc[e, fi] = [cx + sol[1], cy + sol[2], 0.0]
        pc_rms[e, fi] = np.degrees(np.sqrt(np.mean((A @ sol - res) ** 2)))

write_touchstone(os.path.join(d_dir, "array.s8p"), f, S,
                 comment=f"8-element AoA array ({name}); port order {','.join(EL)}\n"
                         "ports at the leaf-switch end of each feed; built from 4 excitations + C2 symmetry")
np.savez_compressed(os.path.join(d_dir, "embedded_patterns.npz"), elements=np.array(EL), theta=th, phi=ph,
                    freqs=ff, E_theta=Et, E_phi=Ep, E_co=Eco, E_cx=Ecx, G_realised=Greal, P_inc=Pinc,
                    phase_centre_mm=pc, phase_centre_fit_rms_deg=pc_rms, nf2ff_centre="array centre (0,0) at the top copper plane z=h")
band = (f >= 2.402e9) & (f <= 2.48e9)
SdB = 20 * np.log10(np.abs(S))
summ = dict(name=name, elements=EL, reciprocity_max_abs_diff=float(recip),
            Sii_worst_band_db={EL[i]: float(SdB[band, i, i].max()) for i in range(8)},
            coupling_worst_band_db={f"{EL[i]}-{EL[j]}": float(SdB[band, i, j].max())
                                    for i in range(8) for j in range(i + 1, 8)},
            boresight_realised_gain_dbi={EL[e]: [float(10 * np.log10(Greal[e, fi, 0, 0])) for fi in range(len(ff))] for e in range(8)},
            phase_centre_offset_xy_mm={EL[e]: [[round(float(pc[e, fi, 0] - centres[EL[e]][0]), 2),
                                                round(float(pc[e, fi, 1] - centres[EL[e]][1]), 2)]
                                               for fi in range(len(ff))] for e in range(8)},
            phase_centre_fit_rms_deg={EL[e]: [round(float(v), 1) for v in pc_rms[e]] for e in range(8)},
            ff_freqs=ff.tolist())
json.dump(summ, open(os.path.join(d_dir, "summary.json"), "w"), indent=1)
worst = max(summ["coupling_worst_band_db"].items(), key=lambda kv: kv[1])
print(json.dumps(dict(reciprocity=recip, Sii=summ["Sii_worst_band_db"], worst_coupling=worst), indent=1))
