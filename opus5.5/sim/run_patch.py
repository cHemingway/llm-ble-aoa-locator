"""Single-patch openEMS simulation with post-processing.

usage: python run_patch.py NAME [--h 2.0] [--er 4.4] [--L ..] [--W ..] [--y0 ..]
                                [--lid] [--lid-er 2.8] [--scale 1.0] [--no-ff]
Results go to sim/results/patch/NAME/: s11.s1p, result.npz, meta.json
"""
from __future__ import annotations

import argparse, json, os, shutil, sys, tempfile, time
from dataclasses import asdict, replace
import numpy as np

sys.path.insert(0, os.path.dirname(__file__))
import geom, model
import openEMS

HERE = os.path.dirname(os.path.abspath(__file__))
FF_FREQS = np.array([2.402e9, 2.441e9, 2.480e9])
THETA = np.arange(0, 181, 5.0)
PHI = np.arange(0, 360, 5.0)


def write_touchstone(fn, f, S, z0=50.0, comment=""):
    """S: (nf, n, n) complex. Touchstone v1, RI format."""
    n = S.shape[1]
    with open(fn, "w") as fh:
        for line in comment.splitlines():
            fh.write(f"! {line}\n")
        fh.write(f"# HZ S RI R {z0}\n")
        for k, fk in enumerate(f):
            vals = []
            # Touchstone order: for n<=2 row-major S11 S21 S12 S22 (n=2 special); n>=3 row-major
            if n == 2:
                order = [(0, 0), (1, 0), (0, 1), (1, 1)]
            else:
                order = [(i, j) for i in range(n) for j in range(n)]
            for (i, j) in order:
                vals += [S[k, i, j].real, S[k, i, j].imag]
            if n <= 2:
                fh.write(f"{fk:.6e} " + " ".join(f"{v:.6e}" for v in vals) + "\n")
            else:
                for r in range(n):
                    row = vals[2 * n * r: 2 * n * (r + 1)]
                    fh.write((f"{fk:.6e} " if r == 0 else "  ") + " ".join(f"{v:.6e}" for v in row) + "\n")


def far_field(nf, sim_path, port, center):
    res = nf.CalcNF2FF(sim_path, FF_FREQS, THETA, PHI, center=center, read_cached=False)
    out = {}
    Pinc = np.interp(FF_FREQS, model.FREQ, np.real(port.P_inc))
    out["E_theta"] = np.array(res.E_theta)        # [f][theta][phi]
    out["E_phi"] = np.array(res.E_phi)
    # openEMS' nf2ff returns Prad (and so Dmax) with a negative sign for this
    # box orientation; the magnitudes are correct (checked: Dmax*eff = 4*pi*Umax/Pinc)
    out["Prad"] = np.abs(np.array(res.Prad))
    out["Dmax"] = np.abs(np.array(res.Dmax))
    out["P_inc"] = Pinc
    out["eff_total"] = out["Prad"] / Pinc          # radiated / incident (incl. mismatch + loss)
    out["G_realised_max_dBi"] = 10 * np.log10(out["Dmax"] * out["eff_total"])
    # realised gain pattern (dBi)
    U = (np.abs(out["E_theta"]) ** 2 + np.abs(out["E_phi"]) ** 2) / (2 * model.Z0 if hasattr(model, "Z0") else 2 * 376.730313668)
    r = 1.0
    out["G_realised_dBi"] = 10 * np.log10(4 * np.pi * U * r**2 / Pinc[:, None, None] + 1e-30)
    out["theta"] = THETA; out["phi"] = PHI; out["ff_freqs"] = FF_FREQS
    return out


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("name")
    for k in ("h", "er", "tand", "L", "W", "y0", "g", "w", "s", "lid_er", "lid_gap", "lid_t"):
        ap.add_argument("--" + k.replace("_", "-"), type=float, default=None, dest=k)
    ap.add_argument("--lid", action="store_true")
    ap.add_argument("--scale", type=float, default=1.0)
    ap.add_argument("--edge", type=float, default=0.225, help="metal-edge mesh resolution, mm")
    ap.add_argument("--no-ff", action="store_true")
    ap.add_argument("--feed-len", type=float, default=25.0)
    ap.add_argument("--stub-dist", type=float, default=None, help="junction distance from patch edge, mm")
    ap.add_argument("--stub-legs", default=None, help="e.g. L:26.25,R:4")
    a = ap.parse_args(argv)
    kw = {k: v for k, v in vars(a).items() if k in geom.Params.__dataclass_fields__ and v is not None and k != "lid"}
    p = replace(geom.Params(), **kw, lid=a.lid)
    stub = None
    if a.stub_dist is not None:
        stub = (a.stub_dist, [(t.split(":")[0], float(t.split(":")[1])) for t in a.stub_legs.split(",")])
    lay = geom.single_patch(p, a.feed_len, stub)
    mesh = model.Mesh(scale=a.scale, edge=a.edge)
    out_dir = os.path.join(HERE, "results", "patch", a.name)
    os.makedirs(out_dir, exist_ok=True)
    sim_path = os.path.join(tempfile.gettempdir(), "aoa_sim", "patch_" + a.name)
    ports, nf, info = model.run(lay, mesh, sim_path, excite=0, nf2ff=not a.no_ff)
    pt = ports[0]
    s11 = pt.uf_ref / pt.uf_inc
    zin = pt.uf_tot / pt.if_tot
    res = dict(f=model.FREQ, s11=s11, zin=zin, ZL=pt.ZL_line, beta=np.array(pt.beta),
               ref_to_edge_mm=lay.path_lengths()["P"])
    if not a.no_ff:
        ff = far_field(nf, sim_path, pt, center=[0, 0, p.h * 1e-3])  # nf2ff centre is in metres
        res.update(ff)
    np.savez_compressed(os.path.join(out_dir, "result.npz"), **res)
    write_touchstone(os.path.join(out_dir, "s11.s1p"), model.FREQ, s11[:, None, None],
                     comment=f"single patch {a.name}\nparams {json.dumps(asdict(p))}\nref plane: port start (switch end of a {a.feed_len} mm feed)")
    s11db = 20 * np.log10(np.abs(s11))
    band = (model.FREQ >= 2.402e9) & (model.FREQ <= 2.480e9)
    meta = dict(name=a.name, params=asdict(p), mesh=mesh.describe(), openEMS=openEMS.__version__,
                **info, f_min_s11=float(model.FREQ[np.argmin(s11db)]), s11_min_db=float(s11db.min()),
                s11_band_worst_db=float(s11db[band].max()),
                bw10_mhz=float((s11db < -10).sum() * (model.FREQ[1] - model.FREQ[0]) / 1e6),
                feed_len=a.feed_len, stub=stub, layout_path_len=lay.path_lengths())
    if not a.no_ff:
        meta["G_realised_max_dBi"] = res["G_realised_max_dBi"].tolist()
        meta["eff_total"] = res["eff_total"].tolist()
    json.dump(meta, open(os.path.join(out_dir, "meta.json"), "w"), indent=1)
    shutil.rmtree(sim_path, ignore_errors=True)
    print(json.dumps({k: meta[k] for k in ("name", "ncells", "runtime_s", "f_min_s11", "s11_min_db", "s11_band_worst_db", "bw10_mhz")}))
    return meta


if __name__ == "__main__":
    main()
