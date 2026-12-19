"""Generate hw/aoa.kicad_sch from netlist.py.

Layout style: parts are grouped by functional block; every pin gets a short wire
and a net label (or a no-connect flag), so the drawing is generated without
manual wiring. Symbols are copied from the KiCad 9 stock libraries and from the
project library hw/lib/aoa_jlc.kicad_sym (LCSC/EasyEDA imports).
"""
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


def build():
    sch_uuid = uid("sch")
    lib_ids = sorted({p.symbol for p in NL.PARTS} | {"power:PWR_FLAG"})
    lsyms = {lid: lib_symbol(lid) for lid in lib_ids}
    items = []
    # ------------------------------------------------------------------ placement
    regions = {"Power": (20, 25, 300), "ESP32": (330, 25, 560), "nRF52833": (590, 25, 820),
               "RF switch": (20, 300, 560), "Antennas": (590, 300, 820), "Test": (590, 455, 820)}
    cursor = {b: [r[0], r[1] + 12, 0.0] for b, r in regions.items()}
    LABEL_ALLOW = 24.0
    placed = []
    for p in NL.PARTS:
        sym = lsyms[p.symbol]
        x0, x1, y0, y1 = bbox(sym)
        w = (x1 - x0) + 2 * LABEL_ALLOW + 6
        h = (y1 - y0) + 12
        bx, by, bxmax = regions[p.block]
        c = cursor[p.block]
        if c[0] + w > bxmax:
            c[0], c[1], c[2] = bx, c[1] + c[2], 0.0
        X = snap(c[0] + LABEL_ALLOW - x0 + 3)
        Y = snap(c[1] + y1 + 6)              # schematic y grows down; symbol y up
        c[0] += w
        c[2] = max(c[2], h)
        placed.append((p, X, Y))
    # block titles
    for b, (bx, by, bxmax) in regions.items():
        items.append(["text", Q(b), ["exclude_from_sim", "no"], ["at", bx, by, 0],
                      ["effects", ["font", ["size", 4, 4], ["bold", "yes"]], ["justify", "left", "bottom"]],
                      ["uuid", uid("title", b)]])
    # ------------------------------------------------------------------ symbols, wires, labels
    def emit_symbol(lib_id, ref, value, X, Y, fp, fields, pinmap, in_bom=True, dnp=False, on_board=True):
        sym = lsyms[lib_id]
        x0, x1, y0, y1 = bbox(sym)
        node = ["symbol", ["lib_id", Q(lib_id)], ["at", X, Y, 0], ["unit", 1],
                ["exclude_from_sim", "no"], ["in_bom", "yes" if in_bom else "no"],
                ["on_board", "yes" if on_board else "no"], ["dnp", "yes" if dnp else "no"],
                ["uuid", uid("sym", ref)],
                prop("Reference", ref, X + x1 + 1.27, Y - y1 - 1.27),
                prop("Value", value, X + x1 + 1.27, Y - y0 + 1.27),
                prop("Footprint", fp, X, Y, hide=True),
                prop("Datasheet", "", X, Y, hide=True),
                prop("Description", "", X, Y, hide=True)]
        for k, v in fields.items():
            node.append(prop(k, v, X, Y, hide=True))
        for pn in pins_of(sym):
            node.append(["pin", Q(pn["num"]), ["uuid", uid("pin", ref, pn["num"])]])
        node.append(["instances", ["project", Q("aoa"), ["path", Q("/" + sch_uuid),
                                                         ["reference", Q(ref)], ["unit", 1]]]])
        items.append(node)
        # wires + labels
        for pn in pins_of(sym):
            net = pinmap.get(pn["num"], "")          # pins the netlist does not list are no-connects
            px, py = X + pn["x"], Y - pn["y"]
            import math
            a = math.radians(pn["a"])
            dx, dy = -round(math.cos(a)), round(math.sin(a))    # outward, schematic coords
            if net is None:
                continue
            if net == "":
                items.append(["no_connect", ["at", px, py], ["uuid", uid("nc", ref, pn["num"])]])
                continue
            ex, ey = px + dx * GRID, py + dy * GRID
            items.append(["wire", ["pts", ["xy", px, py], ["xy", ex, ey]],
                          ["stroke", ["width", 0], ["type", "default"]], ["uuid", uid("w", ref, pn["num"])]])
            ang = {(-1, 0): 180, (1, 0): 0, (0, -1): 90, (0, 1): 270}[(dx, dy)]
            just = ["justify", "left", "bottom"] if ang in (0, 90) else ["justify", "right", "bottom"]
            # global labels: one flat netlist whose names match the PCB (no "/" sheet prefix)
            items.append(["global_label", Q(net), ["shape", "passive"], ["at", ex, ey, ang],
                          ["fields_autoplaced", "yes"],
                          ["effects", ["font", ["size", 1.27, 1.27]], just], ["uuid", uid("l", ref, pn["num"])],
                          ["property", Q("Intersheetrefs"), Q("${INTERSHEET_REFS}"), ["at", ex, ey, ang],
                           ["effects", ["font", ["size", 1.27, 1.27]], just, ["hide", "yes"]]]])

    for p, X, Y in placed:
        fields = {}
        if p.lcsc:
            fields["LCSC"] = p.lcsc
        if p.note:
            fields["Note"] = p.note
        emit_symbol(p.symbol, p.ref, p.value, X, Y, p.footprint, fields, p.pins,
                    in_bom=p.in_bom, dnp=p.dnp, on_board=True)
    # power flags (nets driven only through passive pins)
    for i, net in enumerate(["GND", "VBUS", "+3V1", "+3V0_RF"]):
        X, Y = snap(600 + 45 * i), snap(560)
        emit_symbol("power:PWR_FLAG", f"#FLG0{i + 1}", "PWR_FLAG", X, Y, "", {}, {"1": net},
                    in_bom=False, on_board=False)

    root = ["kicad_sch", ["version", 20250114], ["generator", Q("eeschema")], ["generator_version", Q("9.0")],
            ["uuid", sch_uuid], ["paper", Q("A1")],
            ["title_block", ["title", Q("BLE AoA locator - nRF52833 + 8-patch array + ESP32-C3")],
             ["date", Q(date.today().isoformat())], ["rev", Q("v1")],
             ["comment", 1, Q("Generated by hw/gen_sch.py from hw/netlist.py - edit the netlist, not this file")]],
            ["lib_symbols"] + [lsyms[k] for k in lib_ids]] + items + \
           [["sheet_instances", ["path", Q("/"), ["page", Q("1")]]], ["embedded_fonts", "no"]]
    return root


if __name__ == "__main__":
    out = os.path.join(HERE, "aoa.kicad_sch")
    open(out, "w").write(dump(build()) + "\n")
    print("wrote", out)
