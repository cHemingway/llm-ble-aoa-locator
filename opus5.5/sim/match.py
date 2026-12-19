"""Broadband (double-tuned) match for the inset-fed patch.

Fits the simulated input impedance (at the port reference plane) to an ideal
line of electrical length theta0 at f0 feeding a parallel RLC, then searches a
shunt stub (short- or open-circuited, 50 ohm GCPW) placed x mm from the
reference plane towards the source, together with a new resonant resistance R
(set by the inset depth, cos^2 law), for the widest -10 dB band centred on BLE.

usage: python match.py RESULT_NAME
"""
import json, os, sys
import numpy as np
from scipy.optimize import least_squares, minimize
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "calcs"))

HERE = os.path.dirname(os.path.abspath(__file__))
Z0 = 50.0
EEFF = 2.76          # zero-thickness GCPW eps_eff (2-D solver), = what the FDTD sees
C0 = 299792458.0


def rlc(f, R, f0, Q):
    return R / (1 + 1j * Q * (f / f0 - f0 / f))


def tl(zl, z0, beta_l):
    t = np.tan(beta_l)
    return z0 * (zl + 1j * z0 * t) / (z0 + 1j * zl * t)


def beta(f):
    return 2 * np.pi * f * np.sqrt(EEFF) / C0 * 1e-3   # rad/mm


def model_zin(f, R, f0, Q, l_mm, Xs=0.0):
    zp = rlc(f, R, f0, Q) + 1j * Xs * f / f0          # small series reactance (feed/notch)
    return tl(zp, Z0, beta(f) * l_mm)


def fit(f, zin):
    sel = (f > 2.32e9) & (f < 2.58e9)
    f_, z_ = f[sel], zin[sel]
    def res(p):
        R, f0, Q, l, Xs = p
        d = model_zin(f_, R, f0 * 1e9, Q, l, Xs) - z_
        return np.concatenate([d.real, d.imag])
    best = None
    for l0 in (5, 15, 25, 35):
        r = least_squares(res, [60, f_[np.argmax(abs(z_))] / 1e9, 30, l0, 0],
                          bounds=([5, 2.2, 5, 0, -50], [500, 2.7, 200, 80, 50]))
        if best is None or r.cost < best.cost:
            best = r
    R, f0, Q, l, Xs = best.x
    return dict(R=R, f0=f0 * 1e9, Q=Q, l=l, Xs=Xs, rms=float(np.sqrt(best.cost * 2 / len(f_) / 2)))


def with_stub(f, zfun, x, ls, kind):
    """Shunt stub at x mm from the reference plane (towards the source)."""
    z = tl(zfun(f), Z0, beta(f) * x)
    b = beta(f) * ls
    zs = 1j * Z0 * np.tan(b) if kind == "short" else -1j * Z0 / np.tan(b)
    return z * zs / (z + zs)


def s11db(z):
    return 20 * np.log10(np.abs((z - Z0) / (z + Z0)))


def band_metric(f, db, lo=2.402e9, hi=2.480e9):
    m = (f >= lo) & (f <= hi)
    return db[m].max()


def bw10(f, db, fc=2.441e9):
    """Contiguous -10 dB bandwidth containing fc, Hz."""
    ok = db < -10
    i = np.argmin(abs(f - fc))
    if not ok[i]:
        return 0.0
    a = i
    while a > 0 and ok[a - 1]:
        a -= 1
    b = i
    while b < len(f) - 1 and ok[b + 1]:
        b += 1
    return f[b] - f[a]


def design(fitp, f_target=2.441e9, x_min=3.0):
    f = np.linspace(2.30e9, 2.60e9, 601)
    out = {}
    for kind in ("short", "open"):
        best = None
        for R in np.linspace(30, 120, 19):
            for x in np.arange(x_min, 40, 1.0):
                for ls in np.arange(3, 40, 0.5):
                    zf = lambda ff: model_zin(ff, R, f_target, fitp["Q"], fitp["l"], fitp["Xs"])
                    z = with_stub(f, zf, x, ls, kind)
                    db = s11db(z)
                    m = band_metric(f, db, 2.392e9, 2.490e9)   # band + 10 MHz margin
                    if best is None or m < best[0]:
                        best = (m, R, x, ls, bw10(f, db))
        out[kind] = dict(worst_db_2392_2490=best[0], R=best[1], x=best[2], ls=best[3], bw10_mhz=best[4] / 1e6)
    # reference: single-tuned (no stub), R = Z0
    zf = model_zin(f, Z0, f_target, fitp["Q"], fitp["l"], fitp["Xs"])
    out["no_stub"] = dict(bw10_mhz=bw10(f, s11db(zf)) / 1e6, worst_db_2402_2480=band_metric(f, s11db(zf)))
    return out


