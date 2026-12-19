"""Auto-placement of small parts and a grid A* router for the non-RF nets.

The RF copper (feeds, stubs, arms, radio chain) is laid by gen_pcb.py from the
simulated geometry. This router only connects control, UART/SWD, power and
pull-up nets, and drops GND vias next to every GND pad.

Rules it follows
- top layer (F.Cu) everywhere except inside the GCPW ground bands of RF lines;
- bottom layer (B.Cu = the antenna ground plane) only inside small windows:
  one hop under each arm pair (identical for all four arms), one hop at each
  leaf switch, the radio sector, and the electronics tab;
- 0.2 mm signal tracks, 0.4-0.5 mm power tracks, >= 0.15 mm clearance
  (JLC minimum 0.127 mm), 0.6/0.3 mm vias.
"""
import heapq
import math
import os

import numpy as np
from scipy import ndimage
from shapely.geometry import LineString, Point, Polygon, box
from shapely.ops import unary_union

import pcbnew
import netlist as NL
import layout_plan as LP
import gen_pcb as GP

RES = 0.1                      # grid, mm
CLR = 0.17                     # clearance, mm (rule 0.15 + grid margin)
XMIN, XMAX = LP.X0 - 1, LP.TAB[2] + 1
YMIN, YMAX = LP.Y0 - 1, LP.Y1 + 1
NX = int(round((XMAX - XMIN) / RES)) + 1
NY = int(round((YMAX - YMIN) / RES)) + 1

WIDTH = {"VBUS": GP.W_VBUS, "+3V1": GP.W_PWR, "+3V0_RF": GP.W_PWR}


def ij(x, y):
    return int(round((x - XMIN) / RES)), int(round((y - YMIN) / RES))


def xy(i, j):
    return XMIN + i * RES, YMIN + j * RES


# --------------------------------------------------------------------------- placement
TP_POS = {   # test points: net -> geom position (fixed, reachable through the case)
    "VBUS": (95.6, 47.0), "+3V1": (96.0, 39.6), "GND#1": (96.0, 32.0), "ESP_U0TXD": (121.4, 22.4),
    "ESP_U0RXD": (118.6, 22.4), "ESP_EN": (115.6, 40.2), "ESP_BOOT": (112.2, 24.6),
    "NRF_TXD": (102.8, 26.6), "NRF_RXD": (104.4, 25.3), "NRF_BOOT": (106.0, 24.0), "NRF_PWR_EN": (109.6, 24.0),
    "NRF_SWDIO": (9.0, 2.4), "NRF_SWDCLK": (9.0, 0.4), "NRF_RESET": (10.0, 4.3),
    "SW_VC1": (-8.8, 6.0), "SW_VC2": (-10.35, 7.8), "SW_LEAF_A": (-15.2, 9.6), "SW_LEAF_B": (-14.2, 7.4),
    "+3V0_RF": (29.8, 12.4), "GND#2": (29.8, 10.2),
}

# preferred anchor (IC ref) per passive; otherwise any IC pad on a shared non-GND net
ANCHOR = {"C1": "U2", "C2": "U2", "C3": "U2", "C4": "U2", "R3": "U2", "R4": "U2", "R1": "J1", "R2": "J1",
          "C7": "U4", "C8": "U4", "R5": "U4", "C9": "U4", "R6": "U4", "R7": "U4", "R8": "U4", "R9": "D1",
          "R12": "U4"}
TAB_REFS = {"J1", "U1", "U2", "U4", "SW1", "SW2", "D1"}


def rf_keepout():
    """Regions no small part may be placed in: patches (+3 mm), RF lines (+GCPW band)."""
    P = LP.P
    shapes = [pp.envelope.buffer(P.c) for pp in LP.LAY.patch_polys()]
    for f in LP.LAY.feeds:
        shapes.append(LineString(f.path).buffer(P.w / 2 + P.s + P.gw))
        shapes.append(LineString(f.stub).buffer(P.w / 2 + P.s + P.gw))
    for leaf, pts in LP.ARMS.items():
        shapes.append(LineString(pts).buffer(P.w / 2 + P.s + P.gw))
    shapes += [box(*w) for w in LP.CROSSINGS]
    return unary_union(shapes)


