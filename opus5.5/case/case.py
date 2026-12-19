"""PETG enclosure for the AoA locator (CadQuery), plus a fit check against the board STEP.

    /opt/openEMS/venv/bin/python case/case.py      # writes case/out/*.step, *.stl, fit_report.txt

Frame: the board frame of hw/fab/aoa.step (KiCad STEP export with the array centre as origin):
x, y in mm as in sim/geom.py; z = 0 at the board's bottom face (B.Cu ground plane), and the
patches and every component on the top face, pointing +z.

Ceiling mounting: the back shell (floor + walls) screws to the ceiling. The board hangs in it,
top face (patches, parts) pointing at the room, and the flat lid covers that face.

    z = -7.4 .. -5.0   shell floor (on the ceiling)
    z = -5.0 ..  0     standoff bosses with M3 heat-set inserts (board rests on them)
    z =  0   ..  1.6   board
    z =  1.6 ..  6.6   5.0 mm air gap  (sim/geom.py: lid_gap, top copper to inner lid face)
    z =  6.6 ..  8.6   2.0 mm lid      (sim/geom.py: lid_t; PETG eps_r 2.8 assumed in the sims)

Four M3 x 12 screws go through lid spacer tube -> board mounting hole -> heat-set insert. They
clamp lid, board and shell together. Everything prints without supports:
- shell: floor on the bed; the USB-C opening is a notch open to the wall top (no bridge)
- lid: outer face on the bed; spacer tubes grow upwards; the LED window is a recess from the
  inside, leaving 0.6 mm of PETG for the light to shine through
"""
import gzip
import os
import shutil
import sys
import tempfile

import cadquery as cq

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
OUT = os.path.join(HERE, "out")
sys.path.insert(0, os.path.join(ROOT, "sim"))
import geom  # noqa: E402

P = geom.Params()
BOARD_STEP = os.path.join(ROOT, "hw", "fab", "aoa.step.gz")

# --------------------------------------------------------------------------- board-derived geometry
BOARD_T = P.h                         # 1.6 mm
X0, X1, Y0, Y1 = -94.1, 94.1, -89.8, 89.8          # array part of the outline (hw/layout_plan.py)
TAB = (94.1, 10.0, 126.1, 56.0)                    # electronics tab
ESP_OVERHANG = (110.0, 22.0, 128.4, 39.8)          # ESP32-C3-MINI-1 body incl. antenna end past the tab
HOLES = [(-87.0, 83.0), (87.0, 83.0), (87.0, -83.0), (-87.0, -83.0)]   # H1..H4, M3
USB = (100.0, 56.0)                   # J1 mouth centre on the +y edge of the tab (receptacle axis +y)
USB_Z = BOARD_T + 1.6                 # receptacle centre height
BUTTONS = [(101.0, 36.4), (110.0, 37.0)]   # SW1 BOOT, SW2 RESET (top-actuated)
LED = (120.2, 41.4)                   # D1

# --------------------------------------------------------------------------- case parameters
CLR = 0.6            # board / module to inner wall
WALL = 2.4
FLOOR = 2.4
STANDOFF = 5.0       # board bottom above the floor's inner face
GAP = P.lid_gap      # 5.0 mm, as simulated
LID_T = P.lid_t      # 2.0 mm, as simulated
BOSS_D = 7.5
INSERT_D = 4.0       # M3 heat-set insert (e.g. 5.7 mm long), hole depth below
INSERT_DEPTH = 6.5
SPACER_D = 6.5
SCREW_CLR = 3.4
BUTTON_HOLE = 3.0    # poke a paperclip/pin through
LED_RECESS_D, LED_WINDOW = 4.0, 0.6
USB_W, USB_H = 13.0, 7.5             # USB-C plug overmold clearance
KEYHOLE = [(-50.0, 0.0), (50.0, 0.0)]  # ceiling screws, head <= 7.5 mm

Z_FLOOR_IN = -STANDOFF
Z_FLOOR_OUT = Z_FLOOR_IN - FLOOR
Z_LID_IN = BOARD_T + GAP
Z_LID_OUT = Z_LID_IN + LID_T


