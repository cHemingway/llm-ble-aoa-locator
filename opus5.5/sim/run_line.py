"""GCPW thru-line characterisation: Z0, eps_eff, loss from a 2-port sim.

usage: python run_line.py NAME [--h 2.0] [--er 4.4] [--w ..] [--s ..] [--scale 1]
"""
import argparse, json, os, sys, tempfile, shutil
from dataclasses import asdict, replace
import numpy as np
sys.path.insert(0, os.path.dirname(__file__))
import geom, model, openEMS
from run_patch import write_touchstone

HERE = os.path.dirname(os.path.abspath(__file__))
ap = argparse.ArgumentParser()
ap.add_argument("name")
for k in ("h", "er", "tand", "w", "s", "gw"):
    ap.add_argument("--" + k, type=float, default=None)
ap.add_argument("--scale", type=float, default=1.0)
ap.add_argument("--edge", type=float, default=0.225)
ap.add_argument("--subcells", type=int, default=5)
ap.add_argument("--sub-scale", type=float, default=None)
ap.add_argument("--air-scale", type=float, default=None)
ap.add_argument("--length", type=float, default=60.0)
a = ap.parse_args()
p = replace(geom.Params(), **{k: v for k, v in vars(a).items() if k in ("h", "er", "tand", "w", "s", "gw") and v is not None})
lay = geom.thru_line(p, a.length)
mesh = model.Mesh(scale=a.scale, edge=a.edge, sub_cells=a.subcells, end_criteria=1e-5, sub_scale=a.sub_scale, air_scale=a.air_scale)
sim_path = os.path.join(tempfile.gettempdir(), "aoa_sim", "line_" + a.name)
ports, _, info = model.run(lay, mesh, sim_path, excite=0, nf2ff=False)
f = model.FREQ
p1, p2 = ports
s11 = p1.uf_ref / p1.uf_inc
s21 = p2.uf_ref / p1.uf_inc
# reference planes are at the two port starts -> line length = a.length
ph = -np.unwrap(np.angle(s21))
# group delay is unambiguous; pick the 2*pi multiple that matches it
tau = np.gradient(ph, 2 * np.pi * f)
n = np.round((2 * np.pi * f * np.median(tau) - ph) / (2 * np.pi))
ph = ph + 2 * np.pi * np.median(n)
beta = ph / (a.length * 1e-3)
eeff = (beta / (2 * np.pi * f / model.C0)) ** 2
loss_db_per_mm = -20 * np.log10(np.abs(s21)) / a.length   # includes small mismatch
out_dir = os.path.join(HERE, "results", "line", a.name)
os.makedirs(out_dir, exist_ok=True)
S = np.zeros((len(f), 2, 2), complex); S[:, 0, 0] = s11; S[:, 1, 0] = s21; S[:, 0, 1] = s21; S[:, 1, 1] = s11
write_touchstone(os.path.join(out_dir, "thru.s2p"), f, S, comment=f"GCPW thru {a.length} mm, params {json.dumps(asdict(p))}")
i = np.argmin(abs(f - 2.441e9))
meta = dict(name=a.name, params=asdict(p), mesh=mesh.describe(), openEMS=openEMS.__version__, **info,
            ZL_2441=[float(p1.ZL_line[i].real), float(p1.ZL_line[i].imag)], eeff_2441=float(eeff[i]),
            loss_db_per_mm_2441=float(loss_db_per_mm[i]), s11_max_db=float(20 * np.log10(np.abs(s11)).max()))
json.dump(meta, open(os.path.join(out_dir, "meta.json"), "w"), indent=1)
np.savez_compressed(os.path.join(out_dir, "result.npz"), f=f, s11=s11, s21=s21, ZL=p1.ZL_line, eeff=eeff)
shutil.rmtree(sim_path, ignore_errors=True)
print(json.dumps({k: meta[k] for k in ("ZL_2441", "eeff_2441", "loss_db_per_mm_2441", "s11_max_db", "runtime_s")}))
