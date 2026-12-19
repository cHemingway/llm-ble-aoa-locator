# Bring-up checklist

Work through this per board and record results in a copy of the tables. Unit IDs: A–E.

Coordinates are in mm from the array centre, viewed from the component side; +y points to the N patch row. `hw/fab/aoa-assembly.pdf` shows every designator. The test points sit under the lid, so do sections 1–6 with the lid off.

**Test points**

| TP | net | x, y | TP | net | x, y |
|---|---|---|---|---|---|
| TP1 | VBUS | 95.6, 47.0 | TP11 | SW_VC2 | −10.3, 7.8 |
| TP2 | +3V1 | 96.0, 39.6 | TP12 | SW_LEAF_A | −15.2, 9.6 |
| TP3 | +3V0_RF | 29.8, 12.4 | TP13 | SW_LEAF_B | −14.2, 7.4 |
| TP4 | GND | 96.0, 32.0 | TP14 | NRF_SWDIO | 9.0, 2.4 |
| TP5 | GND | 29.8, 10.2 | TP15 | NRF_SWDCLK | 9.0, 0.4 |
| TP6 | NRF_TXD | 102.8, 26.6 | TP16 | NRF_RESET | 10.0, 4.3 |
| TP7 | NRF_RXD | 104.4, 25.3 | TP17 | NRF_BOOT | 106.0, 24.0 |
| TP8 | ESP_U0TXD | 121.4, 22.4 | TP18 | ESP_EN | 115.6, 40.2 |
| TP9 | ESP_U0RXD | 118.6, 22.4 | TP19 | ESP_BOOT | 112.2, 24.6 |
| TP10 | SW_VC1 | −8.8, 6.0 | TP20 | NRF_PWR_EN | 109.6, 24.0 |

Pin map, UART settings and the switch truth table are in `docs/pinout.md`.

## 1. Visual and microscope inspection (unpowered)

- [ ] Fitted per BOM.
  - **R16 fitted, R17 empty (DNP).**
  - J2 (U.FL) fitted.
  - No patches, test points or net-tie shorts in the BOM; those are copper only.
- [ ] Orientation: pin-1 marks of U5 (nRF52833), U6 (SKY13575), U7–U10 (SKY13351), U1, U3 and Y1 match `aoa-assembly.pdf`.
  - The SKY13351 package is 1 × 1 mm with a T-shaped ground pad. Check its orientation against the pad shape: the two outputs face the patches and the input faces the arm.
- [ ] QFN/DFN joints under ×10–20 magnification: U5 (0.4 mm pitch), U6 (0.4 mm), U7–U10 (0.35 mm).
  - Look for bridges along every side.
  - For QFNs, look for the solder meniscus on the pin ends.
  - For the DFNs, a lifted corner shows as a tilted body: check that the body sits flat.
- [ ] Crystal Y1 and the matching parts C20, L1, C21 and L2 are seated and not tombstoned.
- [ ] USB-C J1: the four shell legs are soldered and the signal pins are not bridged.
- [ ] No solder balls near the RF arms and feeds; no copper damage on the patches.

**Rail-to-ground resistance** (DMM, black probe on GND TP4 or TP5; the first reading settles as capacitors charge):

| rail | TP | expect | fail if | A | B | C | D | E |
|---|---|---|---|---|---|---|---|---|
| VBUS | TP1 | > 10 kΩ | < 1 kΩ | | | | | |
| +3V1 | TP2 | > 1 kΩ (ESP32 module load) | < 100 Ω | | | | | |
| +3V0_RF | TP3 | > 1 kΩ | < 100 Ω | | | | | |
| VBUS ↔ +3V1 | TP1–TP2 | not a short | < 10 Ω | | | | | |

## 2. First power-up (bench supply)

1. Bench supply at **5.0 V, current limit 150 mA**, into TP1 (+) and TP4 (−). This bypasses the USB-C connector and the CC resistors.
2. Expect **20–80 mA**:
   - ESP32-C3 running its ROM or factory image: tens of mA
   - nRF52833 blank: a few mA
   - LDO quiescent currents
   - LED D1 off, or on if the ESP firmware drives IO2.

   If the supply hits the limit, switch off and go back to section 1.
3. Rail voltages:

| rail | TP | nominal | accept | A | B | C | D | E |
|---|---|---|---|---|---|---|---|---|
| VBUS | TP1 | 5.00 | 4.75–5.25 | | | | | |
| +3V1 | TP2 | 3.14 | 3.06–3.22 (AMS1117-ADJ 1.25 V ± 2 %, 1 % resistors) | | | | | |
| +3V0_RF | TP3 | 3.00 | 2.94–3.06 (ME6211C30 ± 2 %) | | | | | |
| NRF_PWR_EN | TP20 | 3.14 | > 2.8 (R12 pull-up, IO7 not driving yet) | | | | | |

