"""RF design formulas shared by the marimo notebook (calcs/design.py) and the
openEMS scripts (sim/). Units: mm, Hz, ohm unless stated.

References
- Balanis, "Antenna Theory", 4th ed., sec. 14.2 (transmission-line model of the
  rectangular patch: W, eps_eff, delta-L, edge conductance G1, mutual G12).
- Hammerstad & Jensen (1980) microstrip eps_eff / Z0.
- Wadell, "Transmission Line Design Handbook", sec. 3.4.3 (conductor-backed
  CPW, conformal mapping).
"""
from __future__ import annotations

import numpy as np
from scipy.special import ellipk
from scipy import integrate, special

C0 = 299_792_458.0  # m/s
ETA0 = 376.730313668


# ---------------------------------------------------------------- patch (TL model)
def patch_width(f0, er):
    """Width (non-resonant dimension) for efficient radiation, mm."""
    return C0 / (2 * f0) * np.sqrt(2 / (er + 1)) * 1e3


def eps_eff_ms(er, h, w):
    """Hammerstad effective permittivity of a microstrip of width w on height h."""
    u = w / h
    return (er + 1) / 2 + (er - 1) / 2 * (1 + 12 / u) ** -0.5


def patch_delta_l(er, h, w):
    """Fringing length extension at each radiating edge (Hammerstad), mm."""
    ee = eps_eff_ms(er, h, w)
    return 0.412 * h * (ee + 0.3) * (w / h + 0.264) / ((ee - 0.258) * (w / h + 0.8))


def patch_length(f0, er, h, w=None):
    """Resonant length L for a given W (default: patch_width), mm."""
    if w is None:
        w = patch_width(f0, er)
    ee = eps_eff_ms(er, h, w)
    return C0 / (2 * f0 * np.sqrt(ee)) * 1e3 - 2 * patch_delta_l(er, h, w)


def patch_resonance(L, W, er, h):
    """Inverse of patch_length: resonant frequency of an L x W patch, Hz."""
    ee = eps_eff_ms(er, h, W)
    return C0 / (2 * np.sqrt(ee) * (L + 2 * patch_delta_l(er, h, W)) * 1e-3)


def _g1(W, f0):
    """Self conductance of one radiating slot (Balanis 14-12, integral form), S."""
    k0 = 2 * np.pi * f0 / C0
    Wm = W * 1e-3

    def integrand(t):
        x = k0 * Wm / 2 * np.cos(t)
        s = np.sin(t)
        return (np.sin(x) / np.cos(t)) ** 2 * s**3 if abs(np.cos(t)) > 1e-12 else (k0 * Wm / 2) ** 2 * s**3

    i1, _ = integrate.quad(integrand, 0, np.pi)
    return i1 / (120 * np.pi**2)


def _g12(W, L, f0):
    """Mutual conductance between the two slots (Balanis 14-18a), S."""
    k0 = 2 * np.pi * f0 / C0
    Wm, Lm = W * 1e-3, L * 1e-3

    def integrand(t):
        c = np.cos(t)
        s = np.sin(t)
        x = k0 * Wm / 2 * c
        a = (np.sin(x) / c) ** 2 if abs(c) > 1e-12 else (k0 * Wm / 2) ** 2
        return a * special.j0(k0 * Lm * s) * s**3

    i, _ = integrate.quad(integrand, 0, np.pi)
    return i / (120 * np.pi**2)


def patch_edge_resistance(L, W, f0):
    """Input resistance at the radiating edge, ohm (lossless TL model)."""
    return 1 / (2 * (_g1(W, f0) + _g12(W, L, f0)))


def inset_depth(L, W, f0, z0=50.0):
    """Inset depth y0 giving Rin = z0 with the cos^2 law, mm."""
    re = patch_edge_resistance(L, W, f0)
    return L / np.pi * np.arccos(np.sqrt(z0 / re))