def fp_box(fp, margin=0.15):
    bb = fp.GetBoundingBox(False, False)
    x0, x1 = bb.GetLeft() / 1e6 - GP.OX, bb.GetRight() / 1e6 - GP.OX
    y0, y1 = GP.OY - bb.GetBottom() / 1e6, GP.OY - bb.GetTop() / 1e6
    return box(x0 - margin, y0 - margin, x1 + margin, y1 + margin)


def auto_place(bd, parts, pl):
    occupied = [fp_box(fp) for fp in bd.fps.values() if not fp.GetReference().startswith("AE")]
    forbid = rf_keepout()
    board = LP.BOARD.buffer(-0.6)
    tab = box(*LP.TAB)
    gnd_tp = 0
    todo = [p for p in NL.PARTS if p.ref not in pl]
    # test points first (fixed spots)
    for p in [q for q in todo if q.ref.startswith("TP")]:
        net = p.pins["1"]
        key = net
        if net == "GND":
            gnd_tp += 1
            key = f"GND#{gnd_tp}"
        x, y = TP_POS[key]
        fp = bd.add_part(p, x, y, 0)
        occupied.append(fp_box(fp))
    for p in [q for q in todo if not q.ref.startswith("TP")]:
        nets = [n for n in p.pins.values() if n and n != "GND"]
        anchor = None
        cands = []
        for ref, fp in bd.fps.items():
            if not ref.startswith(("U", "J", "SW", "D")) or ref == p.ref:
                continue
            if ANCHOR.get(p.ref) and ANCHOR[p.ref] != ref:
                continue
            for pd in fp.Pads():
                if pd.GetNetname() in nets:
                    cands.append((ref, pd))
        assert cands, p.ref
        newfp = bd.add_part(p, 0, 0, 0)
        placed = False
        for ref, pd in cands:
            fp = bd.fps[ref]
            c = GP.G(fp.GetPosition())
            a = GP.G(pd.GetPosition())
            d = a - c
            if abs(d[0]) >= abs(d[1]):
                u = np.array([np.sign(d[0]) or 1.0, 0.0])
            else:
                u = np.array([0.0, np.sign(d[1]) or 1.0])
            v = np.array([-u[1], u[0]])
            in_tab = ref in TAB_REFS
            for dist in np.arange(1.8, 20.0, 0.5):
                for lat in (0, 1, -1, 2, -2, 3, -3, 4, -4, 5, -5, 6, -6):
                    for rot in ((90, 270) if u[0] != 0 else (0, 180)) + ((0, 180) if u[0] != 0 else (90, 270)):
                        pos = a + u * dist + v * lat * 1.0
                        newfp.SetPosition(GP.V(*pos))
                        newfp.SetOrientationDegrees(rot)
                        bx = fp_box(newfp)
                        if not board.contains(bx):
                            continue
                        if in_tab != tab.contains(bx.centroid):
                            continue
                        if bx.intersects(forbid) or any(bx.intersects(o) for o in occupied):
                            continue
                        pads = list(newfp.Pads())
                        if len(pads) == 2:
                            near = min(pads, key=lambda q: np.linalg.norm(GP.G(q.GetPosition()) - a))
                            if near.GetNetname() != pd.GetNetname():
                                continue
                        placed = True
                        break
                    if placed:
                        break
                if placed:
                    break
            if placed:
                break
        assert placed, f"could not place {p.ref}"
        occupied.append(fp_box(newfp))


# --------------------------------------------------------------------------- rasterisation
class Grid:
    def __init__(self):
        self.occ = np.zeros((2, NX, NY), np.int32)      # 0 free, -1 blocked, k>0 owned by net k
        self.netid = {}
        self.ok_b = np.zeros((NX, NY), bool)            # bottom layer allowed

    def nid(self, net):
        if net not in self.netid:
            self.netid[net] = len(self.netid) + 1
        return self.netid[net]

    def mark_poly(self, layer, poly, owner):
        """owner: net id (>0) or -1. Cells already owned by another net become -1."""
        if poly.is_empty:
            return
        x0, y0, x1, y1 = poly.bounds
        i0, j0 = ij(x0, y0)
        i1, j1 = ij(x1, y1)
        i0, j0 = max(i0, 0), max(j0, 0)
        i1, j1 = min(i1, NX - 1), min(j1, NY - 1)
        if i1 < i0 or j1 < j0:
            return
        xs = XMIN + np.arange(i0, i1 + 1) * RES
        ys = YMIN + np.arange(j0, j1 + 1) * RES
        X, Y = np.meshgrid(xs, ys, indexing="ij")
        from shapely import contains_xy
        m = contains_xy(poly, X, Y)
        sub = self.occ[layer, i0:i1 + 1, j0:j1 + 1]
        if owner < 0:
            sub[m] = -1
        else:
            conflict = m & (sub != 0) & (sub != owner)
            sub[m & (sub == 0)] = owner
            sub[conflict] = -1


