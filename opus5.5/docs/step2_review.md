# Step 2 review: decisions and results before schematics/layout

Status at the end of steps 1 (design notebook) and 2 (openEMS). Nothing in `hw/` or `case/` yet.
Numbers below come from `calcs/design.py` and `sim/results/` (converged mesh, see `sim/README.md`).

## Changes to the brief that need your approval

### 1. RF switch: SKY13418 replaced by a tree of 7 x SKY13351-378LF

SKY13418-485LF datasheet (201712F, Table 3): turn-on time 1.5 us typ, **2.2 us max**, measured from
50 % of the control edge to 90 % of final RF power. Control-high is rated 1.35-2.7 V (3.0 V absolute max).

- 2 us slots: the switch has the 2 us switch slot to settle before the sample slot. The typical value fits
  with 0.5 us margin; the maximum overruns. "90 % RF power" says nothing about phase settling.
- 1 us slots: does not fit at all (1.5 us typ against a 1 us switch slot).
- 3.3 V GPIO exceeds the 2.7 V control rating, so it would also need level shifting.
- The arXiv study that used this switch for BLE AoA (2204.12188) discarded 5 of 8 samples per antenna
  slot because of switching transients.

Proposed: a 3-level tree of SKY13351-378LF GaAs SPDTs (100 ns on/off, 1.8-5 V control, 0.35 dB typ IL,
LCSC C129189, 9 065 in stock, $0.59 at 10+). Each level is driven by a complementary GPIO pair directly from
the radio's antenna-switch pattern (6 GPIOs). Works with 1 us and 2 us slots. Cost +$3.5/unit over
SKY13418, plus 16 x 10 pF DC-block capacitors (Basic part). Insertion loss about 1.1 dB through 3 levels
against 0.7-0.95 dB for SKY13418.

### 1b. Single 8-way switch instead of the tree (your question)

I searched JLC/LCSC for every SP8T and read the datasheets of the candidates:

| part | LCSC stock / price | tON (datasheet) | other limits | usable? |
|---|---|---|---|---|
| SKY13418-485LF (Skyworks, QFN-14 2x2) | C150871, 3 930 / $0.83 at 10+ | 1.5 us typ, 2.2 us max (to 90 % RF) | control-high max 2.7 V; RF7/8 have ~0.15 dB more IL and 6 dB less isolation than RF1-6; no DC blocks needed | only with 2 us slots, timing not guaranteed |
| HMC253AQS24 (ADI, SSOP-24) | C579535, **1** / $21.84 | 90 ns | specified DC-2.5 GHz only, 1.4 dB IL at 2.5 GHz, +5 V supply | no: stock and price |
| PE42582 (pSemi, LGA-32) | C500479, **2** / $13.08 | 227 ns (settling 870 ns typ / 1.4 us max to 0.05 dB) | **25 kHz maximum switching rate** in normal mode; faster needs an external -3 V supply | no: rate limit, stock, price |
| HMC321, BGS18 (MIPI control), RFSW8000 | 0 in stock | - | - | no |

So the only single-chip option is the SKY13418. If you prefer it to the tree:

- Use 2 us switch/sample slots only. The switch has the 2 us switch slot plus 1.125 us into the sample slot
  (3.1 us) before the radio samples, so tON max 2.2 us fits *if* the stack switches at the start of the
  switch slot. The datasheet gives no phase-settling figure. The arXiv BLE AoA study with this exact
  switch (2204.12188) reported switching transients corrupting most samples, so measure it at bring-up
  (the plan would add a switch-transient test).
- 3 resistor dividers (Basic parts) bring 3.3 V GPIO down to ~1.8 V for V1-V3. 3 GPIOs instead of 6.
- Saves ~$3.5/unit in parts (cost model: single board ~$34.5/unit), 16 DC-block caps and 6 small packages.
- RF layout becomes a star: 8 feeds leave one 2x2 mm package on all four sides, so equal lengths need
  meanders on the N/S/E/W feeds (~110 mm each against 41.6 mm feeds + ~50 mm of symmetric tree today:
  similar total loss). The array model must be rebuilt and re-run (~2 h of simulation) before layout.

