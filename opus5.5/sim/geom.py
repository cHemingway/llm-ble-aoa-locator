"""Parametric geometry of the AoA antenna board (single source of truth).

Used by the openEMS models (sim/model.py) and, later, by the KiCad layout
generator, so the board copper is exactly what was simulated.

Coordinate system (mm): board top copper (patches, feeds) at z = h, ground
plane (bottom copper) at z = 0, radiation towards +z (in the installed unit,
+z points down into the room). Origin = array centre.

Element polarisation: every patch resonates along y (E-field along y). Patches
are fed with an inset GCPW/microstrip line on the y-edge nearest the array
centre row: "rot 0" = fed from its -y edge, "rot 180" = fed from its +y edge.
Elements fed from opposite edges have a 180 deg constant phase offset (see
docs/pinout.md); the array is point-symmetric (C2) about the origin.
"""
from __future__ import annotations

from dataclasses import dataclass, field, asdict, replace
import json
import numpy as np
from shapely.geometry import Polygon, LineString, box, MultiPolygon
from shapely.ops import unary_union
from shapely import affinity


@dataclass(frozen=True)
class Params:
    # stackup (JLC 2-layer FR4)
    h: float = 1.6            # substrate thickness, mm (JLC 2-layer 1.6 mm; Economic PCBA max)
    er: float = 4.4           # relative permittivity at 2.44 GHz (assumed, see notebook)
    tand: float = 0.018       # loss tangent at 2.44 GHz (assumed)
    # patch
    L: float = 28.42          # resonant length (y), mm (tuned in openEMS with lid fitted)
    W: float = 37.4           # width (x), mm
    y0: float = 11.2          # inset depth, mm (double-tuned with the stub)
    g: float = 1.0            # inset notch gap each side of the strip, mm
    # feed line (GCPW, top grounds stitched to bottom)
    w: float = 1.48           # strip width, mm (50 ohm on 1.6 mm with 35 um Cu, 2-D solver)
    s: float = 0.30           # gap to coplanar ground, mm
    gw: float = 1.5           # coplanar ground strip width (sim) / min pour width, mm
    c: float = 3.0            # top-copper keep-out around patch, mm
    # shorted shunt stub (double-tuned match), see sim/match.py
    stub_dist: float = 28.88  # junction distance from the patch edge along the feed, mm
    stub_a: float = 4.0       # first stub leg (perpendicular to the feed), mm
    stub_b: float = 27.54     # second stub leg, mm  (total 31.54 mm to the short)
    # lid (PETG) in front of the array
    lid: bool = False
    lid_gap: float = 5.0      # air gap from top copper to inner lid surface, mm
    lid_t: float = 2.0        # lid thickness, mm
    lid_er: float = 2.8
    lid_tand: float = 0.015
    # array
    pitch: float = 61.4       # element spacing, mm (lambda/2 at 2.441 GHz)
    margin: float = 14.0      # ground/board margin beyond outer patch edges, mm

    def to_json(self):
        return json.dumps(asdict(self), indent=1)


# --------------------------------------------------------------------- elements
def patch_polygon(p: Params, cx: float, cy: float, rot: int) -> Polygon:
    """Patch with inset notch. rot=0: notch on -y edge; rot=180: on +y edge."""
    pat = box(-p.W / 2, -p.L / 2, p.W / 2, p.L / 2)
    nw = p.w / 2 + p.g
    notch = box(-nw, -p.L / 2 - 1, nw, -p.L / 2 + p.y0)
    poly = pat.difference(notch)
    if rot == 180:
        poly = affinity.rotate(poly, 180, origin=(0, 0))
    return affinity.translate(poly, cx, cy)


def feed_entry(p: Params, cx, cy, rot):
    """Point where the feed line crosses the patch edge, and the inset end."""
    sgn = -1 if rot == 0 else 1
    edge = (cx, cy + sgn * p.L / 2)
    inset_end = (cx, cy + sgn * (p.L / 2 - p.y0))
    return edge, inset_end


@dataclass
class Feed:
    name: str
    path: list            # [(x,y), ...] Manhattan polyline, port end first, patch edge last
    patch: tuple          # (cx, cy, rot)
    stub: list = None     # shorted shunt stub: polyline from the junction (on path) to the short


def point_along(path, dist_from_end):
    """Point on a polyline at a distance measured back from its last point,
    and the unit direction of that segment (pointing towards the end)."""
    pts = [np.array(p, float) for p in path]
    d = dist_from_end
    for a, b in zip(pts[::-1][1:], pts[::-1][:-1]):
        seg = np.linalg.norm(b - a)
        if d <= seg + 1e-9:
            u = (b - a) / seg
            return tuple(b - u * d), tuple(u)
        d -= seg
    raise ValueError("distance longer than path")