def _restore(self, layer, poly, owner):
    x0, y0, x1, y1 = poly.bounds
    i0, j0 = ij(x0, y0)
    i1, j1 = ij(x1, y1)
    from shapely import contains_xy
    X, Y = np.meshgrid(XMIN + np.arange(i0, i1 + 1) * RES, YMIN + np.arange(j0, j1 + 1) * RES, indexing="ij")
    m = contains_xy(poly, X, Y)
    self.occ[layer, i0:i1 + 1, j0:j1 + 1][m] = owner


Grid.restore = _restore


def pad_poly(pd):
    """True copper outline of a pad (geom coords)."""
    try:
        ps = pd.GetEffectivePolygon(pcbnew.F_Cu, pcbnew.ERROR_INSIDE)
        polys = []
        for k in range(ps.OutlineCount()):
            ol = ps.Outline(k)
            pts = [(ol.CPoint(m).x / 1e6 - GP.OX, GP.OY - ol.CPoint(m).y / 1e6) for m in range(ol.PointCount())]
            if len(pts) >= 3:
                polys.append(Polygon(pts).buffer(0))
        if polys:
            return unary_union(polys)
    except Exception:
        pass
    bb = pd.GetBoundingBox()
    x0, x1 = bb.GetLeft() / 1e6 - GP.OX, bb.GetRight() / 1e6 - GP.OX
    y0, y1 = GP.OY - bb.GetBottom() / 1e6, GP.OY - bb.GetTop() / 1e6
    return box(x0, y0, x1, y1)


def build_grid(bd, rf_lines, fences):
    g = Grid()
    infl = CLR + 0.1                   # clearance + half of a 0.2 mm track
    outside = box(XMIN - 5, YMIN - 5, XMAX + 5, YMAX + 5).difference(LP.BOARD.buffer(-0.35))
    for L in (0, 1):
        g.mark_poly(L, outside, -1)
    P = LP.P
    # RF lines: whole GCPW band blocked on top, except tiny windows at the root/leaf pins
    pin_win = unary_union([Point(0, 0).buffer(1.9)] + [Point(*c).buffer(1.3) for c in LP.LEAF.values()])
    for pts, w, net in rf_lines:
        # signals may use the outer part of the GCPW ground strip (beyond the via fence);
        # the fence vias themselves are marked as obstacles below
        band = LineString(pts).buffer(w / 2 + P.s + 1.0, cap_style="flat", join_style="mitre")
        g.mark_poly(0, band.difference(pin_win), -1)
    # every pad (all layers it is on): clearance halo first, raw copper restored afterwards
    raw = []
    for ref, fp in bd.fps.items():
        for pd in fp.Pads():
            net = pd.GetNetname()
            if not pd.IsOnLayer(pcbnew.F_Cu) and pd.GetAttribute() == pcbnew.PAD_ATTRIB_SMD:
                continue
            th = pd.GetAttribute() in (pcbnew.PAD_ATTRIB_PTH, pcbnew.PAD_ATTRIB_NPTH)
            # holes need 0.25 mm to copper: widen the halo of plated and unplated holes
            poly = pad_poly(pd).buffer(infl + (0.12 if th else 0.0))
            owner = g.nid(net) if net else -1
            g.mark_poly(0, poly, owner)
            if th:
                g.mark_poly(1, poly, owner)
            if net:
                raw.append((pad_poly(pd), owner, th))
    # existing tracks (RF) and vias
    for t in bd.b.GetTracks():
        net = t.GetNetname()
        owner = g.nid(net) if net else -1
        if t.GetClass() == "PCB_VIA":
            c = GP.G(t.GetPosition())
            disk = Point(*c).buffer(GP.VIA_D / 2 + infl)
            g.mark_poly(0, disk, owner)
            g.mark_poly(1, disk, owner)
        else:
            a, b = GP.G(t.GetStart()), GP.G(t.GetEnd())
            seg = LineString([tuple(a), tuple(b)]).buffer(t.GetWidth() / 2e6 + infl)
            g.mark_poly(0 if t.GetLayer() == pcbnew.F_Cu else 1, seg, owner)
    for poly, owner, th in raw:
        g.restore(0, poly, owner)
        if th:
            g.restore(1, poly, owner)
    # footprint keep-out areas (U.FL) block both layers
    for fp in bd.fps.values():
        for z in fp.Zones():
            if z.GetIsRuleArea():
                ol = z.Outline().Outline(0)
                kp = Polygon([(ol.CPoint(k).x / 1e6 - GP.OX, GP.OY - ol.CPoint(k).y / 1e6) for k in range(ol.PointCount())])
                for L in (0, 1):
                    g.mark_poly(L, kp.buffer(0.3), -1)
    # patches block the top layer
    for pp in LP.LAY.patch_polys():
        g.mark_poly(0, pp.buffer(P.c - 0.5), -1)
    # bottom layer windows
    wins = [box(*w) for w in LP.CROSSINGS]
    for name, c in LP.LEAF.items():
        d = LP.leaf_dir(name)
        n = np.array([-d[1], d[0]])
        a, b = c + 0.3 * d, c + 6.6 * d
        pts = [a - 4.5 * n, b - 4.5 * n, b + 4.5 * n, a + 4.5 * n]
        wins.append(Polygon(pts))
    wins.append(box(LP.X1 - 4, LP.TAB[1], LP.TAB[2], LP.TAB[3]))       # electronics tab
    wins.append(box(5.0, -20.0, 36.0, 16.0))                            # radio sector
    from shapely import contains_xy
    X, Y = np.meshgrid(XMIN + np.arange(NX) * RES, YMIN + np.arange(NY) * RES, indexing="ij")
    g.ok_b = contains_xy(unary_union(wins), X, Y)
    return g