4. **+3V1 must not exceed 3.23 V.** The ESP→nRF lines rely on it staying within the nRF's VDD + 0.3 V limit. If it is high, check R3 (220 Ω) and R4 (330 Ω).
5. Raise the limit to 500 mA, which covers WiFi transmit peaks.
6. Unplug the bench supply and plug in USB-C from a PC or a 5 V adapter. Check VBUS at TP1 > 4.75 V under load. If the source does not supply 5 V at all, check that the 5.1 k CC pull-downs R1/R2 are fitted.

## 3. ESP32-C3: USB, flashing, WiFi

1. Plug into a PC. The native USB-Serial/JTAG enumerates as **VID 303A, PID 1001** ("USB JTAG/serial debug unit"), shown as `/dev/ttyACM*` or a COM port.
   - [ ] Enumerates. If not: hold SW1 BOOT, tap SW2 RESET, release BOOT (ROM download mode), then check again.
   - [ ] Check the D+/D− orientation (IO18 = D−, IO19 = D+) if it never enumerates.
2. `esptool.py --chip esp32c3 --port /dev/ttyACM0 flash_id`. Expect an ESP32-C3 with 4 MB flash (MINI-1-N4).
3. Flash the locator firmware.
   - [ ] The UART0 boot log is on TP8 (TX) / TP9 (RX) at 115 200 baud if USB logging is not used.
4. WiFi:
   - [ ] Associates to the test AP; record the RSSI at 3 m from the AP.
   - [ ] D1 status LED works (IO2, active low).
5. Check that the firmware drives NRF_PWR_EN (IO7) high, then low then high (TP20, scope). Watch +3V0_RF (TP3) fall and rise.

## 4. nRF52833: SWD, then reflash through the ESP32

1. SWD probe (J-Link, or CMSIS-DAP such as a Pi Pico debugprobe) on:
   - TP14 SWDIO, TP15 SWDCLK, TP5 GND
   - VTref on TP3 (+3V0_RF)

   Use pogo pins or tack-soldered fine wires.
2. `nrfjprog --recover` (or `pyocd erase --chip -t nrf52833`), then flash **MCUboot + the AoA application**. The application must configure, as in `docs/pinout.md`:
   - UARTE0 on P0.05/P0.04/P0.00
   - the DFE GPIOs on P0.17/P0.15/P1.09/P0.11
   - LFCLK from the internal RC (no 32 kHz crystal)
3. [ ] The nRF answers on the UART link through the ESP32: version query/heartbeat at 1 Mbaud 8N1. Probe TP6/TP7 with a scope if not.
4. **Update from the ESP32** (the field path):
   - IO5 (NRF_BOOT, TP17) low
   - pulse IO7 (NRF_PWR_EN) low ≥ 10 ms, then high
   - MCUboot serial recovery starts; upload the image over MCUmgr/SMP through the ESP's UART1
   - release IO5 and power-cycle again
   - [ ] new image version reported

   Repeat once with a deliberately corrupt image: MCUboot must reject it and keep the old one.
5. [ ] With SWD disconnected, a power cycle via IO7 restarts the nRF. This is the only reset in the field; NRF_RESET (TP16) is for the bench only.

## 5. Crystal start-up and frequency error

1. Load the nRF Connect SDK `radio_test` sample (or DTM) and transmit an **unmodulated carrier at 2440 MHz**, 0 dBm.
   - Route it to the U.FL: lift L2, fit R17. Or simply put the SDR antenna near the board with the switch held on one element.
2. Measure the carrier with a **HackRF** (an RTL-SDR cannot tune 2.44 GHz). Use a 20 dB attenuator on the U.FL path.
3. Calibrate the SDR's own reference before trusting the number: the stock HackRF crystal is ±20 ppm (±49 kHz at 2.44 GHz). Measure a known carrier (GPS-disciplined source, or a known cellular downlink) and correct by its offset.
4. Accept **|offset| ≤ 40 ppm (≤ 98 kHz at 2440 MHz)**; BLE allows ±50 ppm in total. Expect a few ppm with C18/C19 = 12 pF for the 8 pF crystal.

| unit | measured carrier (MHz) | SDR correction (ppm) | offset (ppm) | pass |
|---|---|---|---|---|
| A | | | | |

5. Cold start: power-cycle 10 times; the HFXO must start every time (radio test does not report errors).

