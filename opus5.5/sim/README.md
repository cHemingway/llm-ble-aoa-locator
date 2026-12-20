# Antenna simulations (openEMS)

All geometry comes from `geom.py` (`Params` holds every dimension). The KiCad layout is generated
from the same module, so the board copper is the simulated copper.

| file | purpose |
|---|---|
| `geom.py` | patch, GCPW feed, shorted stub, array layout (equal-length feeds) |
| `model.py` | openEMS model builder (materials, mesh, MSL ports, NF2FF box) |
| `run_patch.py` | single patch with its real feed and stub; S11, Zin, far field |
| `run_line.py` | GCPW thru-line (Z0, eps_eff, loss) |
| `run_array.py` | full 8-element array, one excitation per run |
| `assemble_array.py` | 8x8 S-matrix + embedded patterns from 4 runs (C2 symmetry), phase centres |
| `match.py` | circuit model used to design the stub match from openEMS impedance data |
| `plots.py` | report figures in `results/plots/` |
| `run_queue.sh` | re-runs every simulation in the report (about 2.5 h on 4 cores) |

Environment: openEMS **v0.37.0** (built from the `openEMS-Project` tag v0.37.0, Python bindings),
Python 3.13, 4 threads. Run with the openEMS venv active: `cd sim && ./run_queue.sh`, then
`python assemble_array.py lid && python plots.py`.

## Model and assumptions

- 2-layer FR4, **1.6 mm**, eps_r 4.4, tan d 0.018 (constant over frequency; see the notebook for
  the source of these numbers). Copper is a zero-thickness PEC sheet; conductor loss is ignored.
- Top copper: patches, 50 ohm GCPW feeds (w 1.48 mm, s 0.30 mm), 1.5 mm coplanar ground strips
  along each feed, 3 mm keep-out round each patch. Bottom copper: solid ground.
- Via fences are modelled as continuous PEC walls on the via-row centre line (1.79 mm from the
  feed centre line). On the board they are 0.3 mm vias at <= 2.5 mm pitch (lambda_g/30).
- Lid: PETG slab eps_r 2.8 (2.6 / 3.0 in the sweep), tan d 0.015, **2.0 mm thick, 5.0 mm air gap**
  above the top copper, covering the whole board.
- Ports: openEMS microstrip ports on the first 3 mm of each feed (the switch-side end),
  50 ohm reference. Reference plane = port measurement plane, 1.5 mm into the feed.
- Boundaries: PML (8 cells) beyond >= lambda/4 at 2.35 GHz of air on every side.
- Excitation: Gaussian, 1.9-3.0 GHz. End criterion -50 dB (single patch) / -40 dB (array).

### Mesh

Metal edges use the thirds rule with 0.225 mm resolution (= 0.75 x the GCPW gap, which puts a
shared line in the middle of the gap and both edges at the 1/3 points). Maximum cell lambda/20 in
air (5.8 mm) and lambda/(20 sqrt(4.6)) in the substrate (2.7 mm); 5 cells through the substrate
thickness; grading ratio 1.4. Single patch about 0.34 M cells, 3.5-4 min. Array about 2.3 M cells,
17 min per excitation.

Convergence: `conv07_lid` repeats the nominal patch with every cell-size parameter scaled by 0.7
(about 3x the cells). See the results table.

## Known limitations

- FDTD with zero-thickness metal reads the GCPW line impedance high (60-64 ohm in a thru-line run
  where the 2-D solver gives 52 ohm for zero thickness and 50 ohm with 35 um copper). The matching
  network was designed and checked in openEMS, so the stub absorbs part of that error, but expect
  the built board's match to differ by a few dB. Measure each patch (bring-up plan).
- Solder mask (Dk 3.8) is not modelled. It lowers the patch resonance by roughly 0.3-0.5 %.
- The switch tree, radio and the ESP32 module are not in the array model. Ports are at the leaf
  switch outputs.
- The array convergence was not checked separately (only the single patch); the array uses the
  same mesh rules.
- nf2ff in openEMS 0.37 returned Prad and Dmax with a negative sign for this setup; the scripts take
  the magnitude (realised gain computed from 4 pi U / P_inc is unaffected).

