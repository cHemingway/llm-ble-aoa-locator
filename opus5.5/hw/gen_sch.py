"""Generate hw/aoa.kicad_sch from netlist.py.

Hierarchical schematic: an A4 overview page and five A3 pages (Power, ESP32, Radio,
Switch, Antennas). Each page has a hand-written layout (page_* functions): parts
placed next to the IC they serve, real wires for the local circuits (regulators,
crystal, RF match, reset/boot, switch leaves), power symbols for the rails, plain
labels for nets that stay on one page and global labels between pages. Pins the
layout does not wire get a stub with a label, a power symbol or a no-connect flag
(terminate()). connectivity() checks every wire group against netlist.py before
anything is written. Symbols are copied from the KiCad 9 stock libraries and from the
project library hw/lib/aoa_jlc.kicad_sym (LCSC/EasyEDA imports).
"""
import math
import os
import uuid
from datetime import date

import netlist as NL
from sexpr import Q, parse, dump, find, get

HERE = os.path.dirname(os.path.abspath(__file__))
STOCK = "/usr/share/kicad/symbols"
LIBS = {"aoa_jlc": os.path.join(HERE, "lib", "aoa_jlc.kicad_sym")}
GRID = 2.54
_ns = uuid.UUID("6f1d3c52-6d1c-4f6b-9a77-0d7a1b2c3d4e")


def uid(*parts):
    """Deterministic UUIDs so regenerating does not churn the files."""
    return Q(str(uuid.uuid5(_ns, "/".join(map(str, parts)))))


_libcache = {}


def lib_symbol(lib_id):
    lib, name = lib_id.split(":")
    path = LIBS.get(lib, os.path.join(STOCK, lib + ".kicad_sym"))
    if path not in _libcache:
        _libcache[path] = parse(open(path).read())[0]
    root = _libcache[path]
    syms = {s[1]: s for s in root[1:] if isinstance(s, list) and s[0] == "symbol"}
    s = [x for x in syms[name]]
    ext = get(s, "extends")
    if ext:   # flatten a derived symbol: parent graphics/pins + child properties
        parent = syms[ext[1]]
        props = {p[1]: p for p in s if isinstance(p, list) and p[0] == "property"}
        body = [c for c in parent[2:] if not (isinstance(c, list) and c[0] == "property")]
        body = [_rename_units(c, ext[1], name) for c in body]
        s = ["symbol", name] + [c for c in s[2:] if not (isinstance(c, list) and c[0] == "extends")] + \
            [c for c in body if not (isinstance(c, list) and c[0] == "property" and c[1] in props)]
    s = [x for x in s]
    s[1] = Q(lib_id)
    if lib == "aoa_jlc":
        s = _fix_pin_types(s)
    return s


def _rename_units(node, old, new):
    if isinstance(node, list):
        if node and node[0] == "symbol" and isinstance(node[1], str) and node[1].startswith(old + "_"):
            node = ["symbol", Q(new + node[1][len(old):])] + node[2:]
        return [_rename_units(c, old, new) for c in node]
    return node


def _fix_pin_types(node):
    if isinstance(node, list):
        if node and node[0] == "pin" and len(node) > 1 and node[1] == "unspecified":
            node = ["pin", "passive"] + node[2:]
        return [_fix_pin_types(c) for c in node]
    return node


def pins_of(sym):
    out = []
    for p in find(sym, "pin"):
        if len(p) < 3 or not isinstance(p[1], str):
            continue
        at = get(p, "at")
        num = get(p, "number")[1]
        ln = float(get(p, "length")[1])
        out.append(dict(num=str(num), x=float(at[1]), y=float(at[2]), a=float(at[3]) if len(at) > 3 else 0.0,
                        length=ln))
    return out


def pin_names(lib_id):
    """pin number -> pin name (for KiCad's 'unconnected-(REF-NAME-PadN)' net names)."""
    out = {}
    for p in find(lib_symbol(lib_id), "pin"):
        if len(p) < 3 or not isinstance(p[1], str):
            continue
        out[str(get(p, "number")[1])] = str(get(p, "name")[1])
    return out


def bbox(sym):
    xs, ys = [0.0], [0.0]
    for p in pins_of(sym):
        xs.append(p["x"]); ys.append(p["y"])
    for r in find(sym, "rectangle"):
        for k in ("start", "end"):
            v = get(r, k); xs.append(float(v[1])); ys.append(float(v[2]))
    for pl in find(sym, "polyline"):
        for xy in find(pl, "xy"):
            xs.append(float(xy[1])); ys.append(float(xy[2]))
    return min(xs), max(xs), min(ys), max(ys)


def snap(v):
    return round(v / GRID) * GRID


def prop(name, value, x, y, hide=False, size=1.27):
    eff = ["effects", ["font", ["size", size, size]]]
    if hide:
        eff.append(["hide", "yes"])
    return ["property", Q(name), Q(value), ["at", x, y, 0], eff]


def prop_j(name, value, x, y, just=None, hide=False, size=1.27, angle=0):
    eff = ["effects", ["font", ["size", size, size]]]
    if just:
        eff.append(["justify"] + just)
    if hide:
        eff.append(["hide", "yes"])
    return ["property", Q(name), Q(value), ["at", r2(x), r2(y), angle], eff]


def r2(v):
    return round(v, 4)


# ============================================================================ geometry
POWER = {"GND": ("power:GND", "down"), "VBUS": ("power:VBUS", "up"),
         "+3V1": ("power:+3V3", "up"), "+3V0_RF": ("power:+3V0", "up")}
DIRV = {"left": (-1, 0), "right": (1, 0), "up": (0, -1), "down": (0, 1)}       # screen coords, y down
GND_ROT = {"down": 0, "right": 90, "up": 180, "left": 270}
SUP_ROT = {"up": 0, "left": 90, "down": 180, "right": 270}


def vdir(v):
    return {(-1, 0): "left", (1, 0): "right", (0, -1): "up", (0, 1): "down"}[tuple(v)]


def xform(px, py, rot, mirror):
    """symbol coords (y up) -> screen offset (y down)."""
    c, s = round(math.cos(math.radians(rot))), round(math.sin(math.radians(rot)))
    x, y = px * c - py * s, px * s + py * c
    if mirror:
        x = -x
    return x, -y


