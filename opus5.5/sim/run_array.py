"""Full 8-element array simulation (one excitation per run).

The array is point-symmetric (C2) about the origin, so only NW, N, NE, E are
excited; the other four columns of S and embedded patterns follow by
rotation (assemble_array.py). usage: python run_array.py ELEMENT [--no-lid] [--scale 1]
"""
import argparse, json, os, sys, tempfile, shutil
from dataclasses import asdict, replace
import numpy as np
sys.path.insert(0, os.path.dirname(__file__))
import geom, model, openEMS
from run_patch import THETA, PHI, FF_FREQS

HERE = os.path.dirname(os.path.abspath(__file__))
ap = argparse.ArgumentParser()
ap.add_argument("element", choices=geom.ELEMENT_ORDER)
ap.add_argument("--no-lid", action="store_true")
ap.add_argument("--scale", type=float, default=1.0)
ap.add_argument("--tag", default="")
a = ap.parse_args()
p = replace(geom.Params(), lid=not a.no_lid)
lay = geom.array_layout(p)
mesh = model.Mesh(scale=a.scale, end_criteria=1e-4)
i = geom.ELEMENT_ORDER.index(a.element)
name = ("lid" if p.lid else "nolid") + a.tag
sim_path = os.path.join(tempfile.gettempdir(), "aoa_sim", f"array_{name}_{a.element}")
ports, nf, info = model.run(lay, mesh, sim_path, excite=i, nf2ff=True)
f = model.FREQ
inc = ports[i].uf_inc
scol = np.array([pt.uf_ref / inc for pt in ports])             # S[:, i]
res = nf.CalcNF2FF(sim_path, FF_FREQS, THETA, PHI, center=[0, 0, p.h * 1e-3], read_cached=False)  # metres
Pinc = np.interp(FF_FREQS, f, np.real(ports[i].P_inc))
out_dir = os.path.join(HERE, "results", "array", name)
os.makedirs(out_dir, exist_ok=True)
np.savez_compressed(os.path.join(out_dir, f"exc_{a.element}.npz"), f=f, scol=scol,
                    E_theta=np.array(res.E_theta), E_phi=np.array(res.E_phi), Prad=np.abs(np.array(res.Prad)),
                    Dmax=np.abs(np.array(res.Dmax)), P_inc=Pinc, nf2ff_center_m=np.array([0, 0, p.h * 1e-3]), theta=THETA, phi=PHI, ff_freqs=FF_FREQS)
meta = dict(element=a.element, params=asdict(p), mesh=mesh.describe(), openEMS=openEMS.__version__, **info,
            path_lengths=lay.path_lengths())
json.dump(meta, open(os.path.join(out_dir, f"exc_{a.element}.json"), "w"), indent=1)
shutil.rmtree(sim_path, ignore_errors=True)
print(json.dumps({"element": a.element, **info, "S_ii_band_worst_db":
      float(20 * np.log10(np.abs(scol[i][(f >= 2.402e9) & (f <= 2.48e9)])).max())}))
