# hw/ — KiCad 9 project (generated)

Everything here is generated from Python. Edit the scripts, not the KiCad files.

| file | role |
|---|---|
| `netlist.py` | single source of truth: parts, values, LCSC codes, pin → net maps, switch truth table |
| `gen_sch.py` | writes the hierarchical schematic: `aoa.kicad_sch` (A4 overview) + `aoa-{power,esp32,radio,switch,antennas}.kicad_sch`. Hand-written page layouts with wires, power symbols, local labels within a page and global labels between pages; a built-in connectivity check stops if a wire joins two nets |
| `layout_plan.py` | board outline, electronics tab, switch-tree arms (equal length, 57.93 mm) |
| `gen_pcb.py` | writes `aoa.kicad_pcb`: placement, RF copper from `sim/geom.py`, hand-routed radio/control bundles, zones, via fences, stitching, design rules |
| `route.py` | auto-placement of small passives, grid A* router for the remaining low-speed nets, GND pad vias |
| `lib/aoa.pretty` | generated footprints: `Patch_2441_1p6` (from the simulated geometry) and `NetTie_Stub` (stub short to GND) |
| `lib/aoa_jlc.*` | LCSC/EasyEDA imports (easyeda2kicad) for parts KiCad's library lacks; STEP models gzip-compressed (`.stpZ`) |

Regenerate:

```
python3 gen_sch.py                 # any Python 3
python3.12 gen_pcb.py              # needs KiCad's pcbnew module (system Python 3.12)
kicad-cli sch erc aoa.kicad_sch
kicad-cli pcb drc --schematic-parity aoa.kicad_pcb
python3 export.py                  # fab outputs + hw/fab/aoa-schematic.pdf
```

`gen_pcb.py` takes about 25 s. It saves, reloads and fills the zones (filling an in-memory board crashes pcbnew 9.0.9). It also rewrites the design rules into `aoa.kicad_pro`, because `BOARD.Save()` resets them to KiCad defaults.

## Design rules (JLC 2-layer, 1.6 mm, 1 oz)

clearance 0.15 · min track 0.15 · signal track 0.2 · power 0.4–0.5 · via 0.6/0.3 · hole-to-hole 0.25 · hole-to-copper 0.25 · copper-to-edge 0.3 · zone clearance 0.3 (= the 0.30 mm GCPW gap of every 50 Ω line).

## Check status

- ERC: 0 errors, 0 warnings.
- DRC: 0 errors, 0 unconnected items, schematic parity clean.
- DRC warnings: 72 × `lib_footprint_mismatch` — **waived**. `gen_pcb.py` moves every reference designator to F.Fab and drops footprint silk that touches a pad opening or the board edge. The board copies therefore differ from the library copies on purpose. The fab drawing (F.Fab) and `docs/bringup.md` carry the designators.

## What the generator does that a reviewer should know

- RF copper (patches, inset feeds, matching stubs, via-fence walls) is the simulated geometry from `sim/geom.py`, unchanged.
  - Each stub's shorted end is a net-tie footprint (`NT1..8`) with a via in its GND pad.
  - The 50 Ω feed width starts 0.2 mm past the DC-block pad. The few tenths of a mm in between are a 0.5 mm track.
- Root SP4T exits: the RF pins are 0.8 mm apart, so each arm leaves narrow (0.2 mm, about 2.3 mm long) and jogs to x = ±1.1 before the 50 Ω width starts. All four arms keep the same length.
- Leaf SPDT ground (the T-shaped pin 2) leaves through a 0.18 mm track between the two output traces to a via 1.7 mm out.
- nRF52833 EP: 3 × 3 vias (0.6/0.3; the stock thermal-via footprint uses 0.2 mm drills, below JLC's 2-layer minimum). VSS_PA (25) and VSS (37) are tied straight into the EP. Pin 10 (VBUS, unused) is tied to the C11 ground pad.
- Via clean-up passes:
  - remove GND vias that would break a clearance or hole rule
  - cut back dead-end signal copper left by the router
  - stitch the top pour on a 5 mm grid, with at least one via per pour island
  - remove vias that touch GND on one layer only
- Unused pins carry KiCad's `unconnected-(REF-PIN-PadN)` net names, so schematic parity passes.
- Nets that appear on one schematic page only are named `/<Page>/NAME` in the schematic.
  - `gen_pcb.py` builds with the plain names from `netlist.py`, then renames them when it saves the board (`gen_sch.net_names()`).
  - Power nets and nets shared between pages keep their plain names.

## Open items to check before ordering

- EasyEDA footprints (SKY13575, SKY13351, ESP32-C3-MINI-1, USB-C, crystal, U.FL) are UNVERIFIED against the datasheet land patterns.
  - Their custom-pad outlines carried a 0.1 mm stroke that inflated every pad by 0.05 mm; it has been removed.
  - The USB-C locating pegs were converted to NPTH.
- The nRF matching network (C20 / L1 / C21 / L2) uses Nordic's reference values on a 0402 layout. Nordic's reference is 0201, so it needs tuning on the bench (see `docs/bringup.md`).
- Bottom-layer hops cut the antenna ground plane. Each one is short and identical for all four arms:
  - the control lanes at y ≈ 9.4–11.8 and their mirror image
  - the leaf-control hops
  - the VDD links in the radio sector
- The USB-C receptacle mouth overhangs the tab edge by about 1.3 mm (connector at y = 52.2). The case cut-out must allow for this.
