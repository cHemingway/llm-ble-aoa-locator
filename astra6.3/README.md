# Orbit 03 · Eight-element ceiling receiver

**Engineering prototype. Hold the five-unit order.** Open the [19-page review PDF](Orbit-review-03.pdf) and [the KiCad project](hardware/Orbit.kicad_pro). This revision puts the S3 module, regulator and switch tree on the component side in the space freed by omitting the centre patch. USB-C remains at the edge. A short manual RF jumper connects the module to J2. J3 accepts an external UART bridge. The two-piece enclosure covers the base receiver only.

## Revision 03

The [buck layout and LiteVNA map](bench.pdf) show the actual routing, pinout and component locations. See [calibration and tuning](docs/LiteVNA.md) for the standalone BOOT-button selector in software/vna, four-sweep shunt fitting and precautions. J2 accepts a U.FL plug after disconnecting U1. The shunt references are printed on the board. No extra connectors or fitted parts are needed.

## Review and release

* [Design effort and API cost analysis](docs/effort-and-cost.md) covers revisions 01 through 03.

* [Architecture](docs/ADR-002.md) and [bench software](software/README.md) describe the outstanding IQ timing, Wi-Fi recovery and packet tests. The host checks use synthetic signals. No device build, flashing, hardware synchronisation, rate or positioning demonstration is claimed.
* [RF design](docs/RF.md) explains the requested stack and model approximations. Confirm the 1.6 mm JLC04161H-7628 construction with the fabricator. The eight-port model clears −10 dB on all ports together from 2410 through 2470 MHz. A mesh change moved one minimum by 11 MHz. Revisit tuning on the confirmed stack, then measure a coupon and an assembled unit with its cover.
* [Fabrication and bring-up](docs/BUILD.md) accompanies hardware/fab. The five-unit budget is an estimate. Obtain Economic PCBA pricing, assembly review and current stock. See hardware/timing.csv for the corrected switch mapping. Do not reuse earlier tables.
* [Printing and mounting](mechanical/README.md) covers fit limits, cable trials and load checks. See drawings.pdf and mechanical/assembled.step.
* [RF plots](em/array.pdf), em/ring.s8p and em/manifold.npz accompany the twelve run folders. Each preserves inputs, log and reduced results. Solver field dumps are included. [Static calculations](analysis/Orbit.html) use this revision. Run marimo edit design.py from analysis for interactive use.

## Rebuild in a working copy

Generators overwrite edits. Use Debian KiCad 9.0.2, pcbnew, stock libraries and templates, g++, zip, Liberation Sans fonts and Poppler. For Python install NumPy, Matplotlib, SciPy, ReportLab, Pillow, Pint and Marimo 0.26.1. Use a separate Python 3.11 environment with openEMS 0.0.35, CSXCAD 0.6.2, their Python bindings, h5py and NumPy for the two solver commands. Ensure the native libraries and bindings are on the loader and Python paths. For the case use CadQuery 2.7 and Blender 4.3.2.

```sh
cd hardware
g++ -std=c++17 -O3 -shared -fPIC route.cpp -o route.so
export ROUTE="$PWD/route.so"
bash check && bash erc && bash export
/usr/bin/python3 geometry.py >geometry.txt
python3 costing.py
/usr/bin/python3 extract_copper.py
cd ..
python3 selector_audit.py
python3 software/vna/test.py >software/vna/test.log
python3 software/vna/host_test.py >software/vna/host.log
cd em
# Optional, expensive. Skip both commands to reuse the reduced data.
python3.11 replay.py
python3.11 extract.py
# Rebuild results, plots and host tests
bash post
cd ../mechanical
python3 case.py
blender -b -t 2 -P render.py
cd ../analysis
bash build
cd ..
python3 drawings.py
python3 overview.py
python3 bench.py
pdfunite overview.pdf bench.pdf drawings.pdf em/array.pdf hardware/schematic.pdf Orbit-review-03.pdf
python3 verify.py
```

The [verification record](verification.txt) checks stored outputs. Re-run KiCad and the solver independently after design changes. All 13 notebook cell outputs were exercised using app.run().

## Licensing

Original hardware and enclosure design files are offered under [CERN-OHL-P-2.0](https://ohwr.org/cern_ohl_p_v2.txt). Original software and generators are offered under GPL-3.0-or-later, see COPYING. Original documentation and numerical outputs are offered under CC BY 4.0. Third-party KiCad library materials retain their authors' CC BY-SA 4.0 terms and KiCad exception. Individual STEP headers include notices. See [KiCad library licensing](https://www.kicad.org/libraries/license/) and docs/sources.txt. Footprint edits include visibility settings, local paths, connector silk and keepout layer list. ESP-SDR is a separate GPL project. Its toolchain uses Espressif binary PHY components. The radio stack is not entirely open source. No warranty.