class Sheet:
    def __init__(self, name, title, paper="A3", offset=(0.0, 0.0)):
        self.name, self.title, self.paper = name, title, paper
        self.offset = offset     # applied to every coordinate when the page is written
        self.parts = {}          # ref -> (Part, X, Y, rot, mirror)
        self.segs = []           # [(a, b)]
        self.labels = []         # (net, x, y, angle)
        self.powers = []         # (net, x, y, dir)
        self.flags = []          # (net, x, y)  PWR_FLAG
        self.ncs = []
        self.texts = []          # (text, x, y, size, bold)
        self.done = set()        # (ref, num) pins already connected
        self.stub = {}           # ref -> default stub length for auto labels
        self.boxes = []          # (x0, y0, x1, y1, title) dashed group frames
        self.fields = {}         # ref -> ((dx, dy) reference, (dx, dy) value), left-justified

    # ---- parts and pins
    def place(self, ref, x, y, rot=0, mirror=False, stub=None, fields=None):
        self.parts[ref] = (PART[ref], x, y, rot, mirror)
        if stub:
            self.stub[ref] = stub
        if fields:
            self.fields[ref] = fields

    def pin(self, ref, num):
        p, X, Y, rot, mir = self.parts[ref]
        q = next(q for q in pins_of(LSYM[p.symbol]) if q["num"] == num)
        dx, dy = xform(q["x"], q["y"], rot, mir)
        a = math.radians(q["a"] + rot + 180)          # outward, symbol coords
        ox, oy = round(math.cos(a)), round(math.sin(a))
        if mir:
            ox = -ox
        return (r2(X + dx), r2(Y + dy)), (ox, -oy)

    def pt(self, p):
        if isinstance(p, str):
            ref, num = p.split(".", 1)
            self.done.add((ref, num))
            return self.pin(ref, num)[0]
        return (r2(p[0]), r2(p[1]))

    # ---- drawing primitives
    def W(self, *pts):
        ps = [self.pt(p) for p in pts]
        for a, b in zip(ps[:-1], ps[1:]):
            if a != b:
                assert a[0] == b[0] or a[1] == b[1], (self.name, a, b)
                self.segs.append((a, b))

    def pwr(self, net, p, d):
        self.powers.append((net, *self.pt(p), d))

    def lab(self, net, p, angle=0):
        self.labels.append((net, *self.pt(p), angle))

    def text(self, s, x, y, size=1.27, bold=False):
        self.texts.append((s, x, y, size, bold))

    def frame(self, x0, y0, x1, y1, title):
        self.boxes.append((x0, y0, x1, y1, title))


PART = {p.ref: p for p in NL.PARTS}
LSYM = {}
GLOBAL_NETS = set()          # filled by build(): nets that appear on more than one page


def small(p):
    return len(pins_of(LSYM[p.symbol])) <= 4


# ============================================================================ auto termination
def terminate(sh):
    """Connect every pin that the layout did not wire by hand: no-connect flag, power
    symbol (on a short stub for IC pins, grouped where several same-rail pins sit together)
    or a short stub with a net label."""
    for ref, (p, X, Y, rot, mir) in sh.parts.items():
        pins = pins_of(LSYM[p.symbol])
        info, occupied = {}, {}
        for q in pins:
            tip, out = sh.pin(ref, q["num"])
            if p.pins.get(q["num"], ""):
                occupied.setdefault(tuple(out), set()).add(tip)      # wired-by-hand pins are obstacles too
            if (ref, q["num"]) in sh.done:
                continue
            info.setdefault(tip, (q["num"], out, p.pins.get(q["num"], "")))
        # same tip, several pins (stacked): one connection
        if small(p):
            for tip, (num, out, net) in info.items():
                d = vdir(out)
                if net == "":
                    sh.ncs.append(tip)
                elif net in POWER:
                    sh.powers.append((net, *tip, d))
                else:
                    L = sh.stub.get(ref, 2.54)
                    e = (r2(tip[0] + out[0] * L), r2(tip[1] + out[1] * L))
                    sh.segs.append((tip, e))
                    if d in ("up", "down"):                 # jog sideways so the label reads horizontally
                        e2 = (r2(e[0] + 2.54), e[1])
                        sh.segs.append((e, e2))
                        sh.labels.append((net, *e2, 0))
                    else:
                        sh.labels.append((net, *e, 0 if d == "right" else 180))
            continue
        # IC: group power pins per side
        L = sh.stub.get(ref, 2.54)
        sides = {}
        for tip, (num, out, net) in info.items():
            sides.setdefault(tuple(out), []).append((tip, num, net))
        for out, lst in sides.items():
            d = vdir(out)
            along = 1 if out[0] != 0 else 0                 # coordinate index that runs along the side
            lst.sort(key=lambda t: t[0][along])
            active = [t for t in lst if t[2] != ""]
            for tip, num, net in lst:
                if net == "":
                    sh.ncs.append(tip)
            i = 0
            while i < len(active):
                tip, num, net = active[i]
                end = (r2(tip[0] + out[0] * L), r2(tip[1] + out[1] * L))
                if net not in POWER:
                    if GLOBAL_NETS and net in GLOBAL_NETS and not small(p):
                        end = (r2(tip[0] + out[0] * (L + 10.16)), r2(tip[1] + out[1] * (L + 10.16)))
                    sh.segs.append((tip, end))
                    ang = {"right": 0, "left": 180, "up": 90, "down": 270}[d]
                    sh.labels.append((net, *end, ang))
                    i += 1
                    continue
                grp = [active[i]]
                while i + 1 < len(active) and active[i + 1][2] == net:
                    i += 1
                    grp.append(active[i])
                i += 1
                ends = []
                for t, n_, _ in grp:
                    e = (r2(t[0] + out[0] * L), r2(t[1] + out[1] * L))
                    sh.segs.append((t, e))
                    ends.append(e)
                if len(ends) > 1:
                    sh.segs.append((ends[0], ends[-1]))
                # where to put the symbol: the end towards the symbol's natural direction if free
                if d in ("left", "right"):
                    want = "down" if net == "GND" else "up"
                    anchor = ends[-1] if want == "down" else ends[0]
                    sgn = 1 if want == "down" else -1
                    tip_a = grp[-1][0] if want == "down" else grp[0][0]
                    nxt = [t for t in occupied.get(out, ()) if 0 < sgn * (t[1] - tip_a[1]) < 6.4]
                    if not nxt:
                        e2 = (anchor[0], r2(anchor[1] + sgn * 2.54))
                        sh.segs.append((anchor, e2))
                        sh.powers.append((net, *e2, want))
                    else:
                        sh.powers.append((net, *anchor, d))
                else:
                    sh.powers.append((net, *ends[0], d))


