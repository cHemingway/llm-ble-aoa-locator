"""Generate hw/aoa.kicad_pcb from netlist.py + sim/geom.py + layout_plan.py.

Run with the system Python that ships KiCad's pcbnew module:
    python3.12 gen_pcb.py            # place, RF copper, route (route.py), zones, fill, save

Coordinates: geom (mm, y up, origin = array centre) -> KiCad (mm, y down) via
KX = OX + x, KY = OY - y.
"""
import json
import math
import os
import sys

import numpy as np
import pcbnew
from shapely.geometry import LineString, Point, Polygon, box
from shapely.ops import unary_union

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import netlist as NL           # noqa: E402
import layout_plan as LP       # noqa: E402
geom = LP.geom
P = LP.P
LAY = LP.LAY

OX, OY = 150.0, 120.0
STOCK_FP = "/usr/share/kicad/footprints"
VIA_D, VIA_DRILL = 0.6, 0.3          # JLC standard via (0.3 mm drill, 0.6 mm pad)
FENCE_PITCH = 2.0
W_SIG, W_PWR, W_VBUS = 0.2, 0.4, 0.5
RF_NARROW = 0.5                      # radio/match area RF trace width


def mm(v):
    return int(round(v * 1e6))


def V(x, y):
    """geom -> KiCad internal units."""
    return pcbnew.VECTOR2I(mm(OX + x), mm(OY - y))


def G(vec):
    """KiCad internal -> geom."""
    return np.array([vec.x / 1e6 - OX, OY - vec.y / 1e6])


# --------------------------------------------------------------------------- footprint library
def write_aoa_library():
    d = os.path.join(HERE, "lib", "aoa.pretty")
    os.makedirs(d, exist_ok=True)
    poly = geom.patch_polygon(P, 0, 0, 0)
    pts = " ".join(f"(xy {x:.4f} {-y:.4f})" for x, y in list(poly.exterior.coords)[:-1])
    open(os.path.join(d, "Patch_2441_1p6.kicad_mod"), "w").write(f'''(footprint "Patch_2441_1p6"
	(version 20241229) (generator "gen_pcb.py") (layer "F.Cu")
	(descr "Inset-fed patch, 1.6 mm FR4, tuned in openEMS with the PETG lid (sim/geom.py). L={P.L} W={P.W} inset={P.y0} notch gap={P.g}")
	(attr smd exclude_from_pos_files exclude_from_bom)
	(property "Reference" "AE**" (at 0 -2 0) (layer "F.Fab") (effects (font (size 1 1) (thickness 0.15))))
	(property "Value" "Patch_2441_1p6" (at 0 2 0) (layer "F.Fab") (effects (font (size 1 1) (thickness 0.15))))
	(pad "1" smd custom (at 0 0) (size 1 1) (layers "F.Cu" "F.Mask")
		(zone_connect 0)
		(options (clearance outline) (anchor rect))
		(primitives (gr_poly (pts {pts}) (width 0) (fill yes))))
	(fp_rect (start {-P.W/2 - P.c:.3f} {-P.L/2 - P.c:.3f}) (end {P.W/2 + P.c:.3f} {P.L/2 + P.c:.3f})
		(stroke (width 0.05) (type default)) (fill no) (layer "F.CrtYd"))
)
''')
    # stub short: pad 1 = stub end (feed net), pad 2 = GND, joined by copper
    w = P.w
    open(os.path.join(d, "NetTie_Stub.kicad_mod"), "w").write(f'''(footprint "NetTie_Stub"
	(version 20241229) (generator "gen_pcb.py") (layer "F.Cu")
	(descr "Shorted end of the matching stub: feed net (1) to GND (2, with a via to the bottom plane). Stub runs along -y into pad 1.")
	(attr smd exclude_from_pos_files exclude_from_bom)
	(net_tie_pad_groups "1, 2")
	(property "Reference" "NT**" (at 0 -1.5 0) (layer "F.Fab") (effects (font (size 0.5 0.5) (thickness 0.08))))
	(property "Value" "NetTie_Stub" (at 0 1.5 0) (layer "F.Fab") (effects (font (size 0.5 0.5) (thickness 0.08))))
	(pad "1" smd rect (at 0 0.25) (size {w:.3f} 0.5) (layers "F.Cu"))
	(pad "2" smd rect (at 0 1.4) (size {w:.3f} 1.2) (layers "F.Cu"))
	(fp_poly (pts (xy {-w/2:.3f} 0.25) (xy {w/2:.3f} 0.25) (xy {w/2:.3f} 1.4) (xy {-w/2:.3f} 1.4))
		(stroke (width 0) (type solid)) (fill yes) (layer "F.Cu"))
)
''')


# --------------------------------------------------------------------------- placement
def placements():
    """ref -> (x, y, rot) in geom coordinates. Passives near an IC are placed by
    auto_place() afterwards; this lists the anchors and fixed parts."""
    pl = {}
    pl["U6"] = (0.0, 0.0, LP.ROOT_ROT)
    for ref, leaf, *_ in NL.LEAVES:
        c = LP.LEAF[leaf]
        pl[ref] = (c[0], c[1], LP.LEAF_ROT[leaf])
    # radio cluster (hand placed, see radio_tracks): nRF rotated so the ANT row faces -y
    pl["U5"] = (16.5, 4.5, 270)
    pl.update({
        # matching ladder: series parts in one column (x 15.9, 2.0 mm pitch), shunt parts to the left
        "C20": (14.45, 0.90, 180), "L1": (15.90, -0.15, 270), "C21": (14.45, -1.15, 180),
        "L2": (15.90, -2.15, 270), "R17": (14.45, -3.15, 180), "J2": (11.20, -3.15, 180),
        "R16": (15.90, -4.15, 270), "C22": (15.90, -6.15, 270),
        "Y1": (19.60, -1.00, 0), "C18": (18.90, -3.00, 270), "C19": (21.90, -0.45, 0),
        "C14": (17.45, -3.40, 270), "C17": (21.60, 5.50, 0), "C13": (13.00, 0.90, 90),
        "C15": (19.90, 1.00, 0), "C16": (21.60, 6.90, 0),
        "C11": (13.40, 8.80, 270), "C12": (11.90, 2.60, 0), "C10": (18.70, 9.40, 90),
    })
    pl["U3"] = (26.5, 15.5, 180)          # ME6211 RF LDO, inputs face the corridor
    pl["C5"] = (29.3, 17.6, 0)
    pl["C6"] = (27.45, 12.4, 90)
    pl["C23"] = (-3.2, -1.5, 90)          # root VDD decoupling (left side of the root)
    pl["C24"] = (-4.4, -1.5, 90)
    # antennas / stub shorts
    for i, e in enumerate(NL.ELEMENTS, 1):
        name, cx, cy, rot = next(t for t in LAY.patches if t[0] == e)
        pl[f"AE{i}"] = (cx, cy, rot)
    # electronics tab (geom x 94.1..126.1, y 10..56); corridor lanes peel off in a staircase
    # at x 102..108.4 to the ESP32 left-side pins; power section above, buttons in between
    pl.update({
        "U4": (120.0, 31.0, 270), "J1": (100.0, 52.2, 180), "U1": (108.6, 51.2, 90),
        "U2": (100.0, 44.0, 0), "C1": (106.2, 47.2, 90), "R3": (105.7, 42.5, 90), "R4": (105.7, 40.5, 90),
        "C2": (107.0, 44.2, 90), "C3": (108.9, 44.2, 90), "C4": (110.5, 44.2, 90),
        "R1": (101.1, 48.2, 0), "R2": (98.9, 48.2, 0),
        "SW1": (101.0, 36.4, 0), "SW2": (110.0, 37.0, 0),
        "C7": (122.4, 39.1, 90), "C8": (123.7, 39.1, 90), "R5": (118.4, 38.7, 90), "C9": (117.1, 38.7, 90),
        "R6": (120.8, 38.7, 90), "D1": (120.2, 41.4, 0), "R9": (122.8, 41.4, 0),
        "R7": (113.3, 28.0, 0), "R8": (113.3, 26.9, 0), "R12": (110.6, 26.6, 90),
    })
    # mounting holes / fiducials
    for i, (x, y) in enumerate([(-87.0, 83.0), (87.0, 83.0), (87.0, -83.0), (-87.0, -83.0)], 1):
        pl[f"H{i}"] = (x, y, 0)
    for i, (x, y) in enumerate([(-80.0, 86.0), (80.0, -86.0), (97.0, 12.5)], 1):
        pl[f"FID{i}"] = (x, y, 0)
    return pl