def outline(offset):
    """Inner cavity outline (board + tab + ESP overhang) grown by 'offset'."""
    rects = [(X0, Y0, X1, Y1), TAB, ESP_OVERHANG]
    s = None
    for x0, y0, x1, y1 in rects:
        r = (cq.Workplane("XY").center((x0 + x1) / 2, (y0 + y1) / 2)
             .rect(x1 - x0 + 2 * offset, y1 - y0 + 2 * offset).extrude(1))
        s = r if s is None else s.union(r)
    return s


def prism(offset, z0, z1):
    """The outline grown by 'offset', extruded from z0 to z1 (2D offset of the union, rounded corners)."""
    face = outline(0).faces("<Z").val()
    wire = face.outerWire().offset2D(offset, "arc")[0]
    solid = cq.Solid.extrudeLinear(cq.Face.makeFromWires(wire), cq.Vector(0, 0, z1 - z0))
    return cq.Workplane("XY").add(solid.translate(cq.Vector(0, 0, z0)))


def shell():
    body = prism(CLR + WALL, Z_FLOOR_OUT, Z_LID_IN).cut(prism(CLR, Z_FLOOR_IN, Z_LID_IN + 1))
    for x, y in HOLES:
        boss = cq.Workplane("XY").workplane(offset=Z_FLOOR_IN).center(x, y).circle(BOSS_D / 2).extrude(STANDOFF)
        body = body.union(boss)
        body = body.cut(cq.Workplane("XY").workplane(offset=-INSERT_DEPTH).center(x, y)
                        .circle(INSERT_D / 2).extrude(INSERT_DEPTH + 0.1))
    # USB-C: notch from the wall top down past the plug overmold, open at the top
    z_bot = USB_Z - USB_H / 2
    notch = (cq.Workplane("XY").workplane(offset=z_bot).center(USB[0], USB[1] + CLR + WALL / 2)
             .rect(USB_W, 3 * WALL).extrude(Z_LID_IN - z_bot + 1))
    body = body.cut(notch)
    # ceiling keyholes: 8 mm head entry, 4.2 mm slot towards +y
    for x, y in KEYHOLE:
        k = (cq.Workplane("XY").workplane(offset=Z_FLOOR_OUT - 1).center(x, y).circle(4.0).extrude(FLOOR + 2)
             .union(cq.Workplane("XY").workplane(offset=Z_FLOOR_OUT - 1).center(x, y + 4.0)
                    .rect(4.2, 8.0).extrude(FLOOR + 2)))
        body = body.cut(k)
    return body


def lid():
    plate = prism(CLR + WALL, Z_LID_IN, Z_LID_OUT)
    for x, y in HOLES:
        tube = (cq.Workplane("XY").workplane(offset=BOARD_T).center(x, y).circle(SPACER_D / 2)
                .extrude(Z_LID_IN - BOARD_T + 0.01))
        plate = plate.union(tube)
        plate = plate.cut(cq.Workplane("XY").workplane(offset=BOARD_T - 0.1).center(x, y)
                          .circle(SCREW_CLR / 2).extrude(GAP + LID_T + 0.2))
    for x, y in BUTTONS:
        plate = plate.cut(cq.Workplane("XY").workplane(offset=Z_LID_IN - 0.1).center(x, y)
                          .circle(BUTTON_HOLE / 2).extrude(LID_T + 0.2))
    plate = plate.cut(cq.Workplane("XY").workplane(offset=Z_LID_IN - 0.1).center(*LED)
                      .circle(LED_RECESS_D / 2).extrude(LID_T - LED_WINDOW + 0.1))
    return plate


def load_board():
    tmp = tempfile.NamedTemporaryFile(suffix=".step", delete=False)
    with gzip.open(BOARD_STEP) as f:
        shutil.copyfileobj(f, tmp)
    tmp.close()
    a = cq.importers.importStep(tmp.name)
    os.unlink(tmp.name)
    solids = a.solids().vals()
    pcb = max(solids, key=lambda s: s.Volume())
    return pcb, [s for s in solids if s is not pcb]