# ============================================================================ connectivity check
def split_segments(segs, extra_pts):
    pts = set()
    for a, b in segs:
        pts.add(a); pts.add(b)
    pts |= set(extra_pts)
    out = []
    for a, b in segs:
        cut = [a, b]
        for p in pts:
            if p in (a, b):
                continue
            if a[0] == b[0] == p[0] and min(a[1], b[1]) < p[1] < max(a[1], b[1]):
                cut.append(p)
            elif a[1] == b[1] == p[1] and min(a[0], b[0]) < p[0] < max(a[0], b[0]):
                cut.append(p)
        cut.sort(key=lambda q: (q[0], q[1]))
        out += [(u, v) for u, v in zip(cut[:-1], cut[1:]) if u != v]
    return out


def on_seg(p, a, b):
    if a[0] == b[0] == p[0]:
        return min(a[1], b[1]) <= p[1] <= max(a[1], b[1])
    if a[1] == b[1] == p[1]:
        return min(a[0], b[0]) <= p[0] <= max(a[0], b[0])
    return False


def connectivity(sh):
    """Union-find over wire points; returns (segs, junctions). Asserts that every group
    holds exactly one netlist net and adds a label to any named net that has none."""
    pin_pts = {}
    for ref, (p, *_r) in sh.parts.items():
        for q in pins_of(LSYM[p.symbol]):
            tip, _ = sh.pin(ref, q["num"])
            pin_pts.setdefault(tip, set()).add(p.pins.get(q["num"], "") or f"NC:{ref}.{q['num']}")
    pw_pts = {(x, y): net for net, x, y, d in sh.powers}
    fl_pts = {(x, y): net for net, x, y in sh.flags}
    segs = split_segments(sh.segs, list(pin_pts) + list(pw_pts) + list(fl_pts))
    parent = {}

    def f(x):
        parent.setdefault(x, x)
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x
    for a, b in segs:
        parent[f(a)] = f(b)
    nets = {}
    for pmap in (pin_pts, pw_pts, fl_pts):
        for pt_, n in pmap.items():
            for net in (n if isinstance(n, set) else {n}):
                nets.setdefault(f(pt_), set()).add(net)
    labelled = {}
    for net, x, y, ang in sh.labels:
        hit = [a for a, b in segs if on_seg((x, y), a, b)] or ([(x, y)] if (x, y) in pin_pts else [])
        assert hit, (sh.name, "label off wire", net, x, y)
        g = f(hit[0])
        nets.setdefault(g, set()).add(net)
        labelled[g] = True
    for g, ns in nets.items():
        real = {n for n in ns if not n.startswith("NC:")}
        assert len(real) <= 1, (sh.name, "short between nets", sorted(ns))
        assert not (real and len(ns) > len(real)), (sh.name, "no-connect pin wired", sorted(ns))
    # name wire-only nets with a label on their longest horizontal segment
    groups = {}
    for a, b in segs:
        groups.setdefault(f(a), []).append((a, b))
    for g, lst in groups.items():
        ns = {n for n in nets.get(g, set()) if not n.startswith("NC:")}
        if not ns or labelled.get(g) or (ns & set(POWER)):
            continue
        net = ns.pop()
        hz = [s for s in lst if s[0][1] == s[1][1]] or lst
        a, b = max(hz, key=lambda s: abs(s[0][0] - s[1][0]) + abs(s[0][1] - s[1][1]))
        x = min(a[0], b[0]) + 1.27 if a[1] == b[1] else a[0]
        y = a[1] if a[1] == b[1] else min(a[1], b[1]) + 1.27
        sh.labels.append((net, r2(x), r2(y), 0))
    # junctions: 3+ connections at one point
    count = {}
    for a, b in segs:
        count[a] = count.get(a, 0) + 1
        count[b] = count.get(b, 0) + 1
    for pt_ in list(pin_pts) + list(pw_pts) + list(fl_pts):
        if pt_ in count:
            count[pt_] += 1
    junc = [p_ for p_, c in count.items() if c >= 3]
    return segs, junc