## 6. Antenna switch states

1. Test firmware that holds each pattern of the truth table statically (values 9, 7, 11, 4, 8, 6, 10, 5 for NW…W).
2. For each pattern, measure TP10–TP13: high 2.9–3.0 V (+3V0_RF), low < 0.1 V. Then probe the switch pins with a fine probe under the microscope:
   - U6 VC1 / VC2: SKY13575 control range 2.5–3.3 V, absolute maximum 3.3 V
   - one leaf's VCTL1 / VCTL2

| pattern | element | VC1 | VC2 | LEAF_A | LEAF_B | OK |
|---|---|---|---|---|---|---|
| 9 | NW | 1 | 0 | 0 | 1 | |
| 7 | N | 1 | 1 | 1 | 0 | |
| 11 | NE | 1 | 1 | 0 | 1 | |
| 4 | E | 0 | 0 | 1 | 0 | |
| 8 | SE | 0 | 0 | 0 | 1 | |
| 6 | S | 0 | 1 | 1 | 0 | |
| 10 | SW | 0 | 1 | 0 | 1 | |
| 5 | W | 1 | 0 | 1 | 0 | |

3. RF path check: transmit a carrier (section 5) and hold one pattern. A small probe antenna to the HackRF, placed 2 cm above each patch in turn, must read the selected patch **≥ 15 dB above** its neighbours. Any other ranking points to a swapped control line or a mis-oriented switch.
4. Switching speed: toggle two patterns at 1 µs and scope the RF envelope at the probe antenna (or the control pins). The RF must settle within 600 ns (SKY13575 500 ns maximum + SKY13351 100 ns).

## 7. Patch S11 with a NanoVNA, lid off and on

The patches have no connector. Measure through the switch tree from the U.FL:

- lift L2, which disconnects the nRF from RF_50
- fit R17 (0 Ω), so U.FL → R16 → root → leaf → patch
- power the board so the nRF holds a pattern (DFE GPIOs set as GPIOs by test firmware)

1. Calibrate the NanoVNA (SOL) at the end of the U.FL pigtail, 2.30–2.60 GHz, 201 points.
2. For each of the 8 patterns record |S11|: minimum frequency, the −10 dB band, and the worst value in 2.402–2.480 GHz. Do it **lid off**, then **lid on** (screws tightened).
3. What to compare. The path loss in front of the patch makes the return loss look better, by roughly twice the path loss:
   - root switch about 0.5 dB, leaf 0.35 dB, about 100 mm of 50 Ω GCPW
   - about 1.5–2 dB in total, round trip

   So **compare frequencies, not depths**:

| simulation (single patch, `sim/results/patch`) | S11 minimum | −10 dB band | worst in 2.402–2.480 GHz |
|---|---|---|---|
| lid on, PETG ε_r 2.8, 2.0 mm at 5.0 mm (`nominal_lid`) | −17.0 dB @ 2.476 GHz | 2.372–2.509 GHz | −13.9 dB |
| lid off (`nominal_nolid`) | −18.1 dB @ 2.482 GHz | 2.382–2.513 GHz | −12.2 dB |
| lid on, FR4 ε_r 4.2 / 4.6 instead of 4.4 | @ 2.528 / 2.427 GHz | | −6.9 / −6.3 dB |

   - Expect the lid to pull the minimum down by about 6 MHz.
   - The array simulation predicts every element's in-band S11 ≤ −13.7 dB.
   - Mutual coupling ≤ −21 dB.
   - Symmetric pairs (NW/SE, N/S, NE/SW, E/W) should read alike.
4. If every patch's minimum sits about 50 MHz off together, the FR4 permittivity differs from the 4.4 assumed: compare with the ε_r rows. The fix is a re-tune of L (patch length) in `sim/geom.py` for the next batch; this batch stays usable if the in-band worst stays below about −8 dB through the tree.
5. Restore: refit L2, remove R17.

## 8. First CTE data

1. Static tag (BLE CTE transmitter, connectionless or connection CTE as the firmware supports) at boresight, 2–3 m below the locator. Stream raw IQ to the server.
2. [ ] Reports arrive at the expected rate and the server counts no lost packets.
3. [ ] **IQ magnitudes**: per antenna, the mean |IQ| over 100 packets lies within ±6 dB of the 8-antenna mean (simulated gain spread at boresight < 1 dB). An antenna 15–20 dB down points to a switch fault (go back to section 6); the reference-period samples are the comparison.
4. [ ] **Phase stability**: remove the carrier frequency offset with the 8 µs reference samples. The per-antenna phase relative to antenna E should have a standard deviation **< 5°** over 1 minute with the tag static and people out of the room.

