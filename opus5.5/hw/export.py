"""Fabrication outputs for JLCPCB, written to hw/fab/:

    gerbers/            Gerbers (Protel extensions, no X2) + Excellon drill (PTH/NPTH separate)
    aoa-gerbers.zip     the upload for the PCB order
    aoa-bom.csv         JLC BOM: Comment, Designator, Footprint, LCSC Part #
    aoa-cpl.csv         JLC CPL: Designator, Mid X, Mid Y, Layer, Rotation
    aoa.step(.gz)       board + components; origin = array centre (geom coordinates, +z up)
    aoa-assembly.pdf    F.Fab + F.Cu outlines with reference designators (bring-up map)
    aoa-schematic.pdf   the generated schematic

Run after gen_sch.py / gen_pcb.py:   python3 export.py
BOM and CPL are built from netlist.py (the source of truth) plus the footprint positions
in the board file. Parts with no BOM entry (patches, stub shorts, test points, holes,
fiducials) and DNP parts are left out of both.
"""
import csv
import gzip
import os
import re
import shutil
import subprocess
import sys
import zipfile
from collections import OrderedDict

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import netlist as NL   # noqa: E402

PCB = os.path.join(HERE, "aoa.kicad_pcb")
OUT = os.path.join(HERE, "fab")
OX, OY = 150.0, 120.0            # KiCad position of the array centre (gen_pcb.OX/OY)
LAYERS = "F.Cu,B.Cu,F.Paste,F.SilkS,B.SilkS,F.Mask,B.Mask,Edge.Cuts"


def run(*args):
    r = subprocess.run(["kicad-cli", *args], capture_output=True, text=True)
    if r.returncode:
        sys.exit(f"kicad-cli {' '.join(args)} failed:\n{r.stdout}\n{r.stderr}")
    return r.stdout


def natural(ref):
    m = re.match(r"([A-Z]+)(\d+)", ref)
    return (m.group(1), int(m.group(2))) if m else (ref, 0)


def assembled():
    return [p for p in NL.PARTS if p.in_bom and not p.dnp]


def bom(path):
    groups = OrderedDict()
    for p in sorted(assembled(), key=lambda p: natural(p.ref)):
        assert p.lcsc, f"{p.ref} has no LCSC code"
        key = (p.footprint.split(":")[1], p.lcsc)          # one line per LCSC part
        vals, refs = groups.setdefault(key, ([], []))
        refs.append(p.ref)
        if p.value not in vals:
            vals.append(p.value)
    with open(path, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["Comment", "Designator", "Footprint", "LCSC Part #"])
        for (fp, lcsc), (vals, refs) in groups.items():
            w.writerow(["/".join(vals), ",".join(refs), fp, lcsc])
    return len(groups), sum(len(r) for _, r in groups.values())


def cpl(path):
    tmp = os.path.join(OUT, "pos.csv")
    run("pcb", "export", "pos", "--format", "csv", "--units", "mm", "--side", "both", "-o", tmp, PCB)
    want = {p.ref for p in assembled()}
    rows = []
    with open(tmp) as f:
        for r in csv.DictReader(f):
            if r["Ref"] in want:
                rows.append([r["Ref"], f"{float(r['PosX']):.4f}", f"{float(r['PosY']):.4f}",
                             "Top" if r["Side"] == "top" else "Bottom", f"{float(r['Rot']) % 360:.1f}"])
    os.remove(tmp)
    missing = want - {r[0] for r in rows}
    assert not missing, f"not on the board: {sorted(missing)}"
    rows.sort(key=lambda r: natural(r[0]))
    with open(path, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["Designator", "Mid X", "Mid Y", "Layer", "Rotation"])
        w.writerows(rows)
    return len(rows)


def main():
    shutil.rmtree(OUT, ignore_errors=True)
    g = os.path.join(OUT, "gerbers")
    os.makedirs(g)
    run("pcb", "export", "gerbers", "--layers", LAYERS, "--no-x2", "--no-netlist", "--subtract-soldermask",
        "-o", g + "/", PCB)
    run("pcb", "export", "drill", "--format", "excellon", "--excellon-units", "mm", "--excellon-separate-th",
        "--generate-map", "--map-format", "gerberx2", "-o", g + "/", PCB)
    with zipfile.ZipFile(os.path.join(OUT, "aoa-gerbers.zip"), "w", zipfile.ZIP_DEFLATED) as z:
        for fn in sorted(os.listdir(g)):
            z.write(os.path.join(g, fn), fn)
    nb, nparts = bom(os.path.join(OUT, "aoa-bom.csv"))
    nc = cpl(os.path.join(OUT, "aoa-cpl.csv"))
    run("pcb", "export", "step", "--subst-models", "--no-dnp", "--user-origin", f"{OX}x{OY}mm", "-f",
        "-o", os.path.join(OUT, "aoa.step"), PCB)
    with open(os.path.join(OUT, "aoa.step"), "rb") as fi, gzip.open(os.path.join(OUT, "aoa.step.gz"), "wb", 9) as fo:
        shutil.copyfileobj(fi, fo)                 # the committed copy; aoa.step itself is git-ignored
    run("pcb", "export", "pdf", "--layers", "F.Fab,F.Cu,Edge.Cuts", "--mode-single", "--sp",
        "--cdnp", "-o", os.path.join(OUT, "aoa-assembly.pdf"), PCB)
    run("sch", "export", "pdf", "-o", os.path.join(OUT, "aoa-schematic.pdf"), os.path.join(HERE, "aoa.kicad_sch"))
    print(f"gerbers: {len(os.listdir(g))} files; BOM: {nb} lines / {nparts} parts; CPL: {nc} placements")
    print("outputs in", OUT)


if __name__ == "__main__":
    main()