def make_stub(p: Params, path, dist_from_edge, legs):
    """Stub polyline: start at the junction dist_from_edge back from the patch
    edge, then legs = [(dir, length), ...] with dir in {'L','R'} relative to
    the feed direction for the first leg ('L' = left of travel towards the
    patch) and then 'F'/'B' (forward = towards the patch / back) or 'L'/'R'
    relative to the previous leg."""
    j, u = point_along(path, dist_from_edge)
    u = np.array(u)
    pts = [np.array(j)]
    d = u
    for k, (dr, ln) in enumerate(legs):
        if dr == "L":
            d = np.array([-d[1], d[0]])
        elif dr == "R":
            d = np.array([d[1], -d[0]])
        elif dr == "B":
            d = -d if k == 0 else -prev_d_feed
        elif dr == "F":
            d = d if k == 0 else prev_d_feed
        if k == 0:
            prev_d_feed = u
        pts.append(pts[-1] + d * ln)
    return [tuple(np.round(q, 6)) for q in pts]


@dataclass
class Layout:
    params: Params
    patches: list = field(default_factory=list)   # [(name, cx, cy, rot)]
    feeds: list = field(default_factory=list)     # [Feed]
    board: tuple = (0, 0, 0, 0)                   # xmin, ymin, xmax, ymax

    # ------------------------------------------------------------ copper
    def patch_polys(self):
        return [patch_polygon(self.params, cx, cy, r) for _, cx, cy, r in self.patches]

    def keepouts(self):
        p = self.params
        if not self.patches:
            return Polygon()
        return unary_union([pp.envelope.buffer(p.c, join_style="mitre") for pp in self.patch_polys()])

    def _lines(self):
        """All GCPW centre lines: (path, is_stub)."""
        out = []
        for f in self.feeds:
            out.append((list(f.path), False))
            if f.stub:
                out.append((list(f.stub), True))
        return out

    def strip_polys(self):
        p = self.params
        out = []
        for f in self.feeds:
            pts = list(f.path)
            if f.patch is not None:
                pts.append(feed_entry(p, *f.patch)[1])
            g = LineString(pts).buffer(p.w / 2, cap_style="flat", join_style="mitre")
            if f.stub:
                st = _extend(f.stub, p.s + 0.5 * p.gw)      # strip runs into the ground = short
                g = g.union(LineString(st).buffer(p.w / 2, cap_style="flat", join_style="mitre"))
            out.append(g)
        return out

    def _cuts(self):
        p = self.params
        return unary_union([LineString(pth).buffer(p.w / 2 + p.s, cap_style="flat", join_style="mitre")
                            for pth, _ in self._lines()])

    def ground_polys(self):
        """Coplanar ground along feeds and stubs (clipped by the patch keep-out)."""
        p = self.params
        outer = unary_union([LineString(_extend(pth, p.s + p.gw) if st else pth)
                             .buffer(p.w / 2 + p.s + p.gw, cap_style="flat", join_style="mitre")
                             for pth, st in self._lines()])
        g = outer.difference(self._cuts()).difference(self.keepouts())
        return [_split_holes(pg) for pg in getattr(g, "geoms", [g])]

    def via_walls(self):
        """Via-fence centre lines (modelled as PEC walls in the FDTD model)."""
        p = self.params
        block = self.keepouts().union(self._cuts().buffer(0.3, join_style="mitre")).buffer(0.01)
        d = p.w / 2 + p.s + p.gw / 2
        walls = []
        segs = []
        for pth, st in self._lines():
            ls = LineString(pth)
            for side in (+1, -1):
                segs.append(ls.offset_curve(side * d, join_style="mitre"))
            if st:   # wall across the shorted end
                e, u = np.array(pth[-1]), np.array(point_along(pth, 0)[1])
                c = e + u * (p.s + p.gw / 2)
                n = np.array([-u[1], u[0]])
                segs.append(LineString([tuple(c - n * d), tuple(c + n * d)]))
        for oc in segs:
            oc = oc.difference(block)
            for gseg in getattr(oc, "geoms", [oc]):
                c = list(gseg.coords)
                for a, b in zip(c[:-1], c[1:]):
                    if np.hypot(b[0] - a[0], b[1] - a[1]) > 0.5:
                        walls.append((tuple(np.round(a, 6)), tuple(np.round(b, 6))))
        return walls

    def path_lengths(self):
        """Feed length from port to patch edge (excl. inset), mm."""
        return {f.name: LineString(f.path).length for f in self.feeds}


def _extend(path, d):
    """Extend the last segment of a polyline by d."""
    a, b = np.array(path[-2], float), np.array(path[-1], float)
    u = (b - a) / np.linalg.norm(b - a)
    return list(path[:-1]) + [tuple(b + u * d)]


def _split_holes(pg):
    """CSXCAD polygons cannot have holes: cut along x through each hole."""
    from shapely.geometry import box as _box
    if not pg.interiors:
        return pg
    hx = pg.interiors[0].centroid.x
    x0, y0, x1, y1 = pg.bounds
    parts = [pg.intersection(_box(x0 - 1, y0 - 1, hx, y1 + 1)), pg.intersection(_box(hx, y0 - 1, x1 + 1, y1 + 1))]
    out = []
    for q in parts:
        for qq in getattr(q, "geoms", [q]):
            if qq.geom_type == "Polygon" and qq.area > 1e-6:
                r = _split_holes(qq)
                out += list(getattr(r, "geoms", [r]))
    return MultiPolygon(out)