# --------------------------------------------------------------------------- A*
STEPS = [(1, 0, 1.0), (-1, 0, 1.0), (0, 1, 1.0), (0, -1, 1.0),
         (1, 1, 1.4142), (1, -1, 1.4142), (-1, 1, 1.4142), (-1, -1, 1.4142)]
B_COST, VIA_COST = 4.0, 25.0


def astar(g, net_id, starts, goals, window, width):
    i0, j0, i1, j1 = window
    W, H = i1 - i0 + 1, j1 - j0 + 1
    free = np.zeros((2, W, H), bool)
    for L in (0, 1):
        o = g.occ[L, i0:i1 + 1, j0:j1 + 1]
        free[L] = (o == 0) | (o == net_id)
    free[1] &= g.ok_b[i0:i1 + 1, j0:j1 + 1]
    extra = int(math.ceil((width / 2 - 0.1) / RES - 1e-9))
    if extra > 0:          # wide tracks: shrink the free space
        st = np.ones((2 * extra + 1, 2 * extra + 1), bool)
        for L in (0, 1):
            free[L] = ndimage.binary_erosion(free[L], st, border_value=0)
    vr = int(math.ceil((GP.VIA_D / 2 - width / 2) / RES)) + 1
    st = np.zeros((2 * vr + 1, 2 * vr + 1), bool)
    yy, xx = np.mgrid[-vr:vr + 1, -vr:vr + 1]
    st[xx ** 2 + yy ** 2 <= vr ** 2] = True
    via_ok = ndimage.binary_erosion(free[0] & free[1], st, border_value=0)
    goal_set = set()
    for (L, i, j) in goals:
        if i0 <= i <= i1 and j0 <= j <= j1:
            goal_set.add((L, i - i0, j - j0))
            free[L, i - i0, j - j0] = True
    gi = np.array([[i for (_, i, _) in goal_set], [j for (_, _, j) in goal_set]])
    if gi.size == 0:
        return None
    gx, gy = gi[0].mean(), gi[1].mean()

    def h(i, j):
        dx, dy = abs(i - gx), abs(j - gy)
        return (max(dx, dy) + 0.4142 * min(dx, dy)) * 0.8

    best = {}
    pq = []
    for (L, i, j) in starts:
        li, lj = i - i0, j - j0
        if 0 <= li < W and 0 <= lj < H:
            free[L, li, lj] = True
            best[(L, li, lj)] = 0.0
            heapq.heappush(pq, (h(li, lj), 0.0, L, li, lj))
    prev = {}
    n = 0
    while pq:
        f, cst, L, i, j = heapq.heappop(pq)
        if cst > best.get((L, i, j), 1e18) + 1e-9:
            continue
        if (L, i, j) in goal_set:
            path = [(L, i + i0, j + j0)]
            k = (L, i, j)
            while k in prev:
                k = prev[k]
                path.append((k[0], k[1] + i0, k[2] + j0))
            return path[::-1]
        n += 1
        if n > 3_000_000:
            return None
        mult = B_COST if L == 1 else 1.0
        for di, dj, c in STEPS:
            a, b = i + di, j + dj
            if 0 <= a < W and 0 <= b < H and free[L, a, b]:
                if di and dj and not (free[L, a, j] and free[L, i, b]):
                    continue
                nc = cst + c * mult
                if nc < best.get((L, a, b), 1e18):
                    best[(L, a, b)] = nc
                    prev[(L, a, b)] = (L, i, j)
                    heapq.heappush(pq, (nc + h(a, b), nc, L, a, b))
        if via_ok[i, j]:
            L2 = 1 - L
            nc = cst + VIA_COST
            if nc < best.get((L2, i, j), 1e18):
                best[(L2, i, j)] = nc
                prev[(L2, i, j)] = (L, i, j)
                heapq.heappush(pq, (nc + h(i, j), nc, L2, i, j))
    return None