def load_fp(fpid):
    lib, name = fpid.split(":")
    if lib == "aoa_jlc":
        path = os.path.join(HERE, "lib", "aoa_jlc.pretty")
    elif lib == "aoa":
        path = os.path.join(HERE, "lib", "aoa.pretty")
    else:
        path = os.path.join(STOCK_FP, lib + ".pretty")
    fp = pcbnew.FootprintLoad(path, name)
    assert fp is not None, fpid
    fp.SetFPID(pcbnew.LIB_ID(lib, name))
    return fp


class Board:
    def __init__(self):
        self.b = pcbnew.BOARD()
        self.nets = {}
        self.fps = {}

    def net(self, name):
        if name not in self.nets:
            n = pcbnew.NETINFO_ITEM(self.b, name)
            self.b.Add(n)
            self.nets[name] = n
        return self.nets[name]

    def add_part(self, p, x, y, rot):
        fp = load_fp(p.footprint)
        fp.SetReference(p.ref)
        fp.SetValue(p.value)
        self.b.Add(fp)
        fp.SetPosition(V(x, y))
        fp.SetOrientationDegrees(rot)
        if p.dnp:
            fp.SetDNP(True)
        if not p.in_bom:
            fp.SetExcludedFromBOM(True)
        import gen_sch
        names = gen_sch.pin_names(p.symbol)
        for pad in fp.Pads():
            num = pad.GetNumber()
            n = p.pins.get(num)
            if not n and num in names:
                # an unused pin gets the net name KiCad gives a no-connect pin (schematic parity)
                n = f"unconnected-({p.ref}-{names[num].replace('/', '{slash}')}-Pad{num})"
            if n:
                pad.SetNet(self.net(n))
        self.fps[p.ref] = fp
        return fp

    def pads(self, ref, num=None):
        return [pd for pd in self.fps[ref].Pads() if num is None or pd.GetNumber() == num]

    def pad_xy(self, ref, num):
        return G(self.pads(ref, num)[0].GetPosition())

    def track(self, pts, width, net, layer=pcbnew.F_Cu):
        for a, b in zip(pts[:-1], pts[1:]):
            if np.hypot(b[0] - a[0], b[1] - a[1]) < 1e-6:
                continue
            t = pcbnew.PCB_TRACK(self.b)
            t.SetStart(V(*a)); t.SetEnd(V(*b))
            t.SetWidth(mm(width)); t.SetLayer(layer); t.SetNet(self.net(net))
            self.b.Add(t)

    def via(self, x, y, net, d=VIA_D, drill=VIA_DRILL):
        v = pcbnew.PCB_VIA(self.b)
        v.SetPosition(V(x, y)); v.SetDrill(mm(drill)); v.SetWidth(mm(d)); v.SetNet(self.net(net))
        self.b.Add(v)
        return v

    def edge(self, poly):
        pts = list(poly.exterior.coords)
        for a, b in zip(pts[:-1], pts[1:]):
            s = pcbnew.PCB_SHAPE(self.b)
            s.SetShape(pcbnew.SHAPE_T_SEGMENT)
            s.SetStart(V(*a)); s.SetEnd(V(*b))
            s.SetLayer(pcbnew.Edge_Cuts); s.SetWidth(mm(0.1))
            self.b.Add(s)

    def zone(self, poly, net, layer, clearance=0.3, priority=0, name=""):
        polys = getattr(poly, "geoms", [poly])
        for k, pg in enumerate(polys):
            z = pcbnew.ZONE(self.b)
            z.SetLayer(layer)
            z.SetNet(self.net(net))
            ol = z.Outline()
            ol.NewOutline()
            for x, y in list(pg.exterior.coords)[:-1]:
                ol.Append(mm(OX + x), mm(OY - y))
            z.SetLocalClearance(mm(clearance))
            z.SetMinThickness(mm(0.2))
            z.SetPadConnection(pcbnew.ZONE_CONNECTION_FULL)
            z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
            z.SetAssignedPriority(priority)
            if name:
                z.SetZoneName(f"{name}_{k}")
            self.b.Add(z)

    def keepout(self, poly, layer, name):
        for k, pg in enumerate(getattr(poly, "geoms", [poly])):
            z = pcbnew.ZONE(self.b)
            z.SetIsRuleArea(True)
            z.SetDoNotAllowZoneFills(True)
            z.SetDoNotAllowTracks(False)
            z.SetDoNotAllowVias(False)
            z.SetDoNotAllowPads(False)
            z.SetDoNotAllowFootprints(False)
            z.SetLayer(layer)
            ol = z.Outline()
            ol.NewOutline()
            for x, y in list(pg.exterior.coords)[:-1]:
                ol.Append(mm(OX + x), mm(OY - y))
            z.SetZoneName(f"{name}_{k}")
            self.b.Add(z)