My recommendation stays with the tree: it is the only option that settles well inside both 1 us and
2 us slots with datasheet margin. The SKY13418 is a reasonable cost-down if you accept 2 us slots and
treat switch settling as a bring-up risk.

### 1c. Two-level trees (your question, 2026-12-19)

Searched JLC for every SP4T with >= 20 in stock and read each datasheet:

| SP4T | LCSC, stock, price (10+) | tON (datasheet) | notes | usable? |
|---|---|---|---|---|
| SKY13575-639LF (Skyworks, QFN-14 1.6x1.6) | C2654730, 25 772, $1.34 | 400 ns typ / **500 ns max** (50 % CTL -> 90 % RF) | 0.6 / 0.9 dB IL, 40 dB iso at 2.4-2.5 GHz; **absorptive** (off ports terminated in 50 ohm); VDD 2.5-3.5 V; control high 2.5-3.3 V with 3.3 V abs max (so drive it through a 1k/10k divider, ~3.0 V); needs DC blocks | **yes** |
| HMC241AQS16 (ADI, QSOP-16) | C661255, 466, $4.36 | 150 ns typ | 5 V supply, GaAs, absorptive, ~0.7 dB IL at 2 GHz | yes, but +$7/unit |
| HMC7992 (ADI) | C514406, 213, $9.45 | 150 ns, 320 ns to 0.1 dB | absorptive, 3.3 V | too expensive |
| PE42442 (pSemi) | C470913, 348, $4.38 | 255 ns | **25 kHz max switching rate** without an external -3 V supply | no |
| BGS14PN10 (Infineon) | C22438870, 290, $0.75 | 1-5 us | | no |
| ADRF5040 (ADI) | C481900, 615, $13.02 | 3.5 us, needs -3.3 V | | no |

Options (per-unit cost relative to the 3-level tree, nRF52833 single board = $39.68 with the tree;
parts, +$3.07 per extra unique Extended part, 20 % VAT included):

| option | chips | GPIOs | switch IL typ / max | worst tON | per unit | layout impact |
|---|---|---|---|---|---|---|
| 3-level: 7x SKY13351 (current) | 7 | 6 | 1.05 / 1.5 dB | 0.1 us | $39.68 | as simulated |
| **2-level B: SKY13575 root -> 4x SKY13351 leaves** | 5 | 4 | 0.95 / 1.4 dB | 0.5 us | $40.69 | none: leaves stay where they are, so the simulated feeds and stubs are unchanged |
| 2-level A: SKY13351 root -> 2x SKY13575 leaves | 3 | 4 | 0.95 / 1.4 dB | 0.5 us | $40.04 | each SP4T feeds 4 patches directly: new feed routing with meanders (~105 mm feeds), array re-simulation (~2 h) |
| 2-level C: SKY13351 root -> 2x HMC241 | 3 | 4 (+5 V rail) | ~1.1 dB | 0.15 us | ~$47.3 | as A, bigger packages |
| 1-level: SKY13418 | 1 | 3 | 0.7-1.15 dB | 2.2 us | ~$36.5 | as A; 2 us slots only |

Timing check, worst case 500 ns: 1 us slots give 1.125 us from the start of the switch slot to the start of
the sample window, so 0.6 us margin (to 90 % RF power; phase settling is not specified by any of these
datasheets). 2 us slots give 2.6 us margin.

Absorptive vs reflective: the openEMS array results assume the inactive patches are terminated in 50 ohm.
SKY13351 and SKY13418 off-ports are reflective, so with them the inactive patches see a reactive load and
re-radiate a little (neighbour coupling is -21 dB, so this perturbs the embedded patterns by roughly
+-0.8 dB / +-5 deg; calibration absorbs the static part). Option A puts absorptive SP4Ts next to the patches,
which matches the simulation exactly; option B keeps reflective SPDTs at the patches.