# --------------------------------------------------------------------- layouts
def thru_line(p: Params, length: float = 60.0) -> Layout:
    """Straight GCPW line with a port at each end (line characterisation)."""
    lay = Layout(p)
    lay.feeds = [Feed("P1", [(-length / 2, 0.0), (length / 2, 0.0)], None),
                 Feed("P2", [(length / 2, 0.0), (-length / 2, 0.0)], None)]
    lay.board = (-length / 2, -15, length / 2, 15)
    return lay


C2_IMAGE = {"NW": "SE", "N": "S", "NE": "SW", "E": "W", "SE": "NW", "S": "N", "SW": "NE", "W": "E"}


def single_patch(p: Params, feed_len: float = 25.0, stub=None) -> Layout:
    """stub = (dist_from_edge, legs) as for make_stub, or None."""
    lay = Layout(p)
    lay.patches = [("P", 0.0, 0.0, 0)]
    edge, _ = feed_entry(p, 0, 0, 0)
    path = [(0.0, edge[1] - feed_len), edge]
    st = make_stub(p, path, *stub) if stub else None
    lay.feeds = [Feed("P", path, (0.0, 0.0, 0), st)]
    half = p.pitch / 2 + 15
    cu = unary_union(lay.patch_polys() + lay.ground_polys() + lay.strip_polys())
    bx0, by0, bx1, by1 = cu.bounds
    lay.board = (min(-half, bx0 - 5), path[0][1] - 0.0, max(half, bx1 + 5), p.L / 2 + 15)
    return lay


ELEMENT_ORDER = ["NW", "N", "NE", "E", "SE", "S", "SW", "W"]


def array_layout(p: Params) -> Layout:
    """8 patches on a 3x3 grid (centre empty) fed from the four leaf SPDTs of
    the switch tree. Leaves sit at the four gap crossings (+-P/2, +-yl):

      UR (+P/2, +yl) outputs face +y -> N, NE   (both fed from their -y edge)
      UL (-P/2, +yl) outputs face -x -> NW (-y edge), W (+y edge)
      LL, LR are the 180-degree images (S, SW and SE, E).

    Every route is an L/Z-shaped Manhattan path of the same length, so the
    feeds are matched by construction (no meanders). yl is chosen so the
    vertical distance from a leaf to its two feed edges is equal.
    """
    P = p.pitch
    lay = Layout(p)
    pos = {"NW": (-P, P, 0), "N": (0, P, 0), "NE": (P, P, 0), "E": (P, 0, 0),
           "SE": (P, -P, 180), "S": (0, -P, 180), "SW": (-P, -P, 180), "W": (-P, 0, 180)}
    lay.patches = [(n, *pos[n]) for n in ELEMENT_ORDER]
    y_top = P - p.L / 2           # lower edge of N row
    y_mid = p.L / 2               # upper edge of W patch (W fed from +y)
    yl = (y_top + y_mid) / 2      # leaf row height: equidistant from both edges
    a = P / 2                     # leaf column (mid-gap)
    dx = 2.6                      # half spacing of the two leaf outputs (after DC blocks)
    st = 3.0                      # straight port stub from the leaf to the port plane
    yr = y_top - p.c - (p.w / 2 + p.s + p.gw) - 1.0   # height of the N/NE horizontal run
    feeds = {
        # UR leaf, outputs up
        "N":  [(a - dx, yl + st), (a - dx, yr), (0.0, yr), (0.0, y_top)],
        "NE": [(a + dx, yl + st), (a + dx, yr), (P, yr), (P, y_top)],
        # UL leaf, outputs left
        "NW": [(-a - st, yl + dx), (-P, yl + dx), (-P, y_top)],
        "W":  [(-a - st, yl - dx), (-P, yl - dx), (-P, y_mid)],
    }
    turns = {"NW": ("R", "R"), "W": ("L", "L"), "N": ("L", "R"), "NE": ("R", "L")}
    stubs = {k: make_stub(p, feeds[k], p.stub_dist, [(t[0], p.stub_a), (t[1], p.stub_b)])
             for k, t in turns.items()}
    rot = lambda pts: [(-x, -y) for x, y in pts]
    for a_, b_ in (("S", "N"), ("SW", "NE"), ("SE", "NW"), ("E", "W")):
        feeds[a_], stubs[a_] = rot(feeds[b_]), rot(stubs[b_])
    lay.feeds = [Feed(n, feeds[n], pos[n], stubs[n]) for n in ELEMENT_ORDER]
    lay.leaves = {"UR": (a, yl), "UL": (-a, yl), "LL": (-a, -yl), "LR": (a, -yl)}
    half = P + p.W / 2 + p.margin
    halfy = P + p.L / 2 + p.margin
    lay.board = (-half, -halfy, half, halfy)
    return lay