# ============================================================================ page layouts
def page_power():
    sh = Sheet("Power", "USB-C input and supplies")
    sh.place("J1", 50.8, 101.6, mirror=True, fields=((-11.43, -19.05), (-11.43, -16.51)))
    sh.W("J1.A1B12", (59.69, 87.63), (59.69, 115.57), "J1.B1A12")
    sh.pwr("GND", (59.69, 115.57), "down")
    sh.W("J1.A4B9", (62.23, 90.17), (62.23, 113.03), "J1.B4A9")
    sh.W((62.23, 90.17), (62.23, 72.39), (170.18, 72.39), (170.18, 86.36))
    sh.pwr("VBUS", (62.23, 72.39), "up")
    sh.stub["J1"] = 7.62
    sh.place("U1", 101.6, 101.6, stub=5.08)
    sh.W("J1.B7", (72.39, 97.79), (72.39, 111.76), (82.55, 111.76), (82.55, 109.22), "U1.3")
    sh.W("J1.A7", (72.39, 102.87))
    sh.W("J1.A6", (74.93, 100.33), (74.93, 93.98), "U1.1")
    sh.W("J1.B6", (74.93, 105.41), (74.93, 100.33))
    sh.lab("USB_DP", (77.47, 93.98), 0)
    sh.lab("USB_DN", (73.66, 111.76), 0)
    sh.place("R1", 40.64, 144.78)
    sh.place("R2", 55.88, 144.78)
    sh.text("CC1/CC2 5.1 k pull-downs: USB-C sink, default 5 V", 30.48, 158.75)
    sh.frame(25.4, 60.96, 134.62, 165.1, "USB-C, ESD")
    # 3V1 main regulator
    sh.place("C1", 165.1, 80.01)
    sh.W((165.1, 72.39), "C1.1")
    sh.place("U2", 190.5, 87.63)
    sh.W((170.18, 86.36), "U2.3")
    sh.W("U2.4", (205.74, 83.82), (205.74, 86.36))
    sh.W("U2.2", (205.74, 86.36), (254.0, 86.36))
    sh.place("R3", 213.36, 92.71)
    sh.place("R4", 213.36, 104.14)
    sh.W((213.36, 86.36), "R3.1")
    sh.W("R3.2", (213.36, 99.06), "R4.1")
    sh.W("U2.1", (190.5, 99.06), (213.36, 99.06))
    for ref, x in (("C2", 228.6), ("C3", 238.76), ("C4", 248.92)):
        sh.place(ref, x, 92.71)
        sh.W((x, 86.36), f"{ref}.1")
    sh.pwr("+3V1", (254.0, 86.36), "up")
    sh.place("TP2", 243.84, 86.36)
    sh.done.add(("TP2", "1"))
    sh.place("TP1", 100.33, 72.39)
    sh.done.add(("TP1", "1"))
    sh.flags.append(("VBUS", 85.09, 72.39))
    sh.flags.append(("+3V1", 220.98, 86.36))
    sh.text("+3V1 = 1.25 V x (1 + R4/R3) = 3.14 V: keeps the ESP32 outputs below the nRF52833 VDD + 0.3 V limit",
            152.4, 116.84)
    sh.frame(152.4, 60.96, 266.7, 121.92, "Main rail +3V1 (ESP32, LED)")
    # RF regulator
    sh.place("U3", 190.5, 152.4)
    sh.W("U3.3", (177.8, 154.94), (177.8, 165.1), (167.64, 165.1))
    sh.lab("NRF_PWR_EN", (167.64, 165.1), 180)
    sh.pwr("VBUS", (160.02, 149.86), "up")
    sh.place("C5", 165.1, 153.67)
    sh.W((160.02, 149.86), (165.1, 149.86), "U3.1")
    sh.done.add(("C5", "1"))
    sh.place("C6", 213.36, 153.67)
    sh.W("U3.5", (213.36, 149.86), (254.0, 149.86))
    sh.done.add(("C6", "1"))
    sh.pwr("+3V0_RF", (254.0, 149.86), "up")
    sh.place("TP3", 233.68, 149.86)
    sh.done.add(("TP3", "1"))
    sh.flags.append(("+3V0_RF", 223.52, 149.86))
    sh.text("Separate LDO for the nRF52833 and the antenna switches: ESP32 WiFi bursts stay off this rail.",
            152.4, 172.72)
    sh.text("CE = NRF_PWR_EN (ESP32 IO7, 10 k pull-up): pulling it low power-cycles the radio = nRF reset.",
            152.4, 176.53)
    sh.frame(152.4, 134.62, 266.7, 182.88, "RF rail +3V0_RF (nRF52833, switches)")
    # ground test points + GND flag
    sh.place("TP4", 292.1, 86.36)
    sh.place("TP5", 304.8, 86.36)
    sh.pwr("GND", (322.58, 86.36), "down")
    sh.flags.append(("GND", 322.58, 86.36))
    sh.frame(284.48, 60.96, 335.28, 101.6, "Ground test points")
    return sh


def page_esp():
    sh = Sheet("ESP32", "ESP32-C3 WiFi backhaul", offset=(0.0, -40.64))
    sh.place("U4", 228.6, 139.7, stub=5.08)
    # 3V3 pin -> decoupling above the module
    sh.W("U4.3", (205.74, 114.3), (205.74, 88.9), (182.88, 88.9))
    sh.pwr("+3V1", (182.88, 88.9), "up")
    for ref, x in (("C7", 190.5), ("C8", 198.12)):
        sh.place(ref, x, 92.71)
        sh.W((x, 88.9), f"{ref}.1")
    sh.frame(177.8, 78.74, 213.36, 101.6, "Module decoupling")
    # reset (EN) and boot (IO9) circuits: pull-up, button to GND, test point (+ RC on EN)
    for sw, rpu, cap, tp, net, y, title in (("SW2", "R5", "C9", "TP18", "ESP_EN", 127.0, "EN: RC power-on reset + RESET button"),
                                           ("SW1", "R8", None, "TP19", "ESP_BOOT", 172.72, "IO9 strapping: BOOT button (hold at reset = ROM download)")):
        sh.place(sw, 106.68, y + 6.35, fields=((10.16, 5.08), (10.16, 7.62)))
        sh.place(rpu, 119.38, y - 7.62)
        sh.W(f"{sw}.1", (99.06, y + 3.81), (99.06, y), (147.32, y))
        sh.W(f"{sw}.2", (114.3, y + 3.81), (114.3, y))
        sh.W(f"{rpu}.2", (119.38, y))
        if cap:
            sh.place(cap, 129.54, y + 3.81)
            sh.W(f"{cap}.1", (129.54, y))
        sh.place(tp, 139.7, y)
        sh.done.add((tp, "1"))
        sh.lab(net, (147.32, y), 0)
        sh.W(f"{sw}.3", (99.06, y + 11.43), (99.06, y + 13.97), (114.3, y + 13.97), (114.3, y + 11.43), f"{sw}.4")
        sh.pwr("GND", (106.68, y + 13.97), "down")
        sh.frame(91.44, y - 17.78, 154.94, y + 20.32, title)
    # status LED on IO2 (strapping pin, pulled high)
    y = 223.52
    sh.place("D1", 106.68, y)
    sh.place("R9", 121.92, y, rot=270)
    sh.W((88.9, y), "D1.1")
    sh.W("D1.2", "R9.2")
    sh.W("R9.1", (130.81, y))
    sh.pwr("+3V1", (130.81, y), "up")
    sh.place("R6", 96.52, 215.9)
    sh.W("R6.2", (96.52, y))
    sh.lab("ESP_LED_N", (88.9, y), 180)
    sh.frame(76.2, 203.2, 154.94, 233.68, "IO2 strapping: status LED (active low)")
    # IO8 strapping pull-up, NRF_PWR_EN pull-up
    sh.place("R7", 50.8, 119.38)
    sh.place("R12", 50.8, 165.1)
    sh.W("R12.2", (50.8, 172.72), (66.04, 172.72))
    sh.place("TP20", 58.42, 172.72)
    sh.done.add(("TP20", "1"))
    sh.lab("NRF_PWR_EN", (66.04, 172.72), 0)
    sh.text("RF rail on by default; ESP32 IO7 low = nRF52833 off", 35.56, 182.88)
    sh.frame(30.48, 109.22, 88.9, 187.96, "Pull-ups")
    # UART0 test points
    sh.place("TP8", 289.56, 210.82)
    sh.place("TP9", 314.96, 210.82)
    sh.frame(276.86, 200.66, 340.36, 223.52, "UART0 boot log (115200 8N1)")
    sh.text("USB D+/D- (IO19/IO18): native USB-Serial-JTAG on the USB-C connector, used for flashing and console",
            182.88, 246.38)
    return sh