def patch_q_bandwidth(L, W, er, h, tand, f0, vswr=2.0, sigma=5.8e7):
    """Q factors and VSWR bandwidth (Jackson & Alexopoulos closed forms).

    Returns dict with Qrad, Qd, Qc, Qt, BW (fractional), eff (radiation efficiency).
    Qrad uses the Jackson-Alexopoulos approximation
        Qrad = 3 er / (16 p c1) * lambda0 / h * L / W, valid for thin substrates.
    """
    lam0 = C0 / f0 * 1e3
    k0h = 2 * np.pi * h / lam0
    # Jackson & Alexopoulos constants
    c1 = 1 - 1 / er + 2 / (5 * er**2)
    k0W = 2 * np.pi * W / lam0
    a2, a4, c2 = -0.16605, 0.00761, -0.0914153
    p = 1 + a2 / 10 * k0W**2 + (a2**2 + 2 * a4) * 3 / 560 * k0W**4 + c2 * 1 / 5 * (2 * np.pi * L / lam0) ** 2
    qrad = 3 * er / (16 * p * c1) * lam0 / h * L / W
    qd = 1 / tand
    rs = np.sqrt(np.pi * f0 * 4e-7 * np.pi / sigma)
    qc = ETA0 * k0h / (2 * rs)  # h in wavelengths -> Qc = eta0 k0 h / (2 Rs)
    qt = 1 / (1 / qrad + 1 / qd + 1 / qc)
    bw = (vswr - 1) / (qt * np.sqrt(vswr))
    return dict(Qrad=qrad, Qd=qd, Qc=qc, Qt=qt, BW=bw, eff=qt / qrad)


# ---------------------------------------------------------------- transmission lines
def gcpw_z0(w, s, h, er, t=0.035):
    """Conductor-backed CPW (infinite top grounds) Z0 and eps_eff (Wadell 3.4.3).

    Thickness correction (Gupta) applied to the slot widths.
    Returns (Z0, eps_eff).
    """
    # first-order thickness correction
    d = 1.25 * t / np.pi * (1 + np.log(4 * np.pi * w / t)) if t > 0 else 0.0
    we, se = w + d, s - d
    a, b = we / 2, we / 2 + se
    k = a / b
    kp = np.sqrt(1 - k**2)
    k3 = np.tanh(np.pi * a / (2 * h)) / np.tanh(np.pi * b / (2 * h))
    k3p = np.sqrt(1 - k3**2)
    K = lambda m: ellipk(m**2)
    r1 = K(k) / K(kp)
    r3 = K(k3) / K(k3p)
    eeff = (1 + er * r3 / r1) / (1 + r3 / r1)
    z0 = 60 * np.pi / np.sqrt(eeff) / (r1 + r3)
    return z0, eeff


def gcpw_width_for(z0_target, s, h, er, t=0.035):
    from scipy.optimize import brentq
    return brentq(lambda w: gcpw_z0(w, s, h, er, t)[0] - z0_target, 0.05, 10)


def ms_z0(w, h, er):
    """Hammerstad microstrip Z0 (zero thickness)."""
    u = w / h
    ee = eps_eff_ms(er, h, w)
    f = 6 + (2 * np.pi - 6) * np.exp(-((30.666 / u) ** 0.7528))
    z0 = ETA0 / (2 * np.pi * np.sqrt(ee)) * np.log(f / u + np.sqrt(1 + (2 / u) ** 2))
    return z0, ee


def ms_width_for(z0_target, h, er):
    from scipy.optimize import brentq
    return brentq(lambda w: ms_z0(w, h, er)[0] - z0_target, 0.05, 20)


def line_loss_db_per_mm(z0, eeff, er, tand, f, w, sigma=5.8e7, rough=1.3):
    """Rough loss: dielectric + conductor (strip only, roughness factor)."""
    lam0 = C0 / f * 1e3
    ad = 27.3 * er / np.sqrt(eeff) * (eeff - 1) / (er - 1) * tand / lam0  # dB/mm
    rs = np.sqrt(np.pi * f * 4e-7 * np.pi / sigma) * rough
    ac = 8.686 * rs / (z0 * w * 1e-3) * 1e-3  # dB/mm (strip-dominated estimate)
    return ad + ac


def electrical_length_deg(length_mm, eeff, f):
    return 360 * length_mm * 1e-3 * np.sqrt(eeff) * f / C0