def pad_cells(pd):
    poly = pad_poly(pd)
    x0, y0, x1, y1 = poly.bounds
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    cells = []
    i, j = ij(cx, cy)
    cells.append((0, i, j))
    # a few interior cells so the router can enter from any side
    for fx in (-0.3, 0.3):
        for fy in (-0.3, 0.3):
            cells.append((0,) + ij(cx + fx * (x1 - x0), cy + fy * (y1 - y0)))
    if pd.GetAttribute() == pcbnew.PAD_ATTRIB_PTH:
        cells += [(1, i, j)]
    return cells


def simplify(path):
    """Collapse runs of identical direction; returns [(layer, [(x,y),...]), ...] plus via points."""
    segs, vias = [], []
    cur_layer, cur = path[0][0], [path[0][1:]]
    for (L, i, j) in path[1:]:
        if L != cur_layer:
            vias.append(xy(*cur[-1]))
            segs.append((cur_layer, cur))
            cur_layer, cur = L, [(i, j)]
            continue
        cur.append((i, j))
    segs.append((cur_layer, cur))
    out = []
    for L, pts in segs:
        keep = [pts[0]]
        for k in range(1, len(pts) - 1):
            d1 = (pts[k][0] - pts[k - 1][0], pts[k][1] - pts[k - 1][1])
            d2 = (pts[k + 1][0] - pts[k][0], pts[k + 1][1] - pts[k][1])
            if d1 != d2:
                keep.append(pts[k])
        if len(pts) > 1:
            keep.append(pts[-1])
        out.append((L, [xy(*p) for p in keep]))
    return out, vias


def mark_track(g, L, pts, width, owner):
    infl = width / 2 + CLR + 0.1 + 0.02
    if len(pts) == 1:
        g.mark_poly(L, Point(*pts[0]).buffer(infl), owner)
    else:
        g.mark_poly(L, LineString(pts).buffer(infl), owner)


ORDER = ["SW_VC1", "SW_VC2", "SW_LEAF_A", "SW_LEAF_B", "+3V0_RF", "NRF_TXD", "NRF_RXD", "NRF_RTS", "NRF_CTS",
         "NRF_RESET", "NRF_BOOT", "NRF_SWDIO", "NRF_SWDCLK", "VBUS"]


