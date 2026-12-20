# Orbit 03 • LiteVNA setup

Use [the copper map](../bench.pdf) page 2. J2 is a U.FL-R-SMT-1 receptacle on the receiver PCB. The other coax receptacle is on the module. **Connect the analyser to J2 only, with the jumper completely removed.** Use one SMA to U.FL 50 Ω pigtail with a genuine U.FL-compatible plug, mating SMA gender for your cable and a strain-relieved flexible lead. Do not use a smaller MHF4 plug. Disconnect at SMA during repeated rework. U.FL has limited mating life. Press straight down and lift with the correct tool.

## Static mode

Build the separate ESP-IDF 5.4+ project in software/vna, using an S3 toolchain.

```sh
idf.py set-target esp32s3
idf.py build
idf.py -p /dev/ttyACM0 flash monitor
```

Choose the enumerated USB port. This program uses static GPIO outputs, no RMT, no PHY startup and no transmission. Leave GPIO JTAG disconnected. The USB Serial/JTAG console prints the selection. With SW2 released, reset defaults to AE1 after startup. Tap and release BOOT (SW2) once for the next port. D2 flashes the element number, then goes dark. Let it finish and restart the sweep. Holding BOOT during reset enters the downloader. Before firmware configures GPIOs the pulldowns select AE6. Check switch control levels with a meter. A passive board without 3.3 V cannot make the requested selection. Optional fallback for the first AE6 measurement is holding EN low with the board powered and verifying all control inputs low. Never inject test power into the ESP module.

| Element | Location, component view with USB up | GPIO40 38 39 | Switch | Series DC block | Shunt |
|---|---|---|---|---|---|
| AE1 | top left | 010 | U4 RF3 | C1 | C6 |
| AE2 | top middle | 011 | U4 RF4 | C2 | C7 |
| AE3 | top right | 100 | U5 RF1 | C3 | C8 |
| AE4 | middle left | 001 | U4 RF2 | C4 | C9 |
| AE5 | middle right | 101 | U5 RF2 | C18 | C22 |
| AE6 | bottom left | 000 | U4 RF1 | C19 | C23 |
| AE7 | bottom middle | 111 | U5 RF4 | C20 | C24 |
| AE8 | bottom right | 110 | U5 RF3 | C21 | C25 |

## Measurement

1. Flash first, unplug power, remove the radio jumper and disable the optional bridge. Set LiteVNA CH0 / port 1 to S11, minimum convenient drive. A useful starting sweep is 2300–2600 MHz at 1 MHz spacing or finer. Use identical points on all sweeps. Perform a one-port open, short, load calibration at the end of the measurement lead. With SMA standards, the SMA-to-U.FL pigtail remains in the result. Check a good load and record a reconnection repeat. If a characterized pigtail two-port is available, de-embed it, or use appropriate U.FL standards at the board end. Port extension alone corrects delay only.
2. Connect J2. Power J1 with a suitable 5 V supply, verify the selected state and wait for the LED to stop. Keep the front cover, rear cable position, distance to ceiling, hands and other conductors consistent. Save a complex Touchstone .s1p per element. Log board, cover, switch state, calibration plane, date and parts fitted. Repeat the first sweep to estimate drift. Compare uncovered and installed separately.
3. A J2 sweep includes C5, U2, a bank link, U4 or U5, the branch DC block, shunt pad, line and patch. It is the useful system input match. Do not apply matching equations directly to J2 impedance as if it were measured at the shunt. Loss masks mismatch. Even two ideal matched 0.6 dB switches improve the apparent return loss by 2.4 dB round trip. Actual discontinuities can add ripple in either direction. The supplied S8P uses a different plane at the probes. Direct feed characterization needs a calibrated test coupon or fixture with the branch isolated and its feed line de-embedded. There is no dedicated connector at each patch.
4. Start with 22 pF series C0G parts and empty shunts. Switch-side DC blocking is required by Skyworks. Keep a capacitor in every series site. At 2440 MHz an ideal 22 pF series part contributes about −j3.0 Ω. Real 0402s can be above self-resonance. Use vendor RF models when available. Each shunt is on the antenna side of the series part, near the switch. The arm and ground via contribute parasitics. A shunt can take a high-Q capacitor or RF inductor of suitable land pattern. Confirm ground and DC isolation before fitting an inductor. Power off, disconnect the analyser and observe ESD precautions on every solder change.
5. Prefer a sparse experiment on one edge and one corner. For capacitive trials use the same part family and tolerances, e.g. DNP, 0.5 pF, 1.5 pF, and a separate 1.0 pF check. A 0.5 pF shunt is approximately −j130 Ω at 2440 MHz. These values are test points, not a stuffing recommendation. A near-open pad and good ground are particularly important for fractional-pF work. Compare the worst S11 over 2402–2480 MHz, including the end points. If performance worsens with capacitance, revert to DNP, try small RF inductors individually or vary the series capacitance and repeat. Shunts cannot guarantee bandwidth. A common frequency offset across all elements generally calls for changing the patch length in the next fabrication.
6. Recheck every state after tuning its neighbours. Repeat with the cover installed. Restore the U1 jumper with power off. Recalibrate relative amplitude and phase on the assembled receiver at each operating frequency. Match alone does not demonstrate efficiency, phase accuracy or positioning performance.

## Sweep comparison

From software/vna with NumPy installed, run the following using your own files for one port and a single fixed series value.

```sh
python3 fit.py 0=ae7_empty.s1p 0.5=ae7_05.s1p 1.5=ae7_15.s1p --check 1=ae7_10.s1p
python3 test.py
```

One or more sweeps give measured worst-band and minimum S11, using complex interpolation at band edges. With DNP and two distinct positive pF trials the script also interpolates trial capacitances at each frequency using S(C) = S(0) + aC/(1 + bC). This follows from a fixed linear network with one variable ideal shunt admittance. The use of nominal pF assumes a consistent package and parasitics. The script accepts increasing grids with spacing ≤1 MHz in 50 Ω RI, MA or dB/degree format. Use a fourth, independent sweep to check the fit. It rejects trial separation below 0.015 in complex S11 or holdout error above 0.03. These are provisional numerical safeguards, not LiteVNA accuracy specifications. Never mix branch states, series parts, calibration planes, inductors or mechanical setups in one fit. Verify predicted values by soldering and measuring. The test log is entirely synthetic.

The static C program has been checked against all eight schematic states by the host test. The host C mock also passed all eight states, button stepping, LED counts and wraparound. It has not been built with the target SDK or exercised on silicon.