if __name__ == "__main__":
    name = sys.argv[1]
    d = np.load(os.path.join(HERE, "results", "patch", name, "result.npz"))
    fp = fit(d["f"], d["zin"])
    print("fit", json.dumps({k: round(float(v), 4) for k, v in fp.items()}))
    print(json.dumps(design(fp), indent=1))


def design_from_data(f_sim, zin_sim, x_min=3.0, kinds=("short", "open")):
    """Use the simulated Zin directly (fixed inset), allowing a frequency
    scaling k (patch length change: f_res -> f_res*k) and a shunt stub."""
    f = np.linspace(2.36e9, 2.52e9, 161)
    out = {}
    for kind in kinds:
        best = None
        for k in np.linspace(0.96, 1.04, 33):
            zl = np.interp(f / k, f_sim, zin_sim.real) + 1j * np.interp(f / k, f_sim, zin_sim.imag)
            for x in np.arange(x_min, 40, 0.5):
                zx = tl(zl, Z0, beta(f) * x)
                for ls in np.arange(3, 40, 0.25):
                    b = beta(f) * ls
                    zs = 1j * Z0 * np.tan(b) if kind == "short" else -1j * Z0 / np.tan(b)
                    db = s11db(zx * zs / (zx + zs))
                    m = band_metric(f, db, 2.392e9, 2.490e9)
                    if best is None or m < best[0]:
                        best = (m, k, x, ls, bw10(f, db))
        out[kind] = dict(worst_db_2392_2490=best[0], k=best[1], x=best[2], ls=best[3], bw10_mhz=best[4] / 1e6)
    return out


def design_transformer(f_sim, zin_sim, zt_range=np.arange(25, 85, 2.5), x_range=np.arange(0, 20, 1.0),
                       lt_range=np.arange(4, 40, 0.5)):
    """Series line section of impedance Zt (a wider/narrower feed segment)."""
    f = np.linspace(2.36e9, 2.52e9, 161)
    best = None
    for k in np.linspace(0.97, 1.03, 25):
        zl = np.interp(f / k, f_sim, zin_sim.real) + 1j * np.interp(f / k, f_sim, zin_sim.imag)
        for x in x_range:
            zx = tl(zl, Z0, beta(f) * x)
            for zt in zt_range:
                for lt in lt_range:
                    db = s11db(tl(zx, zt, beta(f) * lt))
                    m = band_metric(f, db, 2.392e9, 2.490e9)
                    if best is None or m < best[0]:
                        best = (m, k, x, zt, lt, bw10(f, db))
    return dict(worst_db_2392_2490=best[0], k=best[1], x=best[2], Zt=best[3], lt=best[4], bw10_mhz=best[5] / 1e6)


def stub_chain(f, f_sim, z_sim, k, x, ls, x2, eeff, kind="short"):
    """patch data (ref plane) -> line x -> shunt stub ls -> line x2 -> port."""
    bet = 2 * np.pi * f * np.sqrt(eeff) / C0 * 1e-3
    zl = np.interp(f / k, f_sim, z_sim.real) + 1j * np.interp(f / k, f_sim, z_sim.imag)
    z = tl(zl, Z0, bet * x)
    zs = 1j * Z0 * np.tan(bet * ls) if kind == "short" else -1j * Z0 / np.tan(bet * ls)
    z = z * zs / (z + zs)
    return tl(z, Z0, bet * x2)


def calibrate(f_sim, z_patch, f_meas, z_meas, x0, ls0, x20):
    """Fit effective k, x, ls, x2, eeff so stub_chain(patch data) reproduces z_meas."""
    sel = (f_meas > 2.34e9) & (f_meas < 2.54e9)
    fm, zm = f_meas[sel], z_meas[sel]
    def res(q):
        k, x, ls, x2, ee = q
        z = stub_chain(fm, f_sim, z_patch, k, x, ls, x2, ee)
        g = (z - Z0) / (z + Z0); gm = (zm - Z0) / (zm + Z0)
        d = g - gm
        return np.concatenate([d.real, d.imag])
    best = None
    for ee in (2.5, 2.76, 3.0):
        for dk in (0.99, 1.0, 1.01):
            r = least_squares(res, [dk, x0, ls0, x20, ee],
                              bounds=([0.95, x0 - 15, ls0 - 15, 0, 2.0], [1.05, x0 + 15, ls0 + 15, x20 + 15, 3.6]))
            if best is None or r.cost < best.cost:
                best = r
    return dict(zip(("k", "x", "ls", "x2", "eeff"), best.x)), float(np.sqrt(best.cost * 2 / len(fm) / 2))