def fit_check(sh, ld):
    pcb, parts = load_board()
    shv, ldv = sh.val(), ld.val()
    rows = []
    for s in parts:
        bb = s.BoundingBox()
        d_lid = s.distance(ldv)
        d_shell = s.distance(shv)
        rows.append((min(d_lid, d_shell), d_lid, d_shell, bb))
    rows.sort(key=lambda r: r[0])
    # board edge to the walls: everything except the bosses it rests on
    walls = sh.cut(cq.Workplane("XY").pushPoints(HOLES).circle(BOSS_D / 2 + 0.01)
                   .extrude(STANDOFF + 1).translate((0, 0, Z_FLOOR_IN - 0.5))).val()
    d_edge = pcb.distance(walls)
    d_lid_pcb = pcb.distance(ld.cut(cq.Workplane("XY").pushPoints(HOLES).circle(SPACER_D / 2 + 0.01)
                                    .extrude(GAP + 0.5).translate((0, 0, BOARD_T - 0.25))).val())
    inter = [r for r in rows if r[0] < 1e-6]
    lines = [
        "Fit check: board STEP (hw/fab/aoa.step.gz) vs case (shell + lid)",
        f"components checked: {len(parts)}",
        f"minimum component clearance: {rows[0][0]:.2f} mm",
        f"  closest part bbox x {rows[0][3].xmin:.1f}..{rows[0][3].xmax:.1f}, y {rows[0][3].ymin:.1f}..{rows[0][3].ymax:.1f}, "
        f"z {rows[0][3].zmin:.2f}..{rows[0][3].zmax:.2f} (to lid {rows[0][1]:.2f}, to shell {rows[0][2]:.2f})",
        f"tallest part to lid: {min(r[1] for r in rows):.2f} mm (lid inner face at z = {Z_LID_IN:.1f})",
        f"board edge to walls (bosses excluded): {d_edge:.2f} mm",
        f"board top to lid away from the spacers: {d_lid_pcb:.2f} mm (sim: {GAP:.1f} from top copper; KiCad's STEP "
        f"board body is the {pcb.BoundingBox().zlen:.2f} mm dielectric, the finished board is {BOARD_T} mm)",
        f"interferences: {len(inter)}",
        "",
        "ten closest parts (clearance, to lid, to shell, bbox):",
    ]
    for c, dl, dsh, bb in rows[:10]:
        lines.append(f"  {c:6.2f} {dl:6.2f} {dsh:6.2f}  x {bb.xmin:7.1f}..{bb.xmax:7.1f}  y {bb.ymin:6.1f}..{bb.ymax:6.1f}"
                     f"  z {bb.zmin:5.2f}..{bb.zmax:5.2f}")
    return "\n".join(lines), rows[0][0], len(inter), d_edge


def main():
    os.makedirs(OUT, exist_ok=True)
    sh, ld = shell(), lid()
    for name, w in (("shell", sh), ("lid", ld)):
        cq.exporters.export(w, os.path.join(OUT, f"{name}.step"))
        cq.exporters.export(w, os.path.join(OUT, f"{name}.stl"), tolerance=0.05, angularTolerance=0.1)
    # print orientation for the lid: outer face down
    cq.exporters.export(ld.rotate((0, 0, 0), (1, 0, 0), 180), os.path.join(OUT, "lid_print.stl"),
                        tolerance=0.05, angularTolerance=0.1)
    report, cmin, ninter, dedge = fit_check(sh, ld)
    bb = sh.union(ld).val().BoundingBox()
    report += (f"\n\ncase outside: {bb.xlen:.1f} x {bb.ylen:.1f} x {bb.zlen:.1f} mm; "
               f"shell {sh.val().Volume() / 1e3:.0f} cm^3, lid {ld.val().Volume() / 1e3:.0f} cm^3 of PETG")
    open(os.path.join(OUT, "fit_report.txt"), "w").write(report + "\n")
    print(report)
    if ninter or cmin < 0.3 or dedge < 0.3:
        sys.exit("fit check FAILED")


if __name__ == "__main__":
    main()