Recommendation: **option B**. Same cost as the current tree within $1/unit, two fewer chips and two
fewer GPIOs, still fits 1 us slots, and it reuses the verified feed geometry. Option A has the fewest
chips and absorptive termination, but needs a re-route and re-simulation.

### 2. Patch bandwidth: shorted-stub double-tuned feed on 1.6 mm FR4

A single-tuned FR4 patch has a -10 dB bandwidth of roughly 55-65 MHz on 1.6-2.0 mm. BLE needs 78 MHz,
and FR4 eps_r tolerance moves the resonance by +-50 MHz. Each patch feed now carries a 31.5 mm shorted
shunt stub (copper only, no extra parts). Result with the lid fitted, at nominal eps_r 4.4:
S11 <= -13.9 dB across 2402-2480 MHz, -10 dB band 2371-2508 MHz.

I kept the board at **1.6 mm**: JLC Economic PCBA only takes 0.8-1.6 mm. A 2.0 mm board forces
Standard PCBA (setup $25.56, stencil $8.21, fixtures, feeder fees), about +$11/unit.

### 3. Mesh issue found and fixed during step 2

The first tuning was done on a mesh whose z cells just above the top copper were too coarse (1 mm next to
0.32 mm substrate cells). A convergence check exposed it: the GCPW eps_eff and the double-tuned response
moved with mesh density. With a graded z mesh the line eps_eff is identical at 1.0x / 0.7x / 0.5x cell
size and the patch response agrees within about 0.4 dB between 1.0x and 0.7x. Everything was retuned
and re-run on the fixed mesh. The superseded runs are archived in `sim/results/superseded_coarse_z/`.

## Results (lid fitted: PETG 2.0 mm thick, 5.0 mm air gap, eps_r 2.8)

| item | result | target |
|---|---|---|
| single patch S11, 2402-2480 MHz | <= -13.9 dB (mesh 0.7x: -13.4, 0.5x: -12.4 dB) | < -10 dB |
| array element S_ii (all 8, others terminated) | <= -13.7 dB | < -10 dB |
| neighbour coupling, worst in band | -21.3 dB (N-NE) | < -15 dB |
| single patch realised gain (incl. 41.6 mm feed, stub, mismatch) | 1.9 / 2.3 / 1.8 dBi at 2402/2441/2480; 0.7x mesh gives 2.7 / 3.2 / 2.9 dBi, so **gain is not mesh-converged** (likely ~1 dB conservative) | - |
| single patch directivity / total efficiency | 6.3 dBi / 40 % | - |
| embedded element realised gain at boresight | 0.5-1.6 dBi | - |
| phase-centre offset from patch centre | 0.6-5.9 mm in plane; pattern phase fits a point source to <= 3.1 deg rms over +-40 deg | - |
| feed length matching | 8 x 41.59 mm, identical by construction (0 deg) | +-5 deg |
| lid detuning | -10 dB band 2382-2513 MHz without lid, 2372-2509 MHz with lid (lower edge -10 MHz, upper -4 MHz); worst in band -12.2 dB without lid | - |
| lid eps_r 2.6 / 3.0 | -13.8 / -14.1 dB worst in band | - |
| board thickness 1.44 / 1.76 mm (+-10 %) | -11.4 / -13.4 dB worst in band | - |
| FR4 eps_r 4.2 / 4.6 | **-6.9 / -6.3 dB** worst in band | - |

The eps_r sensitivity is the weak point: a +-0.2 shift in the board's actual eps_r detunes the band
edge to about -6.5 dB (about 1 dB mismatch loss). It does not stop AoA working, since all eight patches
share the same laminate and calibration removes common phase. The bring-up plan measures each patch,
and the stub length can be trimmed on a v2 once the real eps_r is known.