## Results (final geometry, lid fitted)

Lid fitted: PETG 2.0 mm thick, 5.0 mm air gap, eps_r 2.8.

| item | result | target |
|---|---|---|
| single patch S11, 2402-2480 MHz | <= -13.9 dB (mesh 0.7x: -13.4, 0.5x: -12.4 dB) | < -10 dB |
| array element S_ii (all 8, others terminated) | <= -13.7 dB | < -10 dB |
| neighbour coupling, worst in band | -21.3 dB (N-NE) | < -15 dB |
| single patch realised gain (incl. 41.6 mm feed, stub, mismatch) | 1.9 / 2.3 / 1.8 dBi at 2402/2441/2480 MHz; not mesh-converged, see below | - |
| single patch directivity / total efficiency | 6.3 dBi / 40 % | - |
| embedded element realised gain at boresight | 0.5-1.6 dBi | - |
| phase-centre offset from patch centre | 0.6-5.9 mm in plane; pattern phase fits a point source to <= 3.1 deg rms over +-40 deg | - |
| feed length matching | 8 x 41.59 mm, identical by construction | +-5 deg |
| lid detuning | -10 dB band 2382-2513 MHz without lid, 2372-2509 MHz with lid; worst in band -12.2 dB without lid | - |
| lid eps_r 2.6 / 3.0 | -13.8 / -14.1 dB worst in band | - |
| board thickness 1.44 / 1.76 mm (+-10 %) | -11.4 / -13.4 dB worst in band | - |
| FR4 eps_r 4.2 / 4.6 | **-6.9 / -6.3 dB** worst in band | - |

The FR4 eps_r sensitivity is the weak point. A +-0.2 shift detunes the band edge to about -6.5 dB, roughly
1 dB of mismatch loss. AoA still works: all eight patches share the laminate, and calibration removes
the common phase. Bring-up measures every patch (`docs/bringup.md`); the patch length or stub can be
re-tuned for a second batch once the real eps_r is known.

The patch gain is low (about 2 dBi realised) because of FR4 loss (tan d 0.018 assumed). The link
budget in `calcs/design.py` uses it.

Data:

| result | file |
|---|---|
| single patch S11 / Zin / far field (2402, 2441, 2480 MHz) | `results/patch/nominal_lid/{s11.s1p,result.npz,meta.json}` |
| tolerance sweeps (eps_r 4.2/4.6, h 1.44/1.76 mm, lid eps_r 2.6/3.0, no lid) | `results/patch/*/` |
| mesh convergence (patch 1.0x / 0.7x / 0.5x; line 1.0x / 0.7x / 0.5x) | `results/patch/conv0*_lid`, `results/line/h16_zg*` |
| array 8x8 S-parameters (port order NW,N,NE,E,SE,S,SW,W) | `results/array/lid/array.s8p` |
| embedded element patterns (complex E_theta/E_phi, ref. array centre), realised gain, phase centres | `results/array/lid/embedded_patterns.npz`, `summary.json` |
| figures | `results/plots/*.png` |
| design history: stub design runs | `results/patch/g_*`, `results/patch/zg_*` |
| superseded runs on the non-converged mesh (not used) | `results/superseded_coarse_z/` |

Mesh-convergence summary (single patch, lid): worst S11 in 2402-2480 MHz is -13.9 / -13.4 / -12.4 dB
at 1.0x / 0.7x / 0.5x cell size. **Realised gain is not converged**: 2.3 dBi at 1.0x, 3.2 dBi at 0.7x
(the 0.5x run had no far field); treat the gains as conservative by up to ~1 dB. GCPW thru line:
eps_eff 2.605 / 2.602 / 2.603. The first tuning used a mesh with 1 mm z cells directly above the copper;
that was not converged (eps_eff 2.35 -> 2.46 with refinement) and is why the design was re-tuned.

Run times on 4 cores: single patch 3.5-4.5 min (0.45 M cells), 0.7x 6 min, 0.5x ~25 min; array
20-23 min per excitation (3.0 M cells), 4 excitations.
