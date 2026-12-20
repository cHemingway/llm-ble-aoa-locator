# Bluetooth AoA locator
Both ceiling receivers use eight patches. Simulated matching excludes the switches and uses different reference planes.

| | [Claude Opus 5.5](opus5.5/) | [GPT-6.3 Astra](astra6.3/) |
|---|---|---|
| Direction finding / Wi-Fi | nRF52833 hardware CTE / onboard ESP32-C3 | ESP32-S3 (ESP-SDR) / optional external ESP32-C3 |
| PCB (mm) | 220.2 × 179.2 · 2 layers | 156 × 156 · 4 layers |
| Enclosure (mm) | 228.5 × 185.6 × 16 | 170 × 170 × 19.6 |
| Est. BOM per board (5 units, USD) | [$13.09](opus5.5/hw/fab/aoa-bom.csv) | [$10.78](astra6.3/hardware/fab/cost.csv) excluding jumper and C3 |
| Worst antenna match (Sᵢᵢ), 2402–2480 MHz | [−13.7 dB](opus5.5/sim/README.md#results-final-geometry-lid-fitted) at feed line | [−8.2 dB](astra6.3/docs/RF.md#executed-simulations) at patch probe |
| Active time excluding user waits | 9 h 06 min | ≈1 h 26 min |
| Estimated API cost (USD) | [≈$82](opus5.5/docs/effort-and-cost.md) | [$24.17 scenario](astra6.3/docs/effort-and-cost.md) |
| User prompts during design | [7, none “Continue”](opus5.5/docs/effort-and-cost.md#prompts-and-context-compactions) (2 sent mid-turn) | 8 including two “Continue” messages |
| Context compactions | 1 (automatic) | Not reported |
| Final reports | [Simulation results](opus5.5/sim/README.md#results-final-geometry-lid-fitted) · [Hardware](opus5.5/hw/README.md) | [Design review](astra6.3/Orbit-review-03.pdf) · [Simulations](astra6.3/em/array.pdf) |
| Calculations | [Marimo](opus5.5/calcs/design.py) · [HTML](opus5.5/calcs/design.html) | [Marimo](astra6.3/analysis/design.py) · [HTML](astra6.3/analysis/Orbit.html) |
| Schematic | [PDF](opus5.5/hw/fab/aoa-schematic.pdf) · [KiCad](opus5.5/hw/aoa.kicad_sch) | [PDF](astra6.3/hardware/schematic.pdf) · [KiCad](astra6.3/hardware/Orbit.kicad_sch) |
| PCB | [KiCad](opus5.5/hw/aoa.kicad_pcb) · [Assembly](opus5.5/hw/fab/aoa-assembly.pdf) | [KiCad](astra6.3/hardware/Orbit.kicad_pcb) · [Layers](astra6.3/hardware/layer-plots.pdf) |

Opus estimates use session logs. Astra time excludes gaps over five minutes between file writes. Its cost assumes 95% cache reuse because actual usage was unavailable.