def route_all(bd, rf_lines, fences):
    g = build_grid(bd, rf_lines, fences)
    netpads = {}
    for ref, fp in bd.fps.items():
        for pd in fp.Pads():
            n = pd.GetNetname()
            if n and n != "GND" and not GP.is_rf(n):
                netpads.setdefault(n, []).append(pd)
    def span(n):
        pts = [GP.G(p.GetPosition()) for p in netpads[n]]
        return max(np.linalg.norm(a - b) for a in pts for b in pts) if len(pts) > 1 else 0
    # short local nets (decoupling, crystal, pull-ups) first, long ones last
    manual = {"NRF_DEC1", "NRF_DEC3", "NRF_DEC4_6", "NRF_DEC5", "NRF_XC1", "NRF_XC2"}
    nets = sorted((n for n in netpads if n not in manual), key=span)
    failed = []
    for net in nets:
        pads = netpads[net]
        if len(pads) < 2:
            continue
        nid = g.nid(net)
        width = WIDTH.get(net, GP.W_SIG)
        pos = [GP.G(p.GetPosition()) for p in pads]
        cl, geoms = clusters(bd, net, pads)
        groups = sorted(set(cl))
        # grow a tree from the largest existing cluster; each new pad routes to ANY copper of the tree
        size = {c: sum(1 for k in cl if k == c) + len(geoms[c]) for c in groups}
        root = max(groups, key=lambda c: size[c])
        tree = {root}
        tree_geom = list(geoms[root])
        while len(tree) < len(groups):
            # nearest pad (not in tree) to the tree copper
            best = None
            tg = unary_union([gm for _, gm in tree_geom])
            for k in range(len(pads)):
                if cl[k] in tree:
                    continue
                d = tg.distance(Point(*pos[k]))
                if best is None or d < best[0]:
                    best = (d, k)
            k = best[1]
            s = pad_cells(pads[k]) + goal_cells(geoms[cl[k]], pos[k], 8.0)   # start anywhere on its own copper
            t = goal_cells(tree_geom, pos[k], best[0] + 30.0)
            pa = pos[k]
            path = None
            for margin in (8.0, 25.0, 60.0):
                gx0, gy0, gx1, gy1 = tg.bounds
                cx0, cy0 = max(gx0, pa[0] - best[0] - margin), max(gy0, pa[1] - best[0] - margin)
                cx1, cy1 = min(gx1, pa[0] + best[0] + margin), min(gy1, pa[1] + best[0] + margin)
                xi0, yj0 = ij(min(pa[0], cx0) - margin, min(pa[1], cy0) - margin)
                xi1, yj1 = ij(max(pa[0], cx1) + margin, max(pa[1], cy1) + margin)
                win = (max(0, xi0), max(0, yj0), min(NX - 1, xi1), min(NY - 1, yj1))
                path = astar(g, nid, s, t, win, width)
                if path:
                    break
            if not path and os.environ.get("ROUTE_DEBUG"):
                print("DEBUG fail", net, pads[k].GetParentAsString(), pads[k].GetNumber(), np.round(pa, 2))
            if not path:
                failed.append((net, pads[k].GetParentAsString(), pads[k].GetNumber()))
                tree.add(cl[k])          # give up on this cluster, keep going
                continue
            segs, vias = simplify(path)
            for L, pts in segs:
                layer = pcbnew.F_Cu if L == 0 else pcbnew.B_Cu
                if len(pts) > 1:
                    bd.track(pts, width, net, layer)
                    tree_geom.append((L, LineString(pts).buffer(width / 2)))
                mark_track(g, L, pts, width, nid)
            for (x, y) in vias:
                bd.via(x, y, net)
                for L in (0, 1):
                    g.mark_poly(L, Point(x, y).buffer(GP.VIA_D / 2 + CLR + 0.12), nid)
                    tree_geom.append((L, Point(x, y).buffer(GP.VIA_D / 2)))
            tree.add(cl[k])
            tree_geom += geoms[cl[k]]
    gnd_vias(bd, g)
    print(f"routed {len(nets)} nets, failed connections: {len(failed)}")
    for f in failed:
        print("  FAILED", f)
    return failed