Patch gain is low (about 2 dBi realised) because of FR4 loss (tan d 0.018 assumed). The link budget
in the notebook uses it.

## Costs (5 units, per unit, incl. 20 % UK VAT; PCB, shipping and VAT are estimates)

| build | EFR32BG22 | nRF52833 |
|---|---|---|
| single board, 1.6 mm (recommended) | $37.85 | $39.68 |
| two boards, 1.6 mm | $42.53 | $44.36 |
| single board, 2.0 mm (Standard PCBA) | $49.23 | - |

## Decisions (2026-12-19)

- AoA radio: **nRF52833-QDAA** (user).
- Build: **single board, 1.6 mm** (user).
- Switch: **option B, SKY13575-639LF SP4T root -> 4 x SKY13351-378LF SPDT leaves** (user). 4 control
  lines driven directly by the nRF; truth table in `docs/pinout.md`.
- Control levels: **trim the main regulator** instead of resistor dividers (user). AMS1117-ADJ set to
  3.14 V, so ESP32 outputs stay within the nRF's VDD + 0.3 V limit.
- **Separate RF LDO** (user): ME6211C30 from VBUS powers the nRF52833 and all switches (+3V0_RF), so ESP32
  WiFi bursts do not modulate the radio supply. Its enable is the ESP32's reset line for the nRF.

Step 3 as built: 109 parts, 30 BOM lines, 15 unique Extended parts, **$45.97 per unit** for 5 units
(notebook section 8, prices from the JLC API 2026-12-19; PCB $38, shipping $30 and 20 % VAT estimated).
The rise from $39.68 comes from the SKY13575 ($1.58), the extra Extended feeder fees and the larger board
(220 x 179 mm with the electronics tab). Biggest remaining lever: Extended-part loading, $46 per order.

## Questions for you (original list)

1. **AoA radio:** EFR32BG22C224F512IM32 or nRF52833-QDAA? I recommend the **EFR32BG22**. It matches your
   server-side Silabs RTL library, is $1.6 cheaper, and the LCSC part C3606807 has 2 503 in stock.
2. **Switch:** 7 x SKY13351 tree (recommended) or a single SKY13418 with 2 us slots only (section 1b)?
3. **Board split:** I recommend the **single board**: about $4.7/unit cheaper, one JLC assembly. The
   ESP32-C3-MINI-1 sits on a tab beyond the array's ground outline, antenna end outward.
   Choose two boards if you want to reuse the lower board or swap antenna boards later.
4. **1.6 mm + stub** (Economic PCBA) rather than 2.0 mm: OK?

## Not verified / open

- FR4 eps_r and tan d at 2.4 GHz are assumptions (JLC publishes 4.5 with no frequency and no tan d).
- PCB fabrication price ($32 for 5 boards of 188 x 180 mm), shipping and VAT handling are estimates.
- JLC fee pages disagree slightly (FAQ Sep 2026 vs price page Oct 2026). The price page is used.
- The radio's RF matching network uses Nordic's reference values (C20 1.0 pF, L1 4.7 nH, C21 1.2 pF,
  L2 2.2 nH) on 0402 parts; Nordic's layout is 0201. Tune on the bench (`docs/bringup.md`).
- Silabs RTL licence/compatibility with nRF52833 IQ data is unverified (the server-side library was
  written for Silabs radios).
- Sensitivity figures (EFR32BG22 -98.9 dBm, nRF52833 -95 dBm) and the ESP32-C3 350 mA peak come from
  memory, not checked against current datasheets.
- openEMS models copper as zero-thickness PEC and ignores solder mask (about -0.3 to -0.5 % on the
  resonance) and conductor loss.
- Array convergence was not run separately. It uses the same mesh rules as the single patch.
- Mesh convergence is good, not perfect: the lower band edge moves up ~8 MHz and in-band worst S11 goes
  from -13.9 to -12.4 dB between 1.0x and 0.5x cell size. The spec holds at all three levels.
