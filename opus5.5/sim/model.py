"""openEMS model of the antenna board built from a geom.Layout.

Modelling assumptions (also listed in sim/README.md):
- Copper is a zero-thickness PEC sheet (top at z=h, ground at z=0).
  Conductor loss is ignored; dielectric loss via kappa at f0.
- FR4 and PETG are non-dispersive (constant eps_r, kappa set for tan(d) at f0).
- Via fences along the GCPW feeds are modelled as continuous PEC walls on the
  via-row centre line (via pitch <= 2.5 mm << lambda_g/10).
- Ports: openEMS MSL ports on the first straight 3 mm of every feed,
  referenced to the port start (= switch-side end of the feed). Non-excited
  ports are terminated in 50 ohm.
- Boundaries: PML_8 on all sides, >= lambda/4 (at 2.35 GHz) air around the board.
"""
from __future__ import annotations

import os
import time
import numpy as np
from shapely.geometry import Polygon
from shapely.ops import unary_union

from CSXCAD import ContinuousStructure
from openEMS import openEMS
from openEMS.physical_constants import C0, EPS0

F0 = 2.45e9
FC = 0.55e9          # 20 dB corner; excitation covers ~1.9-3.0 GHz
FREQ = np.linspace(2.30e9, 2.60e9, 301)


class Mesh:
    """Mesh settings. res_* in mm."""
    def __init__(self, scale=1.0, edge=0.225, sub_cells=5, end_criteria=1e-5, sub_scale=None, air_scale=None):
        self.scale = scale
        # metal-edge (thirds rule) resolution; 0.75*s puts a shared line in the
        # middle of the GCPW gap with both edges at the 1/3 points
        self.edge = edge * scale
        self.max_air = C0 / 2.6e9 / 20 * 1e3 * (scale if air_scale is None else air_scale)  # lambda0/20 at 2.6 GHz
        self.max_sub = C0 / 2.6e9 / 20 / np.sqrt(4.6) * 1e3 * (scale if sub_scale is None else sub_scale)
        self.sub_cells = max(3, int(round(sub_cells / scale)))
        self.end_criteria = end_criteria

    def describe(self):
        return dict(scale=self.scale, edge_res_mm=self.edge, max_air_mm=round(self.max_air, 3),
                    max_substrate_mm=round(self.max_sub, 3), substrate_cells=self.sub_cells,
                    end_criteria=self.end_criteria)


def _poly_parts(g):
    for pg in getattr(g, "geoms", [g]):
        if pg.is_empty:
            continue
        yield pg


def _edge_lines(polys, res):
    """Thirds-rule mesh lines for the axis-aligned edges of Manhattan polygons."""
    xs, ys = [], []
    for g in polys:
        for pg in _poly_parts(g):
            rings = [pg.exterior] + list(pg.interiors)
            for ring in rings:
                c = np.array(ring.coords)
                for (x0, y0), (x1, y1) in zip(c[:-1], c[1:]):
                    if abs(x0 - x1) < 1e-9 and abs(y0 - y1) > 1e-9:   # vertical edge at x0
                        ym = 0.5 * (y0 + y1)
                        inside_left = pg.contains(_pt(x0 - 1e-3, ym))
                        s = -1 if inside_left else 1                 # metal side
                        xs += [x0 + s * res / 3, x0 - s * 2 * res / 3]
                    elif abs(y0 - y1) < 1e-9 and abs(x0 - x1) > 1e-9:
                        xm = 0.5 * (x0 + x1)
                        inside_below = pg.contains(_pt(xm, y0 - 1e-3))
                        s = -1 if inside_below else 1
                        ys += [y0 + s * res / 3, y0 - s * 2 * res / 3]
    return xs, ys


def _pt(x, y):
    from shapely.geometry import Point
    return Point(x, y)


def _merge(lines, tol):
    lines = np.sort(np.asarray(lines))
    out = [lines[0]]
    grp = [lines[0]]
    for v in lines[1:]:
        if v - grp[-1] < tol:
            grp.append(v)
            out[-1] = float(np.mean(grp))
        else:
            grp = [v]
            out.append(v)
    return np.array(out)