# ---------------------------------------------------------------- 2-D field solver
def gcpw_fd(w, s, h, er, gw=None, t=0.0, wall=True, nx_fine=0.01, span=12.0):
    """Quasi-static 2-D finite-difference solution of a (G)CPW cross-section.

    Conductors of thickness t (top copper from y=h to h+t), symmetric about x=0.
    gw: coplanar ground width (None = extends to the domain edge).
    wall: PEC via wall at the centre of the coplanar ground strip.
    Returns (Z0, eps_eff). Used to check the closed-form gcpw_z0 and the FDTD.
    """
    import scipy.sparse as sp
    import scipy.sparse.linalg as spl

    def graded(points, fine, coarse, lo, hi):
        pts = sorted(set([lo, hi] + list(points)))
        out = [lo]
        while out[-1] < hi - 1e-12:
            x = out[-1]
            d = min(abs(x - p_) for p_ in points)
            step = min(coarse, max(fine, 0.25 * d + fine))
            out.append(min(hi, x + step))
        return np.array(out)

    a, b = w / 2, w / 2 + s
    gend = b + gw if gw is not None else span
    xw = b + gw / 2 if (gw is not None and wall) else None
    xedges = [a, b] + ([gend] if gw is not None else []) + ([xw] if xw else [])
    xs = graded(xedges + [0.0], nx_fine, 0.5, 0.0, span)
    ys = graded([h, 0.0, h + t], nx_fine, 0.5, 0.0, h + span)
    if xw is not None:
        xs = np.unique(np.concatenate([xs, [xw]]))
    ys = np.unique(np.concatenate([ys, [h, h + t]]))
    nx, ny = len(xs), len(ys)
    jh = int(np.argmin(abs(ys - h)))
    jt = int(np.argmin(abs(ys - (h + t))))

    def solve(eps_sub):
        N = nx * ny
        idx = lambda i, j: j * nx + i
        rows, cols, vals = [], [], []
        rhs = np.zeros(N)
        fixed = np.zeros(N, bool); val = np.zeros(N)
        for i, x in enumerate(xs):
            fixed[idx(i, 0)] = True                        # bottom ground
            for jj in range(jh, jt + 1):
                if x <= a + 1e-12:
                    fixed[idx(i, jj)] = True; val[idx(i, jj)] = 1.0
                elif b - 1e-12 <= x <= gend + 1e-12:
                    fixed[idx(i, jj)] = True
            fixed[idx(i, ny - 1)] = True                   # far boundary 0 V
        for j in range(ny):
            fixed[idx(nx - 1, j)] = True
            if xw is not None and ys[j] <= h + 1e-12:
                fixed[idx(int(np.argmin(abs(xs - xw))), j)] = True
        # cell permittivity: below h -> eps_sub
        for j in range(ny):
            for i in range(nx):
                k = idx(i, j)
                if fixed[k]:
                    rows.append(k); cols.append(k); vals.append(1.0); rhs[k] = val[k]; continue
                diag = 0.0
                nb = []
                # x-neighbours (Neumann at i=0 by mirror)
                for di in (-1, 1):
                    ii = i + di
                    if ii < 0:
                        ii = 1
                    dx = abs(xs[ii] - xs[i]); hx = 0.5 * (abs(xs[min(i + 1, nx - 1)] - xs[i]) + abs(xs[i] - xs[max(i - 1, 0)]) if i > 0 else 2 * abs(xs[1] - xs[0]))
                    # permittivity of the edge between nodes (average of the two half-cells)
                    e = eps_sub if ys[j] < h - 1e-12 else (1.0 if ys[j] > h + 1e-12 else None)
                    if e is None:
                        dyu = ys[j + 1] - ys[j]; dyd = ys[j] - ys[j - 1]
                        e = (eps_sub * dyd + 1.0 * dyu) / (dyu + dyd)
                    c = e / dx / hx
                    nb.append((idx(ii, j), c)); diag += c
                for dj in (-1, 1):
                    jj = j + dj
                    dy = abs(ys[jj] - ys[j]); hy = 0.5 * (ys[j + 1] - ys[j - 1])
                    ymid = 0.5 * (ys[jj] + ys[j])
                    e = eps_sub if ymid < h else 1.0
                    c = e / dy / hy
                    nb.append((idx(i, jj), c)); diag += c
                rows.append(k); cols.append(k); vals.append(diag)
                for kk, c in nb:
                    rows.append(k); cols.append(kk); vals.append(-c)
        A = sp.csr_matrix((vals, (rows, cols)), shape=(N, N))
        V = spl.spsolve(A, rhs).reshape(ny, nx)
        # energy -> capacitance per unit length (both halves)
        Wsum = 0.0
        for j in range(ny - 1):
            dy = ys[j + 1] - ys[j]
            e = eps_sub if 0.5 * (ys[j] + ys[j + 1]) < h else 1.0
            for i in range(nx - 1):
                dx = xs[i + 1] - xs[i]
                ex = 0.5 * ((V[j, i + 1] - V[j, i]) + (V[j + 1, i + 1] - V[j + 1, i])) / dx
                ey = 0.5 * ((V[j + 1, i] - V[j, i]) + (V[j + 1, i + 1] - V[j, i + 1])) / dy
                Wsum += e * (ex**2 + ey**2) * dx * dy
        eps0 = 8.854187817e-12
        return 2 * eps0 * Wsum   # F/m  (x2 for the mirrored half; mm units cancel)

    C = solve(er)
    Ca = solve(1.0)
    eeff = C / Ca
    z0 = 1 / (C0 * np.sqrt(C * Ca))
    return z0, eeff