def fence(bd, line, offset, net="GND", skip=None, pitch=FENCE_PITCH):
    """Vias along both sides of a Manhattan centre line."""
    out = []
    ls = LineString(line)
    for side in (+1, -1):
        oc = ls.offset_curve(side * offset, join_style="mitre")
        L = oc.length
        n = int(L // pitch)
        for i in range(n + 1):
            pt = oc.interpolate(min(L, i * pitch + (L - n * pitch) / 2))
            if skip is not None and skip.contains(pt):
                continue
            out.append((pt.x, pt.y))
    return out


RF_PREFIX = ("RF_", "ROOT_", "LEAFIN_", "LEAFOUT_", "ANT_")


def is_rf(net):
    return net.startswith(RF_PREFIX)


def build(do_route=True):
    write_aoa_library()
    bd = Board()
    bd.edge(LP.BOARD)
    pl = placements()
    parts = {p.ref: p for p in NL.PARTS}
    # ---------------------------------------------------------------- RF parts at the leaves
    for ref, leaf, e1, e2 in NL.LEAVES:
        c, d = LP.LEAF[leaf], LP.leaf_dir(leaf)
        arm_cap = next(p.ref for p in NL.PARTS if p.pins.get("2") == f"LEAFIN_{leaf}")
        cc = c + LP.LEAF_CAP_C * d
        pl[arm_cap] = (cc[0], cc[1], 90 if d[0] == 0 else 0)
        for e in (e1, e2):
            f = next(f for f in LAY.feeds if f.name == e)
            p0, p1 = np.array(f.path[0]), np.array(f.path[1])
            u = (p1 - p0) / np.linalg.norm(p1 - p0)
            ccap = p0 - 0.73 * u
            cref = next(p.ref for p in NL.PARTS if p.pins.get("2") == f"ANT_{e}")
            pl[cref] = (ccap[0], ccap[1], 90 if u[0] == 0 else 0)
    # stub shorts
    for i, e in enumerate(NL.ELEMENTS, 1):
        f = next(f for f in LAY.feeds if f.name == e)
        a, b = np.array(f.stub[-2]), np.array(f.stub[-1])
        u = (b - a) / np.linalg.norm(b - a)
        rot = math.degrees(math.atan2(u[1], u[0])) + 90
        pl[f"NT{i}"] = (b[0], b[1], rot)
    # ---------------------------------------------------------------- place fixed parts
    for ref, (x, y, r) in pl.items():
        bd.add_part(parts[ref], x, y, r)
    fix_orientations(bd)
    auto_place(bd, parts, pl)
    # ---------------------------------------------------------------- RF copper
    rf_lines = rf_copper(bd)
    fences = rf_fences(bd, rf_lines)
    if do_route:
        import route
        route.route_all(bd, rf_lines, fences)
        prune(bd)
    clean_vias(bd)
    ground(bd, rf_lines)
    silkscreen(bd)
    return bd


def silkscreen(bd):
    """Reference designators go to F.Fab (the board is too dense for readable silk; the
    assembly drawing and docs/bringup.md carry them). Footprint silk graphics that touch a
    pad opening or leave the board are dropped (the fab would clip them anyway)."""
    import route
    openings = []
    for fp in bd.fps.values():
        fp.Reference().SetLayer(pcbnew.F_Fab)
        for pd in fp.Pads():
            if pd.IsOnLayer(pcbnew.F_Mask) or pd.IsOnLayer(pcbnew.F_Cu):
                openings.append(route.pad_poly(pd).buffer(0.15))
    from shapely.strtree import STRtree
    tree = STRtree(openings)
    inside = LP.BOARD.buffer(-0.2)
    dropped = 0
    for fp in bd.fps.values():
        for it in list(fp.GraphicalItems()):
            if it.GetLayer() != pcbnew.F_SilkS:
                continue
            bb = it.GetBoundingBox()
            g = box(bb.GetLeft() / 1e6 - OX, OY - bb.GetBottom() / 1e6, bb.GetRight() / 1e6 - OX, OY - bb.GetTop() / 1e6)
            if it.GetClass() == "PCB_SHAPE" and it.GetShape() == pcbnew.SHAPE_T_SEGMENT:
                g = LineString([tuple(G(it.GetStart())), tuple(G(it.GetEnd()))]).buffer(it.GetWidth() / 2e6)
            if not inside.contains(g) or any(g.intersects(openings[k]) for k in tree.query(g)):
                fp.Remove(it)
                dropped += 1
    print(f"silkscreen: dropped {dropped} footprint silk items")


def prune(bd):
    """Remove dead-end copper of signal nets: a track end that touches nothing is cut back
    to the last junction on that track (or the track is deleted if it has none), and vias
    that connect on one layer only are deleted. Repeats until nothing changes."""
    import route
    F, B = pcbnew.F_Cu, pcbnew.B_Cu
    TOL = 0.02
    pads = {}
    for fp in bd.fps.values():
        for pd in fp.Pads():
            pads.setdefault(pd.GetNetname(), []).append((pd, route.pad_poly(pd).buffer(TOL)))
    total = 0
    while True:
        items = [t for t in bd.b.GetTracks() if t.GetNetname() not in ("", "GND") and not is_rf(t.GetNetname())]
        geo = {}
        for t in items:
            if t.GetClass() == "PCB_VIA":
                geo[id(t)] = ("v", Point(*G(t.GetPosition())), t.GetWidth(F) / 2e6)
            else:
                geo[id(t)] = (t.GetLayer(), LineString([tuple(G(t.GetStart())), tuple(G(t.GetEnd()))]), t.GetWidth() / 2e6)
        def contacts(t, L, region, rr=0.0):
            """Other same-net copper on layer L that touches 'region' (a shapely geometry
            of radius rr: 0 for a track end or body, the pad radius for a via)."""
            out = []
            net = t.GetNetname()
            for o in items:
                if o is t or o.GetNetname() != net:
                    continue
                kind, g, r = geo[id(o)]
                if kind == "v" or kind == L:
                    if g.distance(region) < max(r, rr) + TOL:
                        out.append(g)
            for pd, poly in pads.get(net, []):
                if pd.IsOnLayer(L) and poly.intersects(region):
                    out.append(poly)
            return out
        changed = 0
        for t in items:
            kind, g, r = geo[id(t)]
            if kind == "v":
                if not (contacts(t, F, g, r) and contacts(t, B, g, r)):
                    bd.b.Remove(t); changed += 1
                continue
            a, b = Point(g.coords[0]), Point(g.coords[1])
            da, db = not contacts(t, kind, a), not contacts(t, kind, b)
            if da and db:
                bd.b.Remove(t); changed += 1
                continue
            if not (da or db):
                continue
            free = a if da else b
            # farthest junction from the connected end = nearest to the free end
            fpos = g.project(free)
            cpos = g.length - fpos
            hits = []
            for h in contacts(t, kind, g):
                x = g.project(h if h.geom_type == "Point" else h.centroid)
                if h.geom_type != "Point":             # a pad or track: its extent along this segment
                    ov = g.intersection(h.buffer(TOL))
                    if not ov.is_empty:
                        x = min((g.project(Point(c)) for c in getattr(ov, "coords", [])), key=lambda v: abs(v - fpos),
                                default=x)
                if abs(x - cpos) > 1e-3:
                    hits.append(x)
            if not hits:
                bd.b.Remove(t); changed += 1
                continue
            q = g.interpolate(min(hits, key=lambda x: abs(x - fpos)))
            if q.distance(free) < 1e-3:
                continue
            if da:
                t.SetStart(V(q.x, q.y))
            else:
                t.SetEnd(V(q.x, q.y))
            changed += 1
        if not changed:
            break
        total += changed
    print(f"prune: {total} dead-end edits")


VIA_CLR = 0.18        # via to other-net copper (rule 0.15)
HOLE_GAP = 0.28       # hole edge to hole edge (rule 0.25)


def obstacles(board):
    """Non-GND copper (either layer), footprint keep-outs, fixed holes, and the GND vias."""
    import route
    other, keepouts, holes = [], [], []
    for fp in board.GetFootprints():
        for pd in fp.Pads():
            if pd.HasHole():
                holes.append((G(pd.GetPosition()), max(pd.GetDrillSizeX(), pd.GetDrillSizeY()) / 2e6))
            if pd.GetNetname() != "GND" and (pd.IsOnLayer(pcbnew.F_Cu) or pd.IsOnLayer(pcbnew.B_Cu)):
                other.append(route.pad_poly(pd))       # (paste-only EP segments are not copper)
        for z in fp.Zones():
            if z.GetIsRuleArea():
                ol = z.Outline().Outline(0)
                keepouts.append(Polygon([(ol.CPoint(k).x / 1e6 - OX, OY - ol.CPoint(k).y / 1e6)
                                         for k in range(ol.PointCount())]))
    gvias = []
    for t in board.GetTracks():
        if t.GetClass() == "PCB_VIA":
            if t.GetNetname() == "GND":
                gvias.append(t)
            else:
                c = G(t.GetPosition())
                other.append(Point(*c).buffer(t.GetWidth(pcbnew.F_Cu) / 2e6))
                holes.append((c, t.GetDrill() / 2e6))
        elif t.GetNetname() != "GND":
            other.append(LineString([tuple(G(t.GetStart())), tuple(G(t.GetEnd()))]).buffer(t.GetWidth() / 2e6))
    from shapely.strtree import STRtree
    return other, STRtree(other), keepouts, holes, gvias


def via_ok(c, ob, holes, d=VIA_D, drill=VIA_DRILL):
    other, tree, keepouts = ob
    disk = Point(*c).buffer(d / 2 + VIA_CLR)
    return not (any(disk.intersects(other[k]) for k in tree.query(disk)) or not LP.BOARD.buffer(-0.6).contains(Point(*c))
                or any(k.intersects(disk) for k in keepouts)
                or any(np.hypot(*(np.asarray(c) - h)) < drill / 2 + hr + HOLE_GAP for h, hr in holes))


def clean_vias(bd):
    """Drop GND vias (fences, stitching, pad vias) that would break a clearance or
    hole-to-hole rule, together with any GND stub track that only served them."""
    other, tree, keepouts, holes, gvias = obstacles(bd.b)
    removed = []
    for v in gvias:
        c = G(v.GetPosition())
        r = v.GetDrill() / 2e6
        bad = not via_ok(c, (other, tree, keepouts), holes, v.GetWidth(pcbnew.F_Cu) / 1e6, v.GetDrill() / 1e6)
        if bad:
            removed.append(v)
        else:
            holes.append((c, r))
    gone = {tuple(np.round(G(v.GetPosition()), 4)) for v in removed}
    for t in list(bd.b.GetTracks()):
        if t.GetClass() != "PCB_VIA" and t.GetNetname() == "GND":
            if tuple(np.round(G(t.GetEnd()), 4)) in gone or tuple(np.round(G(t.GetStart()), 4)) in gone:
                bd.b.Remove(t)
    for v in removed:
        bd.b.Remove(v)
    print(f"clean_vias: removed {len(removed)} of {len(gvias)} GND vias")


def stitch(b, pitch=5.0):
    """GND stitching vias through the filled top pour on a 'pitch' grid, and at least one
    via in every top-pour island that has none (an island with no via is not grounded)."""
    other, tree, keepouts, holes, gvias = obstacles(b)
    ob = (other, tree, keepouts)
    have = [G(v.GetPosition()) for v in gvias]
    added = 0
    def add(c):
        nonlocal added
        v = pcbnew.PCB_VIA(b)
        v.SetPosition(V(*c)); v.SetDrill(mm(VIA_DRILL)); v.SetWidth(mm(VIA_D)); v.SetNet(b.FindNet("GND"))
        b.Add(v)
        holes.append((np.asarray(c), VIA_DRILL / 2)); have.append(np.asarray(c))
        added += 1
    # zones come back from a reloaded board in (random) UUID order: sort them, or the
    # stitching result changes from run to run
    for z in sorted(b.Zones(), key=lambda z: (z.GetZoneName(), z.GetLayer())):
        if z.GetNetname() != "GND" or not z.IsOnLayer(pcbnew.F_Cu) or z.GetIsRuleArea():
            continue
        ps = z.GetFilledPolysList(pcbnew.F_Cu)
        for k in range(ps.OutlineCount()):
            ol = ps.Outline(k)
            pg = Polygon([(ol.CPoint(m).x / 1e6 - OX, OY - ol.CPoint(m).y / 1e6) for m in range(ol.PointCount())])
            for h in range(ps.HoleCount(k)):
                hl = ps.Hole(k, h)
                pg = pg.difference(Polygon([(hl.CPoint(m).x / 1e6 - OX, OY - hl.CPoint(m).y / 1e6)
                                            for m in range(hl.PointCount())]))
            core = pg.buffer(-(VIA_D / 2 + 0.05))
            if core.is_empty:
                continue
            x0, y0, x1, y1 = core.bounds
            inside = [h for h in have if pg.contains(Point(*h))]
            for step, need_one in ((pitch, False), (0.25, True)):
                if need_one and inside:
                    break
                for x in np.arange(x0, x1 + 1e-9, step):
                    for y in np.arange(y0, y1 + 1e-9, step):
                        c = np.array([x, y])
                        if not core.contains(Point(x, y)):
                            continue
                        if any(np.hypot(*(c - h)) < (pitch / 2 if not need_one else 0) + 0.01 for h in inside):
                            continue
                        if via_ok(c, ob, holes):
                            add(c); inside.append(c)
                            if need_one:
                                break
                    if need_one and inside:
                        break
    print(f"stitch: added {added} GND vias")
    return added


def drop_dangling(b):
    """After a fill: remove GND vias that reach GND copper on only one layer."""
    F, B = pcbnew.F_Cu, pcbnew.B_Cu
    zones = {L: [z for z in b.Zones() if z.GetNetname() == "GND" and z.IsOnLayer(L) and not z.GetIsRuleArea()]
             for L in (F, B)}
    def on(L, v):
        p = v.GetPosition()
        if any(z.GetFilledPolysList(L).Contains(p) for z in zones[L]):
            return True
        for t in b.GetTracks():
            if t.GetClass() != "PCB_VIA" and t.GetNetname() == "GND" and t.GetLayer() == L:
                if t.GetStart() == p or t.GetEnd() == p:
                    return True
        for fp in b.GetFootprints():
            for pd in fp.Pads():
                if pd.GetNetname() == "GND" and pd.IsOnLayer(L) and pd.HitTest(p):
                    return True
        return False
    drop = [v for v in b.GetTracks() if v.GetClass() == "PCB_VIA" and v.GetNetname() == "GND"
            and not (on(F, v) and on(B, v))]
    for v in drop:
        b.Remove(v)
    print(f"drop_dangling: removed {len(drop)} GND vias")
    return len(drop)


# two-pad parts whose orientation is set by which pad must face where: ref -> (net, direction)
ORIENT = {"C20": ("RF_ANT", (1, 0)), "C21": ("RF_M1", (1, 0)), "R17": ("RF_50", (1, 0)),
          "L1": ("RF_ANT", (0, 1)), "L2": ("RF_M1", (0, 1)), "R16": ("RF_50", (0, 1)), "C22": ("RF_SW", (0, 1)),
          "C11": ("+3V0_RF", (0, 1)), "C23": ("+3V0_RF", (0, 1)), "C24": ("+3V0_RF", (0, 1)),
          "C6": ("+3V0_RF", (0, 1)), "C13": ("NRF_DEC5", (0, 1)), "R1": ("CC1", (1, 0)), "R2": ("CC2", (-1, 0)),
          "C12": ("+3V0_RF", (1, 0))}


def orient(bd, ref, net, direction):
    """Rotate a two-pad part by 180 deg if its 'net' pad does not face 'direction'."""
    fp = bd.fps[ref]
    c = G(fp.GetPosition())
    p = G(next(pd for pd in fp.Pads() if pd.GetNetname() == net).GetPosition())
    if np.dot(p - c, np.asarray(direction, float)) < 0:
        fp.SetOrientationDegrees(fp.GetOrientationDegrees() + 180)


def fix_orientations(bd):
    for ref, (net, d) in ORIENT.items():
        orient(bd, ref, net, d)
    for ref, leaf, e1, e2 in NL.LEAVES:
        arm_cap = next(p.ref for p in NL.PARTS if p.pins.get("2") == f"LEAFIN_{leaf}")
        orient(bd, arm_cap, f"ROOT_{leaf}", LP.leaf_dir(leaf))          # arm side away from the leaf
        for e in (e1, e2):
            f = next(f for f in LAY.feeds if f.name == e)
            p0, p1 = np.array(f.path[0]), np.array(f.path[1])
            cref = next(p.ref for p in NL.PARTS if p.pins.get("2") == f"ANT_{e}")
            orient(bd, cref, f"ANT_{e}", p1 - p0)                         # feed side towards the patch


def rf_copper(bd):
    """Deterministic RF tracks. Returns centre lines (for keep-outs and fences)."""
    lines = []          # (points, width, net)
    # feeds: cap outer pad -> port -> geom path -> inset end
    for f in LAY.feeds:
        e = f.name
        cref = next(p.ref for p in NL.PARTS if p.pins.get("2") == f"ANT_{e}")
        outer = bd.pad_xy(cref, "2")
        inset_end = geom.feed_entry(P, *f.patch)[1]
        p0, p1 = np.array(f.path[0]), np.array(f.path[1])
        u = (p1 - p0) / np.linalg.norm(p1 - p0)
        start = p0 + 0.2 * u            # round end of the wide track stays 0.35 mm clear of the inner cap pad
        bd.track([tuple(outer), tuple(start)], 0.5, f"ANT_{e}")
        pts = [tuple(start)] + [tuple(q) for q in f.path[1:]] + [tuple(inset_end)]
        bd.track(pts, P.w, f"ANT_{e}")
        lines.append((pts, P.w, f"ANT_{e}"))
        stub = [np.array(q) for q in f.stub]
        us = (stub[-1] - stub[-2]) / np.linalg.norm(stub[-1] - stub[-2])
        stub[-1] = stub[-1] - 0.15 * us  # the net-tie footprint carries the copper on to the short
        bd.track([tuple(q) for q in stub], P.w, f"ANT_{e}")
        lines.append(([tuple(q) for q in stub], P.w, f"ANT_{e}"))
        bd.via(*bd.pad_xy(f"NT{NL.ELEMENTS.index(e) + 1}", "2"), "GND")     # the stub's short to the plane
        # leaf output pin -> inner cap pad
        leafref, leaf, e1, e2 = next(t for t in NL.LEAVES if e in t[2:])
        pin = "1" if e == e1 else "3"
        a = bd.pad_xy(leafref, pin)
        bpt = bd.pad_xy(cref, "1")
        bd.track([tuple(a), tuple(bpt)], 0.2, f"LEAFOUT_{e}")
    # arms: root pad -> arm -> cap outer pad; cap inner pad -> leaf input
    pinof = {v: k for k, v in NL.ROOT_TO_LEAF.items()}
    for ref, leaf, *_ in NL.LEAVES:
        rp = bd.pad_xy("U6", pinof[leaf])
        arm = [np.array(q, float) for q in LP.ARMS[leaf]]
        arm_cap = next(p.ref for p in NL.PARTS if p.pins.get("2") == f"LEAFIN_{leaf}")
        outer = bd.pad_xy(arm_cap, "1")           # pin 1 = ROOT_x (arm side), pin 2 = LEAFIN_x
        # narrow (0.2 mm) exit from the 0.4 mm-pitch root pins, starting at the pad's outer end
        exit0 = rp + np.array([0.0, 0.12 * np.sign(rp[1])])
        narrow = [exit0] + arm[1:LP.N_NARROW]
        bd.track([tuple(q) for q in narrow], 0.2, f"ROOT_{leaf}")
        # 50 ohm run; it stops 0.45 mm short of the cap pad so its round end clears the inner pad
        d = LP.leaf_dir(leaf)
        end = LP.LEAF[leaf] + (LP.LEAF_CAP_OUT + 0.45) * d
        wide = arm[LP.N_NARROW - 1:-1] + [end]
        bd.track([tuple(q) for q in wide], P.w, f"ROOT_{leaf}")
        bd.track([tuple(end), tuple(outer)], 0.5, f"ROOT_{leaf}")
        lines.append(([tuple(q) for q in wide], P.w, f"ROOT_{leaf}"))
        inner = bd.pad_xy(arm_cap, "2")
        lp = bd.pad_xy(ref, "5")
        bd.track([tuple(inner), tuple(lp)], 0.2, f"LEAFIN_{leaf}")
    radio_tracks(bd, lines)
    control_bundle(bd)
    corridor_bundle(bd)
    leaf_controls(bd)
    return lines


def radio_tracks(bd, lines):
    """Hand-routed nRF52833 neighbourhood (matching network, crystal, DEC pins)."""
    def pad(ref, net=None, num=None):
        for pd in bd.pads(ref):
            if (num and pd.GetNumber() == num) or (net and pd.GetNetname() == net):
                return GP_xy(pd)
        raise KeyError((ref, net, num))
    def GP_xy(pd):
        return tuple(G(pd.GetPosition()))
    def tip(num, out=0.45):
        """Point just beyond the outer end of nRF pad 'num'."""
        pd = bd.pads("U5", num)[0]
        c = G(pd.GetPosition()); u = c - G(bd.fps["U5"].GetPosition())
        u = np.array([np.sign(u[0]), 0.0]) if abs(u[0]) > abs(u[1]) else np.array([0.0, np.sign(u[1])])
        return tuple(c + u * out)
    T = bd.track
    w = 0.2
    # RF chain: ANT -> (C20 shunt) -> L1 -> (C21 shunt) -> L2 -> RF_50 -> R16 / R17
    ant = pad("U5", num="24")
    T([ant, (ant[0], ant[1] - 0.6)], 0.2, "RF_ANT")          # pin-pitch width until clear of pins 23/25
    T([(ant[0], ant[1] - 0.6), (ant[0], pad("L1", "RF_ANT")[1])], 0.4, "RF_ANT")
    T([pad("C20", "RF_ANT"), (ant[0], pad("C20", "RF_ANT")[1])], 0.3, "RF_ANT")
    T([pad("L1", "RF_M1"), pad("L2", "RF_M1")], 0.4, "RF_M1")
    T([pad("C21", "RF_M1"), (ant[0], pad("C21", "RF_M1")[1])], 0.3, "RF_M1")
    T([pad("L2", "RF_50"), pad("R16", "RF_50")], 0.4, "RF_50")
    T([pad("R17", "RF_50"), (ant[0], pad("R17", "RF_50")[1])], 0.3, "RF_50")
    T([pad("R17", "RF_UFL"), pad("J2", num="1")], 0.4, "RF_UFL")
    T([pad("R16", "RF_SW"), pad("C22", "RF_SW")], 0.4, "RF_SW")
    c22 = pad("C22", "ROOT_RFC")
    rfc = pad("U6", num="2")
    y_run = c22[1] - 0.7
    T([c22, (c22[0], y_run), (c22[0] - 0.55, y_run)], 0.4, "ROOT_RFC")
    pts = [(c22[0] - 0.55, y_run), (RFC_X, y_run), (RFC_X, rfc[1]), (rfc[0] + 1.2, rfc[1])]
    T(pts, P.w, "ROOT_RFC")
    T([(rfc[0] + 1.2, rfc[1]), (rfc[0] + 0.12, rfc[1])], 0.2, "ROOT_RFC")
    lines.append((pts, P.w, "ROOT_RFC"))
    # crystal
    x1 = tip("28"); T([pad("U5", num="28"), x1, (x1[0], pad("Y1", "NRF_XC1")[1]), pad("Y1", "NRF_XC1")], w, "NRF_XC1")
    T([pad("Y1", "NRF_XC1"), (pad("Y1", "NRF_XC1")[0], pad("C18", "NRF_XC1")[1]), pad("C18", "NRF_XC1")], w, "NRF_XC1")
    x2 = tip("29"); y2 = 0.25
    T([pad("U5", num="29"), (x2[0], y2), (pad("Y1", "NRF_XC2")[0], y2), pad("Y1", "NRF_XC2")], w, "NRF_XC2")
    T([pad("Y1", "NRF_XC2"), pad("C19", "NRF_XC2")], w, "NRF_XC2")
    T([pad("Y1", num="4"), pad("Y1", num="2")], w, "GND")          # inner GND pad joins the outer one (has a via)
    # DEC3 -> C14 (down the channel)
    d3 = tip("27"); c14 = pad("C14", "NRF_DEC3")
    T([pad("U5", num="27"), (d3[0], c14[1] + 0.6), (c14[0], c14[1] + 0.3), c14], w, "NRF_DEC3")
    # DEC6 -> down the channel, around the crystal, up the right side to DEC4 / C17
    d6 = tip("26"); c17 = pad("C17", "NRF_DEC4_6"); d4 = pad("U5", num="38")
    T([pad("U5", num="26"), (d6[0], DEC6_Y), (23.6, DEC6_Y), (23.6, c17[1] + 0.8), (c17[0], c17[1] + 0.8), c17], w,
      "NRF_DEC4_6")
    T([d4, c17], w, "NRF_DEC4_6")
    # DEC5 -> C13
    T([pad("U5", num="21"), tip("21", 0.3), pad("C13", "NRF_DEC5")], w, "NRF_DEC5")
    # VDD pin 30 -> C15 (diagonal out of the corner)
    v30 = tip("30", 0.3)
    T([pad("U5", num="30"), v30, (v30[0] + 0.6, pad("C15", "+3V0_RF")[1]), pad("C15", "+3V0_RF")], w, "+3V0_RF")
    # VDD/VDDH pins 8, 9 tied, to C11; VDD pin 40 -> C16; VDD pin 18 -> C12; DEC1 -> C10
    t8, t9 = tip("8", 0.8), tip("9", 0.8)
    c11 = pad("C11", "+3V0_RF")
    T([pad("U5", num="8"), t8, t9], w, "+3V0_RF")
    T([pad("U5", num="9"), (t9[0], 7.6)], w, "+3V0_RF")
    T([(t9[0], 7.6), (t9[0], c11[1]), c11], 0.3, "+3V0_RF")              # up and over GND pin 10
    # pin 10 (VBUS, unused -> GND) goes up-left to the C11 ground pad
    p10 = pad("U5", num="10")
    T([p10, (p10[0], 7.55), (p10[0] - 0.6, 8.15), pad("C11", "GND")], w, "GND")
    # ground pins next to the exposed pad: short ties into it (the EP has its own vias)
    for num in ("25", "37"):
        g = np.array(pad("U5", num=num))
        T([tuple(g), tuple(2 * g - np.array(tip(num, 0.7)))], w, "GND")      # straight in, away from the tip
    c5 = G(bd.fps["U5"].GetPosition())
    for dx in (-1.1, 0.0, 1.1):
        for dy in (-1.1, 0.0, 1.1):
            bd.via(c5[0] + dx, c5[1] + dy, "GND")
    # root SP4T: GND pins tied into its EP, one via in the EP
    r = G(bd.fps["U6"].GetPosition())
    for num in ("3", "6", "13"):
        g = np.array(pad("U6", num=num))
        k = 0 if abs(g[0] - r[0]) > abs(g[1] - r[1]) else 1          # the pad's own axis, straight into the EP
        e = g.copy(); e[k] = r[k] + 0.3 * np.sign(g[k] - r[k])
        T([tuple(g), tuple(e)], w, "GND")
    T([pad("U6", num="4"), pad("U6", num="3")], w, "GND")
    bd.via(r[0], r[1], "GND")
    T([pad("U5", num="40"), tip("40", 0.5), pad("C16", "+3V0_RF")], w, "+3V0_RF")
    # root control pins: straight fan-out to the left (VC1, VC2, VDD) and the root decoupling
    for num, dy in (("8", 0.0), ("9", 0.0), ("10", 0.0)):
        p0 = pad("U6", num=num)
        T([p0, (p0[0] - 1.6, p0[1])], w, bd.pads("U6", num)[0].GetNetname())
    T([pad("U5", num="1"), tip("1", 0.6), pad("C10", "NRF_DEC1")], w, "NRF_DEC1")


RFC_X = 4.2          # ROOT_RFC vertical run, clear of the LR arm (x 1.1) with room for a fence row between
DEC6_Y = -8.5        # DEC6 return run, below the ROOT_RFC line and its ground band


# switch-control bundle: lanes through the bottom-layer crossing under the UR/UL arms
LANES = {"SW_VC1": 9.4, "SW_VC2": 10.0, "+3V0_RF": 10.6, "SW_LEAF_B": 11.2, "SW_LEAF_A": 11.8}
VIA_R = {"SW_VC1": 4.0, "SW_VC2": 5.0, "+3V0_RF": 4.0, "SW_LEAF_B": 5.0, "SW_LEAF_A": 4.0}      # S_R side
VIA_L = {"SW_VC1": -8.0, "SW_VC2": -9.6, "+3V0_RF": -11.2, "SW_LEAF_B": -12.8, "SW_LEAF_A": -13.6}  # S_L side
# corridor lanes (radio -> electronics tab), bottom to top
CLANES = {"VBUS": 19.9, "NRF_PWR_EN": 20.6, "NRF_CTS": 21.2, "NRF_BOOT": 21.8, "NRF_RXD": 22.4, "NRF_TXD": 23.0}
TAB_X = {"NRF_TXD": 102.0, "NRF_RXD": 103.6, "NRF_BOOT": 105.2, "NRF_CTS": 106.8, "NRF_PWR_EN": 108.4}
ESP_PIN = {"NRF_TXD": "16", "NRF_RXD": "18", "NRF_BOOT": "19", "NRF_CTS": "20", "NRF_PWR_EN": "21"}


def corridor_bundle(bd):
    def pad(ref, num):
        return tuple(G(bd.pads(ref, num)[0].GetPosition()))
    def padnet(ref, net):
        return tuple(G(next(pd for pd in bd.pads(ref) if pd.GetNetname() == net).GetPosition()))
    T, w = bd.track, 0.2
    # radio end: UART/BOOT verticals from the nRF top row
    for net, num in (("NRF_TXD", "5"), ("NRF_RXD", "4"), ("NRF_BOOT", "3"), ("NRF_CTS", "2")):
        p = pad("U5", num)
        T([p, (p[0], CLANES[net]), (TAB_X[net], CLANES[net]), (TAB_X[net], pad("U4", ESP_PIN[net])[1]),
           (pad("U4", ESP_PIN[net])[0], pad("U4", ESP_PIN[net])[1])], w, net)
    # RF LDO: enable + VBUS come down from the two lowest lanes
    ce = padnet("U3", "NRF_PWR_EN"); vin = padnet("U3", "VBUS")
    esp = pad("U4", ESP_PIN["NRF_PWR_EN"])
    T([ce, (ce[0], CLANES["NRF_PWR_EN"]), (TAB_X["NRF_PWR_EN"], CLANES["NRF_PWR_EN"]),
       (TAB_X["NRF_PWR_EN"], esp[1]), esp], w, "NRF_PWR_EN")
    T([vin, (vin[0], CLANES["VBUS"]), (96.0, CLANES["VBUS"])], W_VBUS, "VBUS")
    T([padnet("C5", "VBUS"), (vin[0], padnet("C5", "VBUS")[1])], 0.4, "VBUS")
    # RF LDO output -> C6 -> nRF VDD (C16 / pin 40); bottom links tie the VDD pin groups together
    vout = padnet("U3", "+3V0_RF"); c6 = padnet("C6", "+3V0_RF"); c16 = padnet("C16", "+3V0_RF")
    T([vout, c6], 0.4, "+3V0_RF")
    T([c6, (c16[0] + 1.4, c16[1] + 1.3), (c16[0], c16[1] + 1.3), c16], 0.3, "+3V0_RF")
    c11 = padnet("C11", "+3V0_RF")
    a, b = (c16[0], c16[1] + 1.3), (c11[0], 9.9)
    bd.via(*a, "+3V0_RF"); bd.via(*b, "+3V0_RF")
    T([a, b], 0.3, "+3V0_RF", pcbnew.B_Cu)
    c15 = padnet("C15", "+3V0_RF")
    v1, v2 = (c15[0] + 0.1, c15[1] + 0.9), (25.8, 11.4)
    T([c15, v1], 0.3, "+3V0_RF")
    bd.via(*v1, "+3V0_RF"); bd.via(*v2, "+3V0_RF")
    T([v1, (25.8, v1[1]), v2], 0.3, "+3V0_RF", pcbnew.B_Cu)
    T([v2, (v2[0], c6[1]), c6], 0.3, "+3V0_RF")
    c12 = padnet("C12", "+3V0_RF")
    p18 = pad("U5", "18")
    T([p18, (c12[0], p18[1]), c12], w, "+3V0_RF")
    v3 = (c12[0] - 0.9, c12[1] + 0.9)
    T([c12, v3], 0.3, "+3V0_RF")
    bd.via(*v3, "+3V0_RF")
    T([v3, b], 0.3, "+3V0_RF", pcbnew.B_Cu)
    # VBUS drops to the bottom layer at the tab edge (crosses under the UART fan-out)
    bd.via(96.0, CLANES["VBUS"], "VBUS")
    # USB-C VBUS pins (between GND and CC at 0.5 mm pitch): straight escapes at full width
    for pd in bd.pads("J1"):
        if pd.GetNetname() == "VBUS" and pd.GetAttribute() == pcbnew.PAD_ATTRIB_SMD:
            q = G(pd.GetPosition())
            T([tuple(q), (q[0], 47.9)], W_VBUS, "VBUS")
    # CC pull-downs face each other: one shared GND via between their ground pads
    g1, g2 = padnet("R1", "GND"), padnet("R2", "GND")
    gv = ((g1[0] + g2[0]) / 2, g1[1])
    bd.via(*gv, "GND")
    T([g1, gv, g2], 0.25, "GND")


VIA_L_UNUSED = None


def control_bundle(bd):
    def pad(ref, num):
        return tuple(G(bd.pads(ref, num)[0].GetPosition()))
    T, w = bd.track, 0.2
    # S_R: from the nRF to the S_R vias
    p15, p14 = pad("U5", "15"), pad("U5", "14")       # VC1 (lower), VC2 (upper) on the left side
    T([p15, (12.9, p15[1]), (11.5, p15[1] + 1.4), (11.5, LANES["SW_VC1"]), (VIA_R["SW_VC1"], LANES["SW_VC1"])], w, "SW_VC1")
    T([p14, (13.0, p14[1]), (12.1, p14[1] + 0.9), (12.1, LANES["SW_VC2"]), (VIA_R["SW_VC2"], LANES["SW_VC2"])], w, "SW_VC2")
    c11 = tuple(G(next(pd for pd in bd.pads("C11") if pd.GetNetname() == "+3V0_RF").GetPosition()))
    T([c11, (c11[0], LANES["+3V0_RF"]), (VIA_R["+3V0_RF"], LANES["+3V0_RF"])], 0.3, "+3V0_RF")
    p7, p6 = pad("U5", "7"), pad("U5", "6")
    T([p7, (p7[0], LANES["SW_LEAF_B"]), (VIA_R["SW_LEAF_B"], LANES["SW_LEAF_B"])], w, "SW_LEAF_B")
    T([p6, (p6[0], LANES["SW_LEAF_A"]), (VIA_R["SW_LEAF_A"], LANES["SW_LEAF_A"])], w, "SW_LEAF_A")
    # crossing: vias + bottom lanes
    for net, y in LANES.items():
        bd.via(VIA_R[net], y, net)
        bd.via(VIA_L[net], y, net)
        T([(VIA_R[net], y), (VIA_L[net], y)], 0.3 if net == "+3V0_RF" else w, net, pcbnew.B_Cu)
    # S_L: down to the root fan-out ends
    for net, num in (("SW_VC1", "8"), ("SW_VC2", "9"), ("+3V0_RF", "10")):
        r = pad("U6", num)
        end = (r[0] - 1.6, r[1])
        T([(VIA_L[net], LANES[net]), (VIA_L[net], r[1]), end], 0.3 if net == "+3V0_RF" else w, net)
    # root decoupling hangs off the root VDD line
    for ref in ("C23", "C24"):
        cp = tuple(G(next(pd for pd in bd.pads(ref) if pd.GetNetname() == "+3V0_RF").GetPosition()))
        T([cp, (cp[0], pad("U6", "10")[1])], 0.3, "+3V0_RF")


LEAF_OPEN = {"UL": (0, -1), "LL": (-1, 0), "UR": (1, 0), "LR": (0, 1)}   # side the controls arrive from


def leaf_controls(bd):
    """Escape both control pins of every leaf SPDT to its open side (identical at all four)."""
    for ref, leaf, *_ in NL.LEAVES:
        c, d = LP.LEAF[leaf], LP.leaf_dir(leaf)
        o = np.array(LEAF_OPEN[leaf], float)
        pins = {num: G(bd.pads(ref, num)[0].GetPosition()) for num in ("4", "6")}
        nets = {num: bd.pads(ref, num)[0].GetNetname() for num in ("4", "6")}
        op = max(pins, key=lambda k: np.dot(pins[k] - c, o))
        cp = "6" if op == "4" else "4"
        p = pins[op]
        bd.track([tuple(p), tuple(p + d * 0.2), tuple(c + d * 0.69 + o * 1.1), tuple(c + d * 0.69 + o * 3.0)],
                 0.15, nets[op])
        p = pins[cp]
        v1 = c + d * 0.69 - o * 1.2
        v2 = c + d * 1.9 + o * 2.0
        bd.track([tuple(p), tuple(p + d * 0.2), tuple(v1)], 0.15, nets[cp])
        bd.via(*v1, nets[cp]); bd.via(*v2, nets[cp])
        bd.track([tuple(v1), tuple(c + d * 1.9 - o * 1.2), tuple(v2)], 0.2, nets[cp], pcbnew.B_Cu)
        bd.track([tuple(v2), tuple(c + d * 1.9 + o * 3.0)], 0.2, nets[cp])
        # GND pin 2 (T-shaped, between the two outputs): straight out between the output traces to a via
        g = c - d * 1.7
        bd.track([tuple(c - d * 0.3), tuple(g)], 0.18, "GND")
        bd.via(*g, "GND")


def rf_fences(bd, lines):
    """GND via fences: geom walls for feeds/stubs, computed walls for the arms."""
    d = P.w / 2 + P.s + P.gw / 2
    vias = []
    for (a, b) in LAY.via_walls():
        ls = LineString([a, b])
        n = max(1, int(ls.length // FENCE_PITCH))
        for i in range(n + 1):
            pt = ls.interpolate(i / n, normalized=True)
            vias.append((pt.x, pt.y))
    # arms: skip near root, leaves and the control-ring crossings
    skip = unary_union([Point(0, 0).buffer(4.0)] + [Point(*c).buffer(3.6) for c in LP.LEAF.values()] +
                       [box(*w) for w in LP.CROSSINGS])
    for pts, w, net in lines:
        if net.startswith("ROOT_"):
            vias += fence(bd, pts, d, skip=skip)
    keep = []
    for x, y in vias:
        if all((x - u) ** 2 + (y - v) ** 2 > 0.8 ** 2 for u, v in keep):
            keep.append((x, y))
    for x, y in keep:
        bd.via(x, y, "GND")
    return keep


def ground(bd, rf_lines):
    """Zones: solid GND on B.Cu; on F.Cu only where the simulation had ground
    (1.5 mm strips along feeds/stubs) plus the electronics areas."""
    keep_patch = unary_union([pp.envelope.buffer(P.c, join_style="mitre") for pp in LAY.patch_polys()])
    feeds_gnd = unary_union([LineString(pts).buffer(w / 2 + P.s + P.gw, cap_style="flat", join_style="mitre")
                             for pts, w, net in rf_lines])
    centre = box(-14, -26, 40, 24.5)
    corridor = box(20, 19.5, LP.X1 + 0.5, 24.8)
    tab = box(*LP.TAB)
    esp_ant = box(LP.TAB[2] - 1.0, LP.TAB[1], LP.TAB[2] + 20, LP.TAB[3])
    top = unary_union([feeds_gnd, centre, corridor, tab]).difference(keep_patch).difference(esp_ant)
    top = top.intersection(LP.BOARD.buffer(-0.3))
    bd.zone(top, "GND", pcbnew.F_Cu, clearance=0.3, name="GND_top")
    bot = LP.BOARD.buffer(-0.3).difference(esp_ant)
    bd.zone(bot, "GND", pcbnew.B_Cu, clearance=0.3, name="GND_bot")


def auto_place(bd, parts, pl):
    """Put every unplaced part next to the IC pad it connects to (decoupling,
    pull-ups, series resistors), stepping outwards until it does not overlap."""
    import route
    route.auto_place(bd, parts, pl)


# JLC-oriented design rules (written into aoa.kicad_pro on every save: Board.Save() writes KiCad defaults)
RULES = {"min_clearance": 0.15, "min_copper_edge_clearance": 0.3, "min_hole_clearance": 0.25,
         "min_hole_to_hole": 0.25, "min_through_hole_diameter": 0.3, "min_track_width": 0.15,
         "min_via_annular_width": 0.13, "min_via_diameter": 0.6}
NETCLASS = {"clearance": 0.15, "track_width": 0.2, "via_diameter": 0.6, "via_drill": 0.3}


def project_rules():
    pro = os.path.join(HERE, "aoa.kicad_pro")
    d = json.load(open(pro))
    d["board"]["design_settings"]["rules"].update(RULES)
    for c in d["net_settings"]["classes"]:
        if c["name"] == "Default":
            c.update(NETCLASS)
    json.dump(d, open(pro, "w"), indent=2)


def schematic_net_names(path):
    """Rename nets to what the schematic calls them: nets labelled on one page only are
    '/<page>/NAME' there (gen_sch.net_names). The generator works with the plain names
    throughout; the saved file is rewritten once."""
    import re
    import gen_sch
    names = gen_sch.net_names()
    txt = open(path).read()
    sub = lambda m: m.group(1) + names.get(m.group(2), m.group(2)) + m.group(3)
    txt = re.sub(r'(\(net \d+ ")([^"]*)("\))', sub, txt)
    txt = re.sub(r'(\(net_name ")([^"]*)("\))', sub, txt)
    open(path, "w").write(txt)


def save(bd, fill=True):
    out = os.path.join(HERE, "aoa.kicad_pcb")
    bd.b.Save(out)
    schematic_net_names(out)
    project_rules()
    if fill:
        # filling a board built in memory crashes pcbnew 9.0.9; a reloaded board fills fine
        b = pcbnew.LoadBoard(out)
        pcbnew.ZONE_FILLER(b).Fill(b.Zones())
        if stitch(b):
            b.Save(out)
            b = pcbnew.LoadBoard(out)
            pcbnew.ZONE_FILLER(b).Fill(b.Zones())
        if drop_dangling(b):
            b.Save(out)
            b = pcbnew.LoadBoard(out)
            pcbnew.ZONE_FILLER(b).Fill(b.Zones())
        b.Save(out)
        project_rules()
    print("saved", out)


if __name__ == "__main__":
    bd = build(do_route="--no-route" not in sys.argv)
    save(bd, fill="--no-fill" not in sys.argv)