def clusters(bd, net, pads):
    """Union-find of the pads of 'net' over the copper already on the board."""
    segs = []
    for t in bd.b.GetTracks():
        if t.GetNetname() != net:
            continue
        if t.GetClass() == "PCB_VIA":
            c = GP.G(t.GetPosition()); segs.append(LineString([tuple(c), tuple(c + 1e-3)]).buffer(0.3))
        else:
            segs.append(LineString([tuple(GP.G(t.GetStart())), tuple(GP.G(t.GetEnd()))]).buffer(t.GetWidth() / 2e6 + 0.01))
    seg_layers = []
    for t in bd.b.GetTracks():
        if t.GetNetname() != net:
            continue
        seg_layers.append(-1 if t.GetClass() == "PCB_VIA" else (0 if t.GetLayer() == pcbnew.F_Cu else 1))
    polys = [pad_poly(p).buffer(0.01) for p in pads] + segs
    parent = list(range(len(polys)))
    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i
    from shapely.strtree import STRtree
    tree = STRtree(polys)
    for i, pg in enumerate(polys):
        for j in tree.query(pg):
            if j != i and pg.intersects(polys[j]):
                parent[find(i)] = find(int(j))
    roots = [find(i) for i in range(len(polys))]
    geoms = {}
    for i, pg in enumerate(polys):
        if i < len(pads):
            L = 1 if pads[i].GetAttribute() == pcbnew.PAD_ATTRIB_PTH else 0
            geoms.setdefault(roots[i], []).append((0, pg))
            if L:
                geoms[roots[i]].append((1, pg))
        else:
            sl = seg_layers[i - len(pads)]
            if sl == -1:
                geoms.setdefault(roots[i], []).extend([(0, pg), (1, pg)])
            else:
                geoms.setdefault(roots[i], []).append((sl, pg))
    cl = [roots[i] for i in range(len(pads))]
    return cl, {c: geoms.get(c, []) for c in set(cl)}


def goal_cells(tree_geom, near, radius):
    """Grid cells covered by the tree copper within 'radius' of 'near'."""
    from shapely import contains_xy
    cells = []
    region = Point(*near).buffer(radius)
    for L, gm in tree_geom:
        inner = gm.buffer(-0.03)          # land well inside the copper, not on its edge
        gm = (inner if not inner.is_empty else gm).intersection(region)
        if gm.is_empty:
            continue
        x0, y0, x1, y1 = gm.bounds
        i0, j0 = ij(x0, y0); i1, j1 = ij(x1, y1)
        X, Y = np.meshgrid(XMIN + np.arange(i0, i1 + 1) * RES, YMIN + np.arange(j0, j1 + 1) * RES, indexing="ij")
        m = contains_xy(gm, X, Y)
        ii, jj = np.nonzero(m)
        cells += [(L, i0 + a, j0 + b) for a, b in zip(ii, jj)]
    return cells


def gnd_vias(bd, g):
    """A GND via next to every GND pad that the top pour might not reach."""
    gid = g.nid("GND")
    count = 0
    for ref, fp in bd.fps.items():
        if ref.startswith(("AE", "H", "FID", "NT", "U5", "U6", "U7", "U8", "U9", "U10")):
            continue           # patches, holes, stub shorts and RF ICs have their own GND vias
        for pd in fp.Pads():
            if pd.GetNetname() != "GND":
                continue
            c = GP.G(pd.GetPosition())
            done = False
            for r in (0.9, 1.2, 1.6, 2.0):
                for ang in range(0, 360, 30):
                    x = c[0] + r * math.cos(math.radians(ang))
                    y = c[1] + r * math.sin(math.radians(ang))
                    i, j = ij(x, y)
                    rr = int(math.ceil((GP.VIA_D / 2 + CLR) / RES))
                    ok = True
                    for L in (0, 1):
                        sub = g.occ[L, i - rr:i + rr + 1, j - rr:j + rr + 1]
                        if np.any((sub != 0) & (sub != gid)):
                            ok = False
                    # the connecting stub must be clear too
                    seg = LineString([tuple(c), (x, y)]).buffer(0.1 + CLR)
                    if ok:
                        x0, y0, x1, y1 = seg.bounds
                        a0, b0 = ij(x0, y0); a1, b1 = ij(x1, y1)
                        sub = g.occ[0, a0:a1 + 1, b0:b1 + 1]
                        from shapely import contains_xy
                        X, Y = np.meshgrid(XMIN + np.arange(a0, a1 + 1) * RES, YMIN + np.arange(b0, b1 + 1) * RES,
                                           indexing="ij")
                        m = contains_xy(seg, X, Y)
                        if np.any(m & (sub != 0) & (sub != gid)):
                            ok = False
                    if ok:
                        bd.via(x, y, "GND")
                        bd.track([tuple(c), (x, y)], 0.25, "GND")
                        for L in (0, 1):
                            g.mark_poly(L, Point(x, y).buffer(GP.VIA_D / 2 + CLR + 0.12), gid)
                        count += 1
                        done = True
                        break
                if done:
                    break
    print("GND vias added:", count)
