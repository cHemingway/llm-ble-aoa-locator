# Orbit 03 • RF design and calibration

## Fabrication request

156 × 156 mm, nominal 1.6 mm four-layer FR-4. Components face the ceiling. The room sees eight equal 41 × 27.63 mm rectangular patches. From the component side X increases right and Y down the drawing. Positions are the Cartesian product of {26, 78, 130} mm with the centre omitted. Number left to right in each row. Each feed is displaced 9.35 mm in +Y, drill 0.35 mm and pad 0.75 mm. See hardware/geometry.txt for the actual Gerber plane clearance. Keep all order numbers, thieving, unapproved fills and markings out of the antenna area. Request board-house approval of drill aspect ratios, plugging of module thermal vias and 50 Ω coupon on the final stack.

| Layer from ceiling | Requested mm | Use |
|---|---:|---|
| F.Cu | 0.035 | Assembly, 50 Ω lines and local routing |
| 7628 prepreg | 0.2104 | Dk 4.4 |
| In1.Cu | 0.0152 | Ground reference |
| FR-4 core | 1.065 | Published Dk 4.6 |
| In2.Cu | 0.0152 | Local power and signal crossovers, clear beneath radiators |
| 7628 prepreg | 0.2104 | Dk 4.4 |
| B.Cu | 0.035 | Patches |
| Mask per face | 0.010 | Assumed Dk 3.8 |