## 9. Calibration

Procedure, per unit:
1. Mount the unit as in service, lid on. Place the tag at **boresight**, directly below the array centre, 2–3 m away.
   - Avoid metal within 1 m of the path.
   - Dither the tag a few cm in a circle while recording, to average multipath.
2. Collect ≥ 1000 packets on each of ≥ 3 data channels spread across the band (e.g. 2404, 2440, 2478 MHz).
3. At boresight all eight elements see the same phase. The offset is therefore: offset_k = circular mean over packets of (phase_k − phase_E), per channel.
   - It includes the π flip of the four 180°-rotated patches (SE, S, SW, W).
   - It also includes residual path-length and switch differences.
4. Save as JSON on the server, keyed by the unit's ESP32 MAC:

```json
{
  "unit": "aa:bb:cc:dd:ee:ff",
  "date": "2027-01-15",
  "fw": {"esp": "1.0.0", "nrf": "1.0.0"},
  "elements": ["NW", "N", "NE", "E", "SE", "S", "SW", "W"],
  "pattern": [9, 7, 11, 4, 8, 6, 10, 5],
  "position_mm": [[-61.4, 61.4], [0, 61.4], [61.4, 61.4], [61.4, 0],
                  [61.4, -61.4], [0, -61.4], [-61.4, -61.4], [-61.4, 0]],
  "reference_element": "E",
  "phase_offset_deg": {"2404": [0, 0, 0, 0, 0, 0, 0, 0],
                       "2440": [0, 0, 0, 0, 0, 0, 0, 0],
                       "2478": [0, 0, 0, 0, 0, 0, 0, 0]},
  "amplitude_db": [0, 0, 0, 0, 0, 0, 0, 0],
  "phase_std_deg": [0, 0, 0, 0, 0, 0, 0, 0],
  "temperature_c": 22.0,
  "notes": "boresight 2.5 m, lid on"
}
```

   Interpolate linearly between channels. Simulated phase-centre offsets (0.6–5.9 mm, `sim/results/array/lid/summary.json`) can go into the array model as element positions; the boresight calibration does not see them.

## 10. Angle accuracy sweep (about 3 m)

1. Locator on the ceiling (or a 2.5 m mast, array facing down). Tag on a tripod.
2. Measure the true direction with a tape and plumb line or a laser distance meter: azimuth from the board +y axis, elevation from boresight.
3. Grid: azimuth 0–330° in 30° steps × off-boresight 0, 20, 40, 60°, at about 3 m slant range. Take ≥ 200 packets per point.
4. Record estimate vs truth; report mean error, RMS and 95th percentile per off-boresight ring. Repeat one ring with the lid off to see the lid's effect on calibration.

| off-boresight | n points | azimuth RMS (°) | elevation RMS (°) | 95th pct (°) |
|---|---|---|---|---|
| 0° | | | | |
| 20° | | | | |
| 40° | | | | |
| 60° | | | | |

## 11. Thermal soak and network behaviour (1 hour)

1. Unit closed, mounted as in service, streaming IQ continuously with the tag active, room at a stable temperature.
2. Every 10 min log:
   - case temperature over the tab
   - board temperature at U2 (AMS1117) and U4 (ESP32), with a thermocouple taped on before closing
   - ambient temperature
   - the nRF's die temperature (TEMP peripheral) if the firmware reports it

   Expect a U2 rise around 20 °C (0.24 W, notebook section 7) and the case < 10 °C above ambient.
3. Re-run the boresight phase measurement at 0, 30 and 60 min. Drift of the calibrated phases should stay **< 5°**; record it.
4. WiFi:
   - [ ] Throughput: the server receives every IQ report for the hour (sequence numbers, no gaps). Record the average and the peak data rate.
   - [ ] Reconnect: power-cycle the AP. The unit rejoins and resumes streaming within 30 s. Record whether reports during the outage were dropped or buffered, and how long that took.
   - [ ] Brown-out: run 5 min with a 2 m thin USB cable. VBUS at TP1 stays > 4.5 V during WiFi bursts (scope, AC-coupled).

## Sign-off

| unit | 1 visual | 2 power | 3 ESP | 4 nRF | 5 xtal | 6 switch | 7 S11 | 8 CTE | 9 cal | 10 sweep | 11 soak |
|---|---|---|---|---|---|---|---|---|---|---|---|
| A | | | | | | | | | | | |
| B | | | | | | | | | | | |
| C | | | | | | | | | | | |
| D | | | | | | | | | | | |
| E | | | | | | | | | | | |