def _snap(lines, fixed, tol):
    """Zero-thickness walls must sit exactly on a mesh line: move the nearest
    line onto each wall coordinate (or add one)."""
    lines = list(lines)
    for v in fixed:
        k = int(np.argmin(np.abs(np.array(lines) - v)))
        if abs(lines[k] - v) < tol:
            lines[k] = v
        else:
            lines.append(v)
    return np.unique(lines)


def build(lay, mesh: Mesh, excite: int | None = 0, sim_path=None, nf2ff=True):
    """Build the FDTD model. excite = index of the excited feed (None: none)."""
    p = lay.params
    h = p.h
    FDTD = openEMS(NrTS=400000, EndCriteria=mesh.end_criteria)
    FDTD.SetGaussExcite(F0, FC)
    FDTD.SetBoundaryCond(["PML_8"] * 6)
    CSX = ContinuousStructure()
    FDTD.SetCSX(CSX)
    grid = CSX.GetGrid()
    grid.SetDeltaUnit(1e-3)

    x0, y0, x1, y1 = lay.board
    lam4 = C0 / 2.35e9 / 4 * 1e3
    air = lam4 + 8 * mesh.max_air * 0.0  # PML sits outside the lam/4 air
    zmax = h + (p.lid_gap + p.lid_t if p.lid else 0) + lam4
    zmin = -lam4

    kappa = lambda er, td: 2 * np.pi * F0 * EPS0 * er * td
    sub = CSX.AddMaterial("FR4", epsilon=p.er, kappa=kappa(p.er, p.tand))
    sub.AddBox([x0, y0, 0], [x1, y1, h], priority=0)
    gnd = CSX.AddMetal("gnd")
    gnd.AddBox([x0, y0, 0], [x1, y1, 0], priority=10)
    top = CSX.AddMetal("top")

    patches = lay.patch_polys()
    strips = lay.strip_polys()
    grounds = lay.ground_polys()
    # the MSL port adds its own strip box; avoid double-defining the first 3 mm
    for g in list(patches) + list(strips) + list(grounds):
        for pg in _poly_parts(g):
            pts = np.array(pg.exterior.coords)[:-1].T
            top.AddPolygon(pts, norm_dir="z", elevation=h, priority=10)
            assert len(pg.interiors) == 0, "polygons with holes not supported"
    walls = CSX.AddMetal("vias")
    for (a, b) in lay.via_walls():
        walls.AddBox([a[0], a[1], 0], [b[0], b[1], h], priority=10)

    if p.lid:
        lid = CSX.AddMaterial("PETG", epsilon=p.lid_er, kappa=kappa(p.lid_er, p.lid_tand))
        zl = h + p.lid_gap
        lid.AddBox([x0, y0, zl], [x1, y1, zl + p.lid_t], priority=1)

    # ------------------------------------------------------------- mesh
    xs, ys = _edge_lines(list(patches) + list(strips) + list(grounds), mesh.edge)
    wx = sorted({round(a[0], 4) for a, b in lay.via_walls() if abs(a[0] - b[0]) < 1e-9})
    wy = sorted({round(a[1], 4) for a, b in lay.via_walls() if abs(a[1] - b[1]) < 1e-9})
    for f in lay.feeds:   # port sections: 4 cells along the propagation direction
        (px, py), (qx, qy) = f.path[0], f.path[1]
        if abs(qx - px) > abs(qy - py):
            xs += list(px + np.sign(qx - px) * np.linspace(0, 3.0, 5))
        else:
            ys += list(py + np.sign(qy - py) * np.linspace(0, 3.0, 5))
    xs += [x0, x1, x0 - lam4, x1 + lam4]
    ys += [y0, y1, y0 - lam4, y1 + lam4]
    xs = _snap(_merge(xs, mesh.edge / 2), wx, mesh.edge / 2)
    ys = _snap(_merge(ys, mesh.edge / 2), wy, mesh.edge / 2)
    grid.AddLine("x", xs)
    grid.AddLine("y", ys)
    zl = list(np.linspace(0, h, mesh.sub_cells + 1)) + [zmin, zmax]
    if p.lid:
        zlid = h + p.lid_gap
        nl = max(2, int(np.ceil(p.lid_t / (mesh.max_air / np.sqrt(p.lid_er)))))
        zl += list(np.linspace(zlid, zlid + p.lid_t, nl + 1))
    # grade away from the top copper (fields of the GCPW gaps and patch edges live
    # just above it): geometric steps starting at the substrate cell size, ratio 1.3
    dz = h / mesh.sub_cells
    z = h
    while dz < mesh.max_air and (not p.lid or z + dz < h + p.lid_gap - 0.5 * dz):
        z += dz
        zl.append(z)
        dz *= 1.3
    zl += [-dz0 for dz0 in (h / mesh.sub_cells, 2.3 * h / mesh.sub_cells)]
    grid.AddLine("z", zl)

    # ------------------------------------------------------------- ports
    ports = []
    for i, f in enumerate(lay.feeds):
        (px, py), (qx, qy) = f.path[0], f.path[1]
        d = np.array([qx - px, qy - py]); d = d / np.linalg.norm(d)
        Lp = 3.0
        ex = (px + d[0] * Lp, py + d[1] * Lp)
        if abs(d[0]) > 0.5:   # propagates along x
            start = [px, py - p.w / 2, h]; stop = [ex[0], py + p.w / 2, 0]; pd = "x"
        else:
            start = [px - p.w / 2, py, h]; stop = [px + p.w / 2, ex[1], 0]; pd = "y"
        exc = -1 if (excite is not None and i == excite) else 0
        port = FDTD.AddMSLPort(i + 1, top, start, stop, pd, "z", excite=exc,
                               FeedShift=0.3, MeasPlaneShift=Lp / 2, Feed_R=50, priority=20)
        ports.append(port)

    grid.SmoothMeshLines("x", mesh.max_air, 1.4)
    grid.SmoothMeshLines("y", mesh.max_air, 1.4)
    grid.SmoothMeshLines("z", mesh.max_air, 1.4)
    # refine inside the substrate footprint: openEMS smoothing uses one max_res,
    # so enforce the substrate limit by inserting lines where needed
    for ax, (lo, hi) in (("x", (x0, x1)), ("y", (y0, y1))):
        lines = np.array(grid.GetLines(ax))
        add = []
        for a, b in zip(lines[:-1], lines[1:]):
            if b > lo and a < hi and (b - a) > mesh.max_sub:
                n = int(np.ceil((b - a) / mesh.max_sub))
                add += list(np.linspace(a, b, n + 1)[1:-1])
        if add:
            grid.AddLine(ax, add)
            grid.SmoothMeshLines(ax, mesh.max_air, 1.4)

    nf = None
    if nf2ff:
        nf = FDTD.CreateNF2FFBox()
    ncells = (len(grid.GetLines("x")) - 1) * (len(grid.GetLines("y")) - 1) * (len(grid.GetLines("z")) - 1)
    return FDTD, CSX, ports, nf, ncells


def run(lay, mesh, sim_path, excite=0, nf2ff=True, threads=4):
    FDTD, CSX, ports, nf, ncells = build(lay, mesh, excite, sim_path, nf2ff)
    os.makedirs(sim_path, exist_ok=True)
    CSX.Write2XML(os.path.join(sim_path, "model.xml"))
    t0 = time.time()
    FDTD.Run(sim_path, cleanup=True, verbose=1, numThreads=threads)
    dt = time.time() - t0
    for pt in ports:
        pt.CalcPort(sim_path, FREQ)                  # line impedance from the port probes
        pt.ZL_line = np.array(pt.Z_ref)
        pt.CalcPort(sim_path, FREQ, ref_impedance=50)
    return ports, nf, dict(ncells=ncells, runtime_s=dt)