**JLC04161H-7628.** Dimensions and dielectric constants follow the published [JLCPCB impedance table](https://jlcpcb.com/impedance) for the 1.6 mm four-layer build. The no-requirement stack in that table has the same dimensions. Confirm the actual build and tolerances on the quote. The specified metal and dielectric total is 1.5862 mm before mask. Mask in KiCad is a nominal 0.010 mm placeholder. The published over-trace parameter is 0.01524 mm. The simulation omits it. Under a patch, with In2 copper absent, nominal separation to In1 is 1.065 + 0.0152 + 0.2104 = 1.2906 mm. Use a homogenised Dk of 4.56 for this first simulation, close to the series-dielectric estimate for 4.6 core and 4.4 prepreg. Actual resin fill, solder mask and dielectric dispersion remain uncertainties.

Rear microstrip width is 0.36 mm, with short 0.18 mm necks at the switches. The USB pair is 0.24 mm wide at 0.50 mm centre pitch along its straight section. Treat 50 Ω RF and 90 Ω differential as design intentions. Check the final board by TDR. The two 22 Ω series resistors sit at the module. Inspect supply integrity along the long VBUS route and check both USB orientations.

## Selector

Three SKY13575-639LF switches share the 3.3 V supply through individual ferrites. Follow [203270E](https://www.skyworksinc.com/-/media/SkyWorks/Documents/Products/2201-2300/SKY13575-639LF_203270E.pdf) Table 6. The order of VC1 then VC2 is 00 → RF1, 01 → RF2, 10 → RF3, 11 → RF4. Use this mapping for revisions 02 and 03. U2 has VC2 grounded. Unselected RF2/RF4 have no external path. U2 feeds U4 through C30 or U5 through C31. C5 blocks the coax input. Eight further C0G series capacitors feed the radiators. All eleven series parts are required. Shunts C6–9 and C22–25 start unpopulated. The earlier parallel stub experiment used another laminate and is excluded from this artwork.

| µs | GPIO40 | GPIO38 | GPIO39 | Bank / throw | Element |
|---|---:|---:|---:|---|---|
| 0–4 | 0 | 0 | 0 | U4 / 1 | AE6 |
| 4–8 | 0 | 0 | 1 | U4 / 2 | AE4 |
| 8–12 | 0 | 1 | 1 | U4 / 4 | AE2 |
| 12–16 | 0 | 1 | 0 | U4 / 3 | AE1 |
| 16–20 | 1 | 1 | 0 | U5 / 3 | AE8 |
| 20–24 | 1 | 1 | 1 | U5 / 4 | AE7 |
| 24–28 | 1 | 0 | 1 | U5 / 2 | AE5 |
| 28–32 | 1 | 0 | 0 | U5 / 1 | AE3 |

One bit changes at each edge including wrap. Both banks share GPIO38 and 39 through separate series resistors. The 1 kΩ and 10 kΩ dividers give about 3.0 V at high. Check the switch thresholds of 2.5 V high and 0.45 V low. In high impedance the pull-downs request AE6. GPIO39 and 40 overlap JTAG. Verify bootstrap waveforms, disable external pad JTAG and hold TX off until the state is known. Expect 0.6 dB typical and 0.9 dB maximum insertion loss per device at 2.4 GHz, hence 1.2 dB typical through the two stages before feed and jumper losses. Reject the first 2 µs of each slot provisionally. The amplitude switching spec does not bound phase settling. Never select through transmission.

The trace lengths in hardware/timing.csv include the common path and exclude component bodies and the 1.12 mm shunt branch per element. End-to-end trace sums span 87.985 to 87.998 mm. The 0.013 mm spread gives about 0.07° ideal relative phase at 2440 MHz for effective Dk 3.35. This geometric calculation does not account for bends, fanout, pad capacitance, reflections, phase through the two switch chips or production variation. It is not a phase accuracy prediction.

## Executed simulations

Twelve runs with openEMS 0.0.35 and CSXCAD 0.6.2. Each includes all eight radiators, finite PEC ground, 3.2 mm square approximations to the corner holes, a PEC approximation of the relocated ESP shield and 170 mm cover with 1.6 mm wall, 5 mm gap, Dk 2.7. FR-4 uses nominal effective Dk 4.56. Conductivity approximates loss tangents 0.019 and 0.012 at 2440 MHz for substrate and plastic. Wire feeds terminate in 50 Ω lateral lumped gaps with nominal 1.04 mm square clearances. Unexcited ports are matched. Real wire diameter, circular antipads, finite copper loss, solder mask, inner crossovers, actual feed lines, switches, electronics, enclosure walls, bosses, cable and ceiling are not resolved. The ideal ground starts 0.35 mm closer to the board edge than the zone.

Six Mur boundaries, lateral padding 36 mm and vertical limits ±40 mm. Gaussian excitation centred at 2440 MHz with 650 MHz bandwidth parameter. Cells at patch edges use 0.30 and 0.60 mm offsets. The probe uses 0.55 mm intervals. Three cells traverse the substrate. Energy criterion 10⁻⁴, cap 24,000 steps. See em/sweep.csv and individual logs for iteration counts and decay. Runs ring1 to ring8 form em/ring.s8p, 50 Ω RI, MHz, row-major, drive order AE1–8. No symmetry reconstruction. The initial 27.75 mm patch with 9.35 mm feed on the thinner stack (base7) gives an AE7 minimum at 2431 MHz and −6.61 dB at 2480 MHz. A shorter 27.55 mm element with 9.85 mm feed (tune2) puts AE2 at 2450 MHz with −7.01 dB at 2402 MHz. These trials vary both geometry and port. The final 27.63 mm length with the original 9.35 mm offset gives AE7 at 2440 MHz and AE2 at 2441 MHz. The six other minima are at 2438 MHz.

Worst nominal Sii is −8.23 dB on AE8 at 2480 MHz. All eight pass −10 dB together at 2410–2470 MHz on the 1 MHz grid. Peak coupling is −17.23 dB at 2436 MHz between AE2 and AE3. A common idle reflection phase sweep with 14 dB return loss raises worst Sii to −8.12 dB. This load study excludes unequal cable delays. At 2440 MHz the ratio of radiated power to accepted drive power spans 39.1–47.2%. Peak realised gain spans 2.10–2.81 dBi. These are embedded results before distribution losses.

The finer AE7 run (test7, 1.95 mm maximum cell versus 2.50 mm) shifts its minimum by +11 MHz to 2451 MHz. The AE2 material trial (test2, Dk 4.45) moves its minimum +29 MHz to 2470 MHz. Both are significant. Numerical convergence and actual laminate behaviour remain unresolved. Use a VNA and the installed cover before ordering a batch. Keep a coupon for impedance and dielectric checks.

## Measurement sequence

See [LiteVNA procedure](LiteVNA.md). Disconnect U1 from J2. Power the switch network and hold all three controls static. Use calibrated J2 as the first VNA plane. Sweep each state, then lift individual series capacitors for direct probing at their antenna-side lands. Terminate unused feeds appropriately, de-embed the launch and repeat with the enclosure. Never drive a VNA against an active radio. Measure broadside complex ratios on a stable co-polarised source at least 1.5 m away, sweep ±45° in both planes and several azimuths, then repeat across frequency, temperature and power cycles. em/manifold.npz uses axes frequency, theta from +Z, phi from +X toward +Y, physical AE order. Its co-polar basis is +Y at broadside. Fields already include position phase. software/estimate.py reorders them to scan order. Fit residual complex calibration on the installed unit before inferring directions.