def page_radio():
    sh = Sheet("Radio", "nRF52833 AoA radio")
    X, Y = 228.6, 142.24
    sh.place("U5", X, Y, stub=5.08)
    # pin 10 (VBUS, USB unused) to GND
    sh.W("U5.10", (233.68, 66.04), (236.22, 66.04))
    sh.pwr("GND", (236.22, 66.04), "down")
    # crystal
    sh.place("Y1", 172.72, 144.78, rot=270, fields=((-19.05, 6.35), (-19.05, 8.89)))
    sh.W("U5.28", (190.5, 137.16), (190.5, 132.08), (152.4, 132.08))
    sh.W((170.18, 132.08), "Y1.1")
    sh.W("Y1.4", (180.34, 137.16))
    sh.pwr("GND", (180.34, 137.16), "down")
    sh.place("C18", 152.4, 135.89)
    sh.done.add(("C18", "1"))
    sh.W("U5.29", (175.26, 147.32), "Y1.3")
    sh.place("C19", 175.26, 160.02)
    sh.W("Y1.3", "C19.1")
    sh.frame(144.78, 128.27, 195.58, 172.72, "32 MHz HFXO, CL 8 pF")
    # RF match: ANT -> C20 shunt -> L1 -> C21 shunt -> L2 -> RF_50 -> R16 (switch tree) / R17 (U.FL, DNP)
    y = 96.52
    sh.place("C20", 187.96, 100.33)
    sh.place("L1", 176.53, y, rot=270)
    sh.place("C21", 165.1, 100.33)
    sh.place("L2", 153.67, y, rot=270)
    sh.place("R16", 130.81, y, rot=270)
    sh.place("R17", 142.24, 104.14)
    sh.place("J2", 147.32, 113.03)
    sh.W("U5.24", (187.96, y), "L1.1")
    sh.W((187.96, y), "C20.1")
    sh.W("L1.2", (165.1, y), "L2.1")
    sh.W((165.1, y), "C21.1")
    sh.W("L2.2", (142.24, y), "R16.1")
    sh.W((142.24, y), "R17.1")
    sh.W("R17.2", "J2.1")
    sh.text("pi match: Nordic reference values on 0402 (reference uses 0201), tune on the bench", 119.38, 92.71)
    sh.text("R16 fitted: to the switch tree", 154.94, 110.49)
    sh.text("R17 (DNP) + J2: U.FL for conducted tests", 154.94, 114.3)
    sh.frame(116.84, 88.9, 198.12, 123.19, "RF matching and output select")
    # decoupling (Nordic reference configuration 6)
    xs = [40.64, 55.88, 71.12, 86.36]
    for ref, x in zip(("C11", "C12", "C15", "C16"), xs):
        sh.place(ref, x, 63.5)
        sh.W((x, 55.88), f"{ref}.1")
    sh.W((xs[0], 55.88), (xs[-1], 55.88))
    sh.pwr("+3V0_RF", (xs[0], 55.88), "up")
    sh.text("one per VDD pin on the board: 8/9, 18, 30, 40", 35.56, 77.47)
    for ref, x in zip(("C10", "C14", "C13", "C17"), (106.68, 124.46, 142.24, 160.02)):
        sh.place(ref, x, 63.5)

    sh.frame(30.48, 45.72, 182.88, 81.28, "Decoupling (Nordic reference configuration 6: VDD = VDDH = 3.0 V, DC/DC off)")
    # test points
    for ref, x in zip(("TP14", "TP15", "TP16", "TP6", "TP7", "TP17"),
                      (50.8, 71.12, 91.44, 50.8, 71.12, 91.44)):
        sh.place(ref, x, 185.42 if ref in ("TP14", "TP15", "TP16") else 210.82)
    sh.frame(35.56, 172.72, 116.84, 223.52, "Test points: SWD, reset, UART, boot")
    for k, line in enumerate(["UART to ESP32: 1 Mbaud 8N1, CTS only.",
                              "P0.01 low at power-up = MCUboot serial recovery.",
                              "No 32 kHz crystal: P0.00/P0.01 used as GPIO (LFRC clock).",
                              "",
                              "DFE antenna-switch GPIOs:",
                              "DFEGPIO[0..3] = P0.17 (VC1), P0.15 (VC2),",
                              "                P1.09 (LEAF_A), P0.11 (LEAF_B)"]):
        sh.text(line, 309.88, 104.14 + 4.45 * k)
    return sh


def page_switch():
    sh = Sheet("Switch", "Antenna switch tree", offset=(0.0, -20.32))
    sh.place("U6", 101.6, 139.7, stub=5.08)
    sh.place("C22", 81.28, 133.35, rot=90, stub=2.54)
    sh.W("C22.2", "U6.2")
    sh.place("C23", 137.16, 165.1)
    sh.place("C24", 149.86, 165.1)
    sh.text("SKY13575 root SP4T (absorptive, 0.5 us max)", 50.8, 111.76, 1.5, True)
    sh.text("RF1 = LR, RF2 = LL, RF3 = UL, RF4 = UR", 50.8, 115.57)
    sh.frame(45.72, 104.14, 152.4, 177.8, "")
    caps = {}
    for p in NL.PARTS:
        if p.symbol == "Device:C" and p.block == "RF switch":
            caps[p.pins["2"]] = p.ref
    for k, (ref, leaf, e1, e2) in enumerate(NL.LEAVES):
        bx, by = 193.04 + 60.96 * k, 119.38
        cin = caps[f"LEAFIN_{leaf}"]
        sh.place(ref, bx, by, rot=90, fields=((6.35, -2.54), (6.35, 0.0)))
        sh.place(cin, bx, by - 27.94)
        sh.W(f"{cin}.2", f"{ref}.5")
        sh.W(f"{ref}.6", (bx - 2.54, by - 20.32), (bx - 7.62, by - 20.32))
        sh.lab("SW_LEAF_A", (bx - 7.62, by - 20.32), 180)
        sh.W(f"{ref}.4", (bx + 2.54, by - 20.32), (bx + 7.62, by - 20.32))
        sh.lab("SW_LEAF_B", (bx + 7.62, by - 20.32), 0)
        c1, c2 = caps[f"ANT_{e1}"], caps[f"ANT_{e2}"]
        sh.place(c1, bx - 17.78, by + 26.67)
        sh.place(c2, bx + 17.78, by + 26.67)
        sh.W(f"{ref}.1", (bx - 2.54, by + 20.32), (bx - 17.78, by + 20.32), f"{c1}.1")
        sh.W(f"{ref}.3", (bx + 2.54, by + 20.32), (bx + 17.78, by + 20.32), f"{c2}.1")
        sh.text(f"{leaf} leaf", bx - 25.4, by - 41.91, 1.5, True)
        sh.text(f"OUTPUT1 = {e1}, OUTPUT2 = {e2}", bx - 25.4, by - 38.1)
        sh.frame(bx - 27.94, by - 45.72, bx + 27.94, by + 43.18, "")
    for ref, x in zip(("TP10", "TP11", "TP12", "TP13"), (50.8, 66.04, 81.28, 96.52)):
        sh.place(ref, x, 210.82)
    sh.frame(43.18, 198.12, 116.84, 223.52, "Test points: switch controls")
    tt = NL.switch_truth_table()
    sh.text("Truth table: VC1 VC2 LEAF_A LEAF_B -> element (DFE pattern = VC1 + 2 VC2 + 4 LEAF_A + 8 LEAF_B)",
            167.64, 198.12, 1.27, True)
    for i, (e, v) in enumerate(tt.items()):
        sh.text(f"{e}: {v[0]} {v[1]} {v[2]} {v[3]}  (pattern {v[0] + 2 * v[1] + 4 * v[2] + 8 * v[3]})",
                167.64 + 50.8 * (i % 4), 204.47 + 4.45 * (i // 4))
    return sh


def page_antennas():
    sh = Sheet("Antennas", "Patch array and mechanical", paper="A4")
    grid = {"NW": (0, 0), "N": (1, 0), "NE": (2, 0), "W": (0, 1), "E": (2, 1), "SW": (0, 2), "S": (1, 2), "SE": (2, 2)}
    for i, e in enumerate(NL.ELEMENTS, 1):
        gx, gy = grid[e]
        cx, cy = 53.34 + 76.2 * gx, 38.1 + 43.18 * gy
        sh.place(f"AE{i}", cx, cy, fields=((2.54, -1.27), (2.54, 1.27)))
        sh.place(f"NT{i}", cx + 7.62, cy + 10.16, fields=((-15.24, 3.81), (-15.24, 6.35)))
        sh.W(f"AE{i}.1", (cx, cy + 10.16), f"NT{i}.1")
        sh.W((cx, cy + 10.16), (cx - 7.62, cy + 10.16))
        sh.lab(f"ANT_{e}", (cx - 7.62, cy + 10.16), 180)
        sh.pwr("GND", f"NT{i}.2", "down")
    sh.text("Patch array as seen from the patch side", 106.68, 78.74, 1.5, True)
    sh.text("3 x 3 grid, 61.4 mm pitch, centre empty", 106.68, 83.82)
    sh.text("AE = inset-fed patch (copper, sim/geom.py)", 106.68, 88.9)
    sh.text("NT = shorted end of its matching stub (net tie)", 106.68, 93.98)
    for i, x in enumerate((38.1, 55.88, 73.66, 91.44), 1):
        sh.place(f"H{i}", x, 177.8)
    for i, x in enumerate((116.84, 132.08, 147.32), 1):
        sh.place(f"FID{i}", x, 177.8)
    sh.frame(27.94, 165.1, 160.02, 190.5, "Mechanical: M3 holes (case bosses), fiducials")
    return sh


PAGES = [page_power, page_esp, page_radio, page_switch, page_antennas]


# ============================================================================ net names
def sheet_nets(sheets):
    use = {}
    for sh in sheets:
        for ref, (p, *_r) in sh.parts.items():
            for n in p.pins.values():
                if n:
                    use.setdefault(n, set()).add(sh.name)
    return use


def sch_net_name(net, use):
    """Net name as KiCad derives it from this schematic (global for power and
    multi-page nets, '/<page>/NAME' for nets labelled on one page only)."""
    if net in POWER or len(use.get(net, ())) > 1:
        return net
    return f"/{next(iter(use[net]))}/{net}"


def net_names():
    load_symbols()
    sheets = [f() for f in PAGES]
    use = sheet_nets(sheets)
    return {n: sch_net_name(n, use) for n in use}


# ============================================================================ emission
class Emitter:
    def __init__(self, root_uuid):
        self.root = root_uuid
        self.npwr = 0

    def symbol(self, sh, path, lib_id, ref, value, X, Y, rot, mirror, part=None, hide_ref=False):
        fa = (-rot) % 360                             # field text angle is relative to the symbol
        sym = LSYM[lib_id]
        node = ["symbol", ["lib_id", Q(lib_id)], ["at", r2(X), r2(Y), rot]]
        if mirror:
            node.append(["mirror", "y"])
        p = part
        node += [["unit", 1], ["exclude_from_sim", "no"],
                 ["in_bom", "yes" if (p is None or p.in_bom) else "no"],
                 ["on_board", "yes" if p is not None else "no"],
                 ["dnp", "yes" if (p is not None and p.dnp) else "no"], ["uuid", uid("sym", sh.name, ref)]]
        x0, x1, y0, y1 = bbox(sym)
        cs = [xform(a, b, rot, mirror) for a in (x0, x1) for b in (y0, y1)]
        bx0, bx1 = X + min(c[0] for c in cs), X + max(c[0] for c in cs)
        by0, by1 = Y + min(c[1] for c in cs), Y + max(c[1] for c in cs)
        if p is None:                                  # power symbol / flag
            node.append(prop_j("Reference", ref, X, Y, hide=True))
            vy = by1 + 1.9 if (by1 - Y) > (Y - by0) else by0 - 0.6
            vx = X
            if rot in (90, 270):                       # sideways: the symbol speaks for itself
                node.append(prop_j("Value", value, X, Y, hide=True, angle=fa))
            else:
                node.append(prop_j("Value", value, vx, vy, angle=fa))
        elif ref in sh.fields:
            (rx, ry), (vx, vy) = sh.fields[ref]
            node.append(prop_j("Reference", ref, X + rx, Y + ry, ["left"], angle=fa))
            node.append(prop_j("Value", value, X + vx, Y + vy, ["left"], angle=fa))
        elif p.symbol == "Connector:TestPoint":
            node.append(prop_j("Reference", ref, X - 1.27, Y - 2.54, ["right"]))
            node.append(prop_j("Value", value, X, Y, hide=True))
        elif small(p) and (bx1 - bx0) < (by1 - by0) + 0.01 and len(pins_of(sym)) <= 2:
            node.append(prop_j("Reference", ref, bx1 + 0.8, Y - 1.27, ["left"]))
            node.append(prop_j("Value", value, bx1 + 0.8, Y + 1.27, ["left"]))
        elif small(p) and len(pins_of(sym)) <= 2:
            node.append(prop_j("Reference", ref, X, by0 - 1.0, angle=fa))
            node.append(prop_j("Value", value, X, by1 + 2.2, angle=fa))
        else:
            node.append(prop_j("Reference", ref, bx0, by0 - 1.27, ["left"]))
            node.append(prop_j("Value", value, bx0, by1 + 2.54, ["left"]))
        node.append(prop_j("Footprint", p.footprint if p else "", X, Y, hide=True))
        node.append(prop_j("Datasheet", "", X, Y, hide=True))
        node.append(prop_j("Description", "", X, Y, hide=True))
        if p is not None:
            if p.lcsc:
                node.append(prop_j("LCSC", p.lcsc, X, Y, hide=True))
            if p.note:
                node.append(prop_j("Note", p.note, X, Y, hide=True))
        for q in pins_of(sym):
            node.append(["pin", Q(q["num"]), ["uuid", uid("pin", sh.name, ref, q["num"])]])
        node.append(["instances", ["project", Q("aoa"), ["path", Q(path), ["reference", Q(ref)], ["unit", 1]]]])
        return node

    def sheet(self, sh, sheet_uuid, use):
        path = f"/{self.root}/{sheet_uuid}"
        items = []
        lib_ids = set()
        terminate(sh)
        segs, junc = connectivity(sh)
        ox, oy = sh.offset
        if ox or oy:                                  # move the whole drawing on the sheet
            mv = lambda p_: (r2(p_[0] + ox), r2(p_[1] + oy))
            segs = [(mv(a), mv(b)) for a, b in segs]
            junc = [mv(p_) for p_ in junc]
            sh.ncs = [mv(p_) for p_ in sh.ncs]
            sh.labels = [(n, *mv((x, y)), a) for n, x, y, a in sh.labels]
            sh.powers = [(n, *mv((x, y)), d) for n, x, y, d in sh.powers]
            sh.flags = [(n, *mv((x, y))) for n, x, y in sh.flags]
            sh.texts = [(t, *mv((x, y)), sz, b) for t, x, y, sz, b in sh.texts]
            sh.boxes = [(*mv((x0, y0)), *mv((x1, y1)), t) for x0, y0, x1, y1, t in sh.boxes]
            sh.parts = {r: (p_, *mv((X, Y)), rot, mir) for r, (p_, X, Y, rot, mir) in sh.parts.items()}
        for ref, (p, X, Y, rot, mir) in sorted(sh.parts.items()):
            lib_ids.add(p.symbol)
            items.append(self.symbol(sh, path, p.symbol, ref, p.value, X, Y, rot, mir, part=p))
        for net, x, y, d in sh.powers:
            lid, nat = POWER[net]
            lib_ids.add(lid)
            rot = (GND_ROT if net == "GND" else SUP_ROT)[d]
            self.npwr += 1
            items.append(self.symbol(sh, path, lid, f"#PWR{self.npwr:03d}", net, x, y, rot, False))
        for i, (net, x, y) in enumerate(sh.flags):
            lib_ids.add("power:PWR_FLAG")
            self.npwr += 1
            items.append(self.symbol(sh, path, "power:PWR_FLAG", f"#FLG{self.npwr:03d}", "PWR_FLAG", x, y, 0, False))
        for a, b in segs:
            items.append(["wire", ["pts", ["xy", *a], ["xy", *b]], ["stroke", ["width", 0], ["type", "default"]],
                          ["uuid", uid("w", sh.name, a, b)]])
        for p_ in junc:
            items.append(["junction", ["at", *p_], ["diameter", 0], ["color", 0, 0, 0, 0], ["uuid", uid("j", sh.name, p_)]])
        for p_ in sh.ncs:
            items.append(["no_connect", ["at", *p_], ["uuid", uid("nc", sh.name, p_)]])
        for net, x, y, ang in sh.labels:
            just = ["left", "bottom"] if ang in (0, 90) else ["right", "bottom"]
            u = uid("l", sh.name, net, x, y)
            if net in POWER:
                raise AssertionError(("power net labelled", net))
            if len(use.get(net, ())) > 1:
                gj = ["left"] if ang in (0, 90) else ["right"]
                items.append(["global_label", Q(net), ["shape", "passive"], ["at", x, y, ang], ["fields_autoplaced", "yes"],
                              ["effects", ["font", ["size", 1.27, 1.27]], ["justify"] + gj], ["uuid", u],
                              ["property", Q("Intersheetrefs"), Q("${INTERSHEET_REFS}"), ["at", x, y, ang],
                               ["effects", ["font", ["size", 1.27, 1.27]], ["justify"] + gj, ["hide", "yes"]]]])
            else:
                items.append(["label", Q(net), ["at", x, y, ang], ["fields_autoplaced", "yes"],
                              ["effects", ["font", ["size", 1.27, 1.27]], ["justify"] + just], ["uuid", u]])
        for s, x, y, size, bold in sh.texts:
            font = ["font", ["size", size, size]] + ([["bold", "yes"]] if bold else [])
            items.append(["text", Q(s), ["exclude_from_sim", "no"], ["at", x, y, 0],
                          ["effects", font, ["justify", "left", "bottom"]], ["uuid", uid("t", sh.name, s, x, y)]])
        for x0, y0, x1, y1, title in sh.boxes:
            items.append(["rectangle", ["start", x0, y0], ["end", x1, y1],
                          ["stroke", ["width", 0], ["type", "dash"], ["color", 132, 132, 132, 1]],
                          ["fill", ["type", "none"]], ["uuid", uid("box", sh.name, x0, y0)]])
            if title:
                items.append(["text", Q(title), ["exclude_from_sim", "no"], ["at", x0, y0 - 1.27, 0],
                              ["effects", ["font", ["size", 1.8, 1.8], ["bold", "yes"]], ["justify", "left", "bottom"]],
                              ["uuid", uid("bt", sh.name, x0, y0)]])
        return ["kicad_sch", ["version", 20250114], ["generator", Q("eeschema")], ["generator_version", Q("9.0")],
                ["uuid", uid("file", sh.name)], ["paper", Q(sh.paper)],
                title_block(sh.title),
                ["lib_symbols"] + [LSYM[k] for k in sorted(lib_ids)]] + items + [["embedded_fonts", "no"]]


def title_block(title):
    return ["title_block", ["title", Q(f"BLE AoA locator - {title}")], ["date", Q(date.today().isoformat())],
            ["rev", Q("v1")],
            ["comment", 1, Q("Generated by hw/gen_sch.py from hw/netlist.py - edit the netlist and layout script")]]


def root_page(root_uuid, sheets, sheet_uuids, use):
    items = []
    boxes = {"Power": (30.48, 50.8), "ESP32": (30.48, 101.6), "Radio": (121.92, 50.8),
             "Switch": (213.36, 50.8), "Antennas": (213.36, 101.6)}
    blurbs = {
        "Power": ["USB-C 5 V sink, ESD", "+3V1 AMS1117-ADJ (3.14 V)", "+3V0_RF ME6211 from VBUS"],
        "ESP32": ["ESP32-C3-MINI-1 WiFi", "USB-Serial-JTAG on USB-C", "boot/reset, LED, UART0 TPs"],
        "Radio": ["nRF52833 AoA receiver", "32 MHz HFXO, pi match", "UART + boot to ESP32"],
        "Switch": ["SKY13575 SP4T root", "4 x SKY13351 SPDT leaves", "DC blocks, control TPs"],
        "Antennas": ["8 inset-fed patches", "3 x 3 grid, centre empty", "holes, fiducials"],
    }
    for page, sh in enumerate(sheets, 2):
        x, y = boxes[sh.name]
        su = sheet_uuids[sh.name]
        items.append(["sheet", ["at", x, y], ["size", 66.04, 30.48], ["exclude_from_sim", "no"], ["in_bom", "yes"],
                      ["on_board", "yes"], ["dnp", "no"], ["fields_autoplaced", "yes"],
                      ["stroke", ["width", 0.1524], ["type", "solid"]], ["fill", ["color", 0, 0, 0, 0.0]],
                      ["uuid", su],
                      ["property", Q("Sheetname"), Q(sh.name), ["at", x, y - 0.7, 0],
                       ["effects", ["font", ["size", 2.5, 2.5], ["bold", "yes"]], ["justify", "left", "bottom"]]],
                      ["property", Q("Sheetfile"), Q(f"aoa-{sh.name.lower()}.kicad_sch"), ["at", x, y + 31.1, 0],
                       ["effects", ["font", ["size", 1.27, 1.27]], ["justify", "left", "top"]]],
                      ["instances", ["project", Q("aoa"), ["path", Q(f"/{root_uuid}"), ["page", Q(str(page))]]]]])
        for k, line in enumerate(blurbs[sh.name]):
            items.append(["text", Q(line), ["exclude_from_sim", "no"], ["at", x + 2.54, y + 7.62 + 5.08 * k, 0],
                          ["effects", ["font", ["size", 1.5, 1.5]], ["justify", "left", "bottom"]],
                          ["uuid", uid("rt", sh.name, k)]])
    notes = [
        "Pages connect through power symbols (GND, VBUS, +3V1, +3V0_RF) and global labels:",
        "  Power <-> ESP32: USB_DP, USB_DN, NRF_PWR_EN",
        "  ESP32 <-> Radio: NRF_TXD, NRF_RXD, NRF_CTS, NRF_BOOT",
        "  Radio <-> Switch: RF_SW, SW_VC1, SW_VC2, SW_LEAF_A, SW_LEAF_B",
        "  Switch <-> Antennas: ANT_NW ... ANT_W",
        "Pin map, UART settings and switch truth table: docs/pinout.md. Bring-up: docs/bringup.md.",
    ]
    for k, line in enumerate(notes):
        items.append(["text", Q(line), ["exclude_from_sim", "no"], ["at", 30.48, 152.4 + 5.08 * k, 0],
                      ["effects", ["font", ["size", 1.5, 1.5]], ["justify", "left", "bottom"]], ["uuid", uid("rn", k)]])
    return ["kicad_sch", ["version", 20250114], ["generator", Q("eeschema")], ["generator_version", Q("9.0")],
            ["uuid", root_uuid], ["paper", Q("A4")], title_block("overview"), ["lib_symbols"]] + items + \
           [["sheet_instances", ["path", Q("/"), ["page", Q("1")]]], ["embedded_fonts", "no"]]


def load_symbols():
    for p in NL.PARTS:
        LSYM.setdefault(p.symbol, lib_symbol(p.symbol))
    for lid, _ in POWER.values():
        LSYM.setdefault(lid, lib_symbol(lid))
    LSYM.setdefault("power:PWR_FLAG", lib_symbol("power:PWR_FLAG"))


def build():
    load_symbols()
    sheets = [f() for f in PAGES]
    placed = [r for sh in sheets for r in sh.parts]
    missing = {p.ref for p in NL.PARTS} - set(placed)
    dup = {r for r in placed if placed.count(r) > 1}
    assert not missing and not dup, (missing, dup)
    use = sheet_nets(sheets)
    GLOBAL_NETS.update(n for n, v in use.items() if len(v) > 1)
    root_uuid = Q(str(uid("root")))
    em = Emitter(root_uuid)
    sheet_uuids = {sh.name: uid("sheet", sh.name) for sh in sheets}
    files = {"aoa.kicad_sch": root_page(root_uuid, sheets, sheet_uuids, use)}
    for sh in sheets:
        files[f"aoa-{sh.name.lower()}.kicad_sch"] = em.sheet(sh, str(sheet_uuids[sh.name]), use)
    return files


if __name__ == "__main__":
    for fn, tree in build().items():
        open(os.path.join(HERE, fn), "w").write(dump(tree) + "\n")
        print("wrote", fn)
