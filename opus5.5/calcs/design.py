import marimo

__generated_with = "0.26.1"
app = marimo.App(width="medium", app_title="BLE AoA locator - design calculations")


@app.cell
def _():
    import json
    import sys
    from pathlib import Path

    import marimo as mo
    import matplotlib.pyplot as plt
    import numpy as np

    HERE = Path(__file__).resolve().parent
    ROOT = HERE.parent
    sys.path.insert(0, str(HERE))
    sys.path.insert(0, str(ROOT / "sim"))
    import rfcalc as rf

    RES = ROOT / "sim" / "results"
    C0 = rf.C0
    BLE_LO, BLE_HI, BLE_MID = 2.402e9, 2.480e9, 2.441e9
    return BLE_HI, BLE_LO, BLE_MID, C0, RES, json, mo, np, plt, rf


@app.cell
def _(mo):
    mo.md(
        r"""
    # BLE Angle-of-Arrival locator: design calculations

    Ceiling-mounted 8-patch array (3x3 grid, centre empty), Bluetooth 5.1 CTE receiver,
    IQ samples streamed over WiFi (ESP32-C3-MINI-1). Everything here is reactive: move a
    slider and the dependent tables update. openEMS results are loaded from `sim/results/`
    when they exist (run `sim/run_queue.sh` to regenerate them).

    **Material assumptions (FR4, JLC 2-layer)**

    | quantity | value used | source |
    |---|---|---|
    | eps_r | 4.4 at 2.44 GHz (slider 4.2-4.7) | JLC capabilities page states "FR-4 dielectric constant 4.5 (2-layer)" with no frequency; JLC's FR4 page says "around 4.5 at 1 MHz" and its FAQ "4.2-4.8 at 1 MHz". Epoxy-glass eps_r falls by roughly 0.1-0.2 from 1 MHz to 2.4 GHz, hence 4.4 nominal. **Assumption, not measured.** |
    | tan d | 0.018 at 2.44 GHz | JLC FR4 page: "around 0.02 at 1 MHz". Typical FR4 is 0.015-0.02 at 1-3 GHz. **Assumption.** |
    | copper | 35 um (1 oz) outer | JLC default |
    | solder mask | Dk 3.8, >= 10 um | JLC impedance page; ignored in the calcs (lowers GCPW Z0 by ~1 ohm) |
    | lid | PETG eps_r 2.6-3.0, tan d 0.015 | brief; tan d assumed |
    """
    )
    return


@app.cell
def _(mo):
    er = mo.ui.slider(4.2, 4.7, 0.05, value=4.4, label="FR4 eps_r", show_value=True)
    tand = mo.ui.slider(0.010, 0.025, 0.001, value=0.018, label="FR4 tan d", show_value=True)
    f0 = mo.ui.slider(2.40e9, 2.48e9, 1e6, value=2.441e9, label="design frequency (Hz)", show_value=True)
    mo.hstack([er, tand, f0])
    return er, f0, tand


@app.cell
def _(mo):
    mo.md(r"""## 1. Patch dimensions (transmission-line model)""")
    return


@app.cell
def _(BLE_HI, BLE_LO, er, f0, mo, np, rf, tand):
    def _row(h):
        W = rf.patch_width(f0.value, er.value)
        L = rf.patch_length(f0.value, er.value, h, W)
        q = rf.patch_q_bandwidth(L, W, er.value, h, tand.value, f0.value, vswr=1.925)
        re = rf.patch_edge_resistance(L, W, f0.value)
        return dict(h=h, W=W, L=L, Redge=re, y0=rf.inset_depth(L, W, f0.value), **q)

    patch_rows = [_row(1.6), _row(2.0)]
    _need = (BLE_HI - BLE_LO) / f0.value
    _tbl = "| h (mm) | W (mm) | L (mm) | R_edge (ohm) | inset y0 (mm) | Q_rad | Q_d | Q_c | Q_t | rad. eff. | -10 dB BW (single-tuned) |\n|---|---|---|---|---|---|---|---|---|---|---|\n"
    for _r in patch_rows:
        _tbl += (f"| {_r['h']} | {_r['W']:.2f} | {_r['L']:.2f} | {_r['Redge']:.0f} | {_r['y0']:.2f} | {_r['Qrad']:.0f} | "
                 f"{_r['Qd']:.0f} | {_r['Qc']:.0f} | {_r['Qt']:.1f} | {100*_r['eff']:.0f} % | "
                 f"{_r['BW']*f0.value/1e6:.0f} MHz ({100*_r['BW']:.2f} %) |\n")
    mo.md(
        _tbl
        + f"\nBLE needs {(BLE_HI-BLE_LO)/1e6:.0f} MHz = {100*_need:.2f} % for S11 < -10 dB (VSWR 1.925). "
        "Q_rad uses the Jackson-Alexopoulos closed form, Q_d = 1/tan d. "
        "**A single-tuned FR4 patch does not cover the band on either thickness**, and the eps_r "
        "tolerance moves the resonance by more than the bandwidth (next plot). openEMS agrees: "
        "2.0 mm, single-tuned, gave about 64 MHz -10 dB bandwidth (early, coarser mesh). The fix used here is a "
        "**shorted shunt stub on each feed (double-tuned match)**, see section 2. With the stub, 1.6 mm "
        "meets the spec in openEMS, so the board stays at **1.6 mm**: JLC Economic PCBA only accepts "
        "0.8-1.6 mm boards, and a 2.0 mm board would need Standard PCBA (about +$47 per order, section 8)."
    )
    return (patch_rows,)


@app.cell
def _(BLE_HI, BLE_LO, np, patch_rows, plt, rf):
    # resonance of the *fixed* nominal geometry (designed at eps_r 4.4) as eps_r varies
    _fig, _ax = plt.subplots(1, 1, figsize=(7, 3.2))
    _ers = np.linspace(4.2, 4.7, 26)
    for _r in patch_rows:
        _fr = [rf.patch_resonance(_r["L"], _r["W"], e, _r["h"]) for e in _ers]
        _ax.plot(_ers, np.array(_fr) / 1e9, label=f"h = {_r['h']} mm (L={_r['L']:.2f})")
    _ax.axhspan(BLE_LO / 1e9, BLE_HI / 1e9, color="tab:green", alpha=0.15, label="BLE")
    _ax.set_xlabel("actual eps_r"); _ax.set_ylabel("resonance (GHz)")
    _ax.set_title("Sensitivity of a fixed patch to eps_r (TL model)"); _ax.grid(alpha=0.3); _ax.legend(fontsize=8)
    _fig.tight_layout()
    _fig
    return


@app.cell
def _(mo):
    mo.md(
        r"""
    ## 2. openEMS results for the single patch (with lid)

    Final geometry: 1.6 mm FR4, L = 28.42 mm, W = 37.4 mm, inset 11.2 mm, notch gap 1.0 mm,
    50 ohm GCPW feed 41.6 mm long, shorted stub 31.54 mm long (4 + 27.54 mm legs) joined 28.88 mm
    from the patch edge (`sim/geom.py: Params`). An earlier 2.0 mm design and the first 1.6 mm tuning
    were done on a mesh that turned out not to be converged (z cells above the copper too coarse);
    those runs are kept in `sim/results/superseded_coarse_z/` and not used here.
    The stub was designed with `sim/match.py` (circuit model fitted to openEMS impedance data,
    then calibrated against one openEMS run with the stub) and verified in openEMS.
    """
    )
    return


@app.cell
def _(BLE_HI, BLE_LO, RES, json, mo, np, plt):
    def load_patch(name):
        _d = RES / "patch" / name
        if not (_d / "result.npz").exists():
            return None
        return dict(np.load(_d / "result.npz")), json.load(open(_d / "meta.json"))

    _runs = [("nominal_lid", "nominal, lid"), ("nominal_nolid", "nominal, no lid"),
             ("er42_lid", "eps_r 4.2"), ("er46_lid", "eps_r 4.6"), ("h14_lid", "h 1.44 mm (-10 %)"),
             ("h18_lid", "h 1.76 mm (+10 %)"), ("lider26", "lid eps_r 2.6"), ("lider30", "lid eps_r 3.0"),
             ("conv07_lid", "finer mesh (x0.7)"), ("conv05_lid", "finer mesh (x0.5, edge 0.225)")]
    _fig, _ax = plt.subplots(figsize=(8, 4))
    _rows = "| run | worst S11 2402-2480 | -10 dB band | f(min S11) | realised gain | total eff. | runtime |\n|---|---|---|---|---|---|---|\n"
    patch_results = {}
    for _n, _lbl in _runs:
        _r = load_patch(_n)
        if _r is None:
            _rows += f"| {_lbl} | *not run yet* | | | | | |\n"
            continue
        _d, _m = _r
        patch_results[_n] = _r
        _s = 20 * np.log10(np.abs(_d["s11"]))
        _ax.plot(_d["f"] / 1e9, _s, label=_lbl, lw=2 if _n == "nominal_lid" else 1)
        _ok = _s < -10
        _band = (_d["f"] >= BLE_LO) & (_d["f"] <= BLE_HI)
        _lo = _d["f"][_ok][0] / 1e9 if _ok.any() else float("nan")
        _hi = _d["f"][_ok][-1] / 1e9 if _ok.any() else float("nan")
        _g = _m.get("G_realised_max_dBi")
        _e = _m.get("eff_total")
        _rows += (f"| {_lbl} | {_s[_band].max():.1f} dB | {_lo:.3f}-{_hi:.3f} GHz | {_m['f_min_s11']/1e9:.3f} GHz | "
                  f"{'' if _g is None else ' / '.join(f'{x:.1f}' for x in _g)} | "
                  f"{'' if _e is None else ' / '.join(f'{100*x:.0f}%' for x in _e)} | {_m['runtime_s']/60:.1f} min |\n")
    _ax.axvspan(BLE_LO / 1e9, BLE_HI / 1e9, color="tab:green", alpha=0.12)
    _ax.axhline(-10, color="k", lw=0.8, ls="--")
    _ax.set_xlabel("GHz"); _ax.set_ylabel("S11 (dB)"); _ax.grid(alpha=0.3); _ax.legend(fontsize=7, ncol=2)
    _ax.set_ylim(-35, 0); _fig.tight_layout()
    mo.vstack([_fig, mo.md(_rows + "\nGain and efficiency columns are at 2402 / 2441 / 2480 MHz, referenced to the "
                           "incident power at the switch-side end of the feed (includes feed + stub loss and mismatch).")])
    return (patch_results,)


@app.cell
def _(RES, json, mo, np):
    _f = RES / "array" / "lid" / "summary.json"
    if not _f.exists():
        _out = mo.md("Array results not found: run `sim/run_queue.sh` then `python sim/assemble_array.py lid`.")
    else:
        _s = json.load(open(_f))
        _el = _s["elements"]
        _rows = "| element | worst S_ii 2402-2480 (dB) | boresight realised gain 2402/2441/2480 (dBi) | phase centre offset from patch centre at 2441 (x, y mm) | phase-fit rms over +-40 deg (deg) |\n|---|---|---|---|---|\n"
        for _e in _el:
            _g = " / ".join(f"{v:.1f}" for v in _s["boresight_realised_gain_dbi"][_e])
            _pc = _s["phase_centre_offset_xy_mm"][_e][1]
            _rows += f"| {_e} | {_s['Sii_worst_band_db'][_e]:.1f} | {_g} | ({_pc[0]:+.1f}, {_pc[1]:+.1f}) | {_s['phase_centre_fit_rms_deg'][_e][1]:.1f} |\n"
        _c = sorted(_s["coupling_worst_band_db"].items(), key=lambda kv: -kv[1])
        _rows2 = "| pair | worst in-band coupling (dB) |\n|---|---|\n" + "".join(f"| {k} | {v:.1f} |\n" for k, v in _c[:8])
        _out = mo.md(
            "### Full 8-element array (lid fitted, real feeds and stubs)\n\n" + _rows +
            f"\nStrongest couplings (all 28 pairs are in `sim/results/array/lid/array.s8p`; reciprocity check "
            f"max |Sij - Sji| = {_s['reciprocity_max_abs_diff']:.4f}):\n\n" + _rows2 +
            f"\nAcceptance: neighbour coupling < -15 dB: **{'met' if _c[0][1] < -15 else 'NOT met'}** "
            f"(worst {_c[0][1]:.1f} dB). Element return loss < -10 dB in 2402-2480 MHz: "
            f"**{'met' if max(_s['Sii_worst_band_db'].values()) < -10 else 'NOT met'}** "
            f"(worst {max(_s['Sii_worst_band_db'].values()):.1f} dB). "
            "Phase centres are offset from the patch centres (table); the server should use the embedded patterns "
            "(`embedded_patterns.npz`, complex E_theta/E_phi referenced to the array centre) as the "
            "steering vectors rather than ideal point sources."
        )
    _out
    return


@app.cell
def _(mo):
    mo.md(r"""## 3. Feed line geometry (GCPW)""")
    return


@app.cell
def _(er, mo, rf):
    _rows = "| h | s (gap) | w | Z0 closed-form (Gupta t-corr.) | Z0 2-D solver, t = 35 um | eps_eff (2-D) | Z0 2-D, t = 0 (what FDTD sees) |\n|---|---|---|---|---|---|---|\n"
    for _h, _w in ((2.0, 1.60), (1.6, 1.48)):
        _zc, _ = rf.gcpw_z0(_w, 0.30, _h, er.value, t=0.035)
        _z, _ee = rf.gcpw_fd(_w, 0.30, _h, er.value, gw=3.0, t=0.035, nx_fine=0.01)
        _z0, _ = rf.gcpw_fd(_w, 0.30, _h, er.value, gw=3.0, t=0.0, nx_fine=0.01)
        _rows += f"| {_h} | 0.30 | {_w:.2f} | {_zc:.1f} | {_z:.1f} | {_ee:.3f} | {_z0:.1f} |\n"
    feed_w, feed_s, feed_eeff = 1.48, 0.30, rf.gcpw_fd(1.48, 0.30, 1.6, er.value, gw=3.0, t=0.035, nx_fine=0.01)[1]
    mo.md(
        _rows
        + "\n**Chosen: grounded CPW, w = 1.48 mm, s = 0.30 mm, 1.6 mm FR4**, via fence on both sides at 1.79 mm "
        "from the centre line, pitch <= 2.5 mm. The 2-D finite-difference solver (`rfcalc.gcpw_fd`) agrees "
        "with the closed form at t = 0 and with Hammerstad for microstrip; the Gupta thickness correction "
        "over-corrects for this narrow gap, so the 2-D solver is the reference. openEMS (zero-thickness "
        "copper) thru-line runs are in `sim/results/line/`; their port-extracted Z0 reads high (about "
        "60 ohm) while S11 of the 60 mm line stays below -19 dB, so the extraction, not the line, is off. "
        "The 0.3 mm gap is >= 2x JLC's 0.127 mm minimum; etch tolerance moves Z0 by about +-2 ohm."
    )
    return feed_eeff, feed_s, feed_w


@app.cell
def _(mo):
    mo.md(r"""## 4. Array geometry, ambiguity and feed lengths""")
    return


@app.cell
def _(mo):
    pitch = mo.ui.slider(55.0, 66.0, 0.1, value=61.4, label="element pitch (mm)", show_value=True)
    pitch
    return (pitch,)


@app.cell
def _(BLE_HI, BLE_LO, BLE_MID, C0, feed_eeff, mo, np, pitch):
    import geom as _geom
    from dataclasses import replace as _replace

    _p = _replace(_geom.Params(), pitch=pitch.value)
    array_lay = _geom.array_layout(_p)
    _rows = "| element | x (mm) | y (mm) | fed from | feed length (mm) | electrical length 2402 / 2441 / 2480 MHz (deg) | constant offset |\n|---|---|---|---|---|---|---|\n"
    _L = array_lay.path_lengths()
    for _n, _cx, _cy, _rot in array_lay.patches:
        _el = [360 * _L[_n] * 1e-3 * np.sqrt(feed_eeff) * f / C0 for f in (BLE_LO, BLE_MID, BLE_HI)]
        _rows += (f"| {_n} | {_cx:.1f} | {_cy:.1f} | {'-y edge' if _rot == 0 else '+y edge'} | {_L[_n]:.2f} | "
                  f"{' / '.join(f'{e:.1f}' for e in _el)} | {'0' if _rot == 0 else '180 deg'} |\n")
    _spread = max(_L.values()) - min(_L.values())
    _lam = [C0 / f * 1e3 for f in (BLE_LO, BLE_MID, BLE_HI)]
    _amb = ""
    for f, lam in zip((BLE_LO, BLE_MID, BLE_HI), _lam):
        d_l = pitch.value / lam
        th = np.degrees(np.arcsin(min(1.0, 1 / d_l - 1))) if d_l > 0.5 else 90.0
        _amb += f"| {f/1e6:.0f} | {lam:.1f} | {d_l:.3f} | {360*pitch.value/lam:.1f} | {360/lam:.3f} | {'none' if d_l <= 0.5 else f'> {th:.1f} deg off boresight (along x or y)'} |\n"
    mo.md(
        f"Elements on a {pitch.value:.1f} mm grid; feed lengths are identical by construction "
        f"(spread {_spread:.3f} mm, i.e. {360*_spread*1e-3*np.sqrt(feed_eeff)*BLE_HI/C0:.2f} deg; target +-5 deg). "
        "The four elements fed from their +y edge (SE, S, SW, W) have a 180 deg offset that the server "
        "must add (or that calibration absorbs). Lengths are from the leaf-switch output to the patch edge; "
        "the switch tree itself is symmetric (H-tree) in layout.\n\n" + _rows +
        "\n**Ambiguity / grating lobes**\n\n| f (MHz) | lambda (mm) | d/lambda | phase across one pitch at endfire (deg) | phase per mm (deg/mm) | ambiguous region |\n|---|---|---|---|---|---|\n"
        + _amb +
        "\nAt 61.4 mm the spacing is lambda/2 at 2441 MHz, so above 2441 MHz arrivals more than ~76 deg off "
        "boresight along an array axis alias. The patch gain there is >10 dB below boresight, and for a "
        "ceiling unit at 3 m that is a tag > 12 m away horizontally. A pitch of 60.4 mm (lambda/2 at 2480) "
        "removes it entirely but needs the array re-simulated; kept at 61.4 mm for v1."
    )
    return (array_lay,)


@app.cell
def _(mo):
    mo.md(r"""## 5. CTE timing and RF switch""")
    return


@app.cell
def _(mo):
    slot = mo.ui.dropdown({"1 us": 1.0, "2 us": 2.0}, value="2 us", label="switch/sample slot")
    cte_len = mo.ui.slider(16, 160, 8, value=160, label="CTE length (us)", show_value=True)
    mo.hstack([slot, cte_len])
    return cte_len, slot


@app.cell
def _(cte_len, mo, slot):
    _s = slot.value
    _n_ref = 8                                    # reference period: 8 us, 1 sample/us on the reference antenna
    _n_slots = int((cte_len.value - 4 - 8) // (2 * _s))  # switch+sample pairs after guard + reference
    _per_ant = _n_slots / 8
    # sample window inside the sample slot (TI TIDA-029 section 2.2)
    _win = (0.125, 0.875) if _s == 1.0 else (1.125, 1.875)
    switches = {
        "SKY13418-485LF (SP8T, as briefed)": (1.5, 2.2, "datasheet 201712F Table 3: tON 50% ctl -> 90% RF"),
        "SKY13351-378LF (SPDT, 3-level tree)": (0.100, None, "datasheet: on/off 50% VCTL -> 90/10% RF, typ only"),
        "SKY13575-639LF (SP4T, 2-level tree root/leaf)": (0.400, 0.500, "datasheet: 50% CTL -> 90% RF"),
        "HMC241AQS16 (SP4T, 5 V GaAs)": (0.150, None, "datasheet: tON 50% CTL -> 10/90% RF, typ only"),
    }
    _rows = "| switch | tON typ | tON max | time from switch-slot start to sample-window start | margin (typ) | margin (max) |\n|---|---|---|---|---|---|\n"
    _t_avail = _s + _win[0]
    for _k, (_ty, _mx, _src) in switches.items():
        _rows += (f"| {_k} | {_ty:.2f} us | {'n/a' if _mx is None else f'{_mx:.2f} us'} | {_t_avail:.3f} us | "
                  f"{_t_avail - _ty:+.2f} us | {'n/a' if _mx is None else f'{_t_avail - _mx:+.2f} us'} |\n")
    mo.md(
        f"CTE = 4 us guard + 8 us reference + switch/sample pairs. With {_s:.0f} us slots and a "
        f"{cte_len.value} us CTE: **{_n_ref} reference samples + {_n_slots} switched samples "
        f"= {_per_ant:.2f} samples per antenna per CTE** (8 antennas).\n\n"
        "The switch must settle within the switch slot; the radio samples in the window "
        f"{_win[0]}-{_win[1]} us into the following sample slot.\n\n" + _rows +
        "\n**SKY13418**: typical fits 2 us slots, the datasheet maximum (2.2 us, and only to 90 % RF power, "
        "phase settling unspecified) overruns the switch slot; it cannot do 1 us slots. Its control inputs "
        "are rated 2.7 V max (3.0 V abs. max), so 3.3 V GPIO would also need level shifting. The 2022 arXiv "
        "study with this switch (2204.12188) discarded 5 of 8 samples per antenna period because of switching "
        "transients. **Recommendation: a 3-level tree of 7x SKY13351-378LF** (GaAs SPDT, 100 ns, 1.8-5 V "
        "control, 0.35 dB typ IL each, LCSC C129189). Each level is driven directly by a GPIO pair "
        "(V1/V2 complementary), 6 lines total, from the radio's antenna-switch pattern. Works for 1 us and 2 us slots."
    )
    return


@app.cell
def _(mo):
    mo.md(r"""## 6. Link budget""")
    return


@app.cell
def _(mo):
    ptx = mo.ui.slider(-20, 8, 1, value=0, label="tag TX power (dBm)", show_value=True)
    gtag = mo.ui.slider(-10, 3, 0.5, value=-2, label="tag antenna gain (dBi)", show_value=True)
    n_exp = mo.ui.slider(2.0, 4.0, 0.1, value=3.0, label="indoor path-loss exponent beyond 1 m", show_value=True)
    extra = mo.ui.slider(0, 20, 1, value=6, label="extra margin (body, walls) dB", show_value=True)
    snr_req = mo.ui.slider(5, 30, 1, value=20, label="SNR needed for good IQ (dB)", show_value=True)
    mo.vstack([mo.hstack([ptx, gtag, n_exp]), mo.hstack([extra, snr_req])])
    return extra, gtag, n_exp, ptx, snr_req


@app.cell
def _(BLE_MID, C0, extra, gtag, mo, n_exp, np, patch_results, ptx, snr_req):
    _g_bs = 3.0
    _src = "assumed 3 dBi (no openEMS result loaded)"
    if "nominal_lid" in patch_results:
        _g_bs = float(patch_results["nominal_lid"][1]["G_realised_max_dBi"][1])
        _src = "openEMS realised gain at 2441 MHz (includes feed, stub, mismatch)"
    _l_sw = 3 * 0.35 + 0.1                       # three SPDT levels + DC blocks
    _nf = 6.0
    _noise = -174 + 10 * np.log10(1e6) + _nf      # 1 MHz noise bandwidth
    _sens = {"EFR32BG22 (1 Mbps, datasheet value from memory, UNVERIFIED)": -98.9, "nRF52833 (1 Mbps, datasheet value from memory, UNVERIFIED)": -95.0}
    _fspl1 = 20 * np.log10(4 * np.pi * 1.0 / (C0 / BLE_MID))
    def _range(prx_min, g_off):
        budget = ptx.value + gtag.value + _g_bs + g_off - _l_sw - extra.value - prx_min
        return 10 ** ((budget - _fspl1) / (10 * n_exp.value)) if budget > _fspl1 else 10 ** ((budget - _fspl1) / 20)
    _rows = "| receiver limit | P_rx min (dBm) | range at boresight (m) | range 60 deg off boresight (patch ~ -6 dB) (m) |\n|---|---|---|---|\n"
    for _k, _v in _sens.items():
        _rows += f"| {_k} sensitivity | {_v:.1f} | {_range(_v, 0):.0f} | {_range(_v, -6):.0f} |\n"
    _q = _noise + snr_req.value
    _rows += f"| AoA quality (noise {_noise:.0f} dBm + {snr_req.value} dB SNR) | {_q:.0f} | {_range(_q, 0):.0f} | {_range(_q, -6):.0f} |\n"
    mo.md(
        f"Receive gain {_g_bs:.1f} dBi ({_src}); switch tree {_l_sw:.2f} dB; free space to 1 m "
        f"({_fspl1:.1f} dB), then exponent {n_exp.value}. Noise figure {_nf} dB assumed.\n\n" + _rows +
        "\nThe -6 dB at 60 deg is a typical patch value; replace with the embedded pattern from the array sim."
    )
    return


@app.cell
def _(mo):
    mo.md(r"""## 7. Power and regulator""")
    return


@app.cell
def _(mo):
    vin = mo.ui.slider(4.4, 5.5, 0.05, value=5.0, label="USB VBUS (V)", show_value=True)
    theta_ja = mo.ui.slider(40, 150, 5, value=90, label="LDO theta_JA (C/W, SOT-223 on 2-layer)", show_value=True)
    mo.hstack([vin, theta_ja])
    return theta_ja, vin


@app.cell
def _(mo, theta_ja, vin):
    loads = [  # (name, typical mA, peak mA, source)
        ("ESP32-C3-MINI-1 WiFi TX burst (802.11b, +20 dBm)", 0, 350, "Espressif MINI-1 datasheet: 350 mA peak; UNVERIFIED revision"),
        ("ESP32-C3 average while streaming (assumed ~20 % TX duty)", 120, 0, "estimate"),
        ("AoA radio RX + CPU (EFR32BG22 ~3.6 mA RX; nRF52833 ~6 mA)", 8, 12, "datasheets, rounded up"),
        ("7x SKY13351 (5 uA each) + pull-ups", 0.1, 0.1, "datasheet"),
        ("LED (1x, 2 mA)", 2, 2, "design"),
        ("LDO quiescent (AMS1117)", 5, 5, "datasheet typ 5 mA"),
    ]
    _typ = sum(l[1] for l in loads)
    _peak = 350 + 8 + 0.1 + 2 + 5
    _vout = 3.3
    _p_typ = (vin.value - _vout) * _typ / 1e3
    _p_peak = (vin.value - _vout) * _peak / 1e3
    _drop_ok = vin.value - 0.25 - _vout  # 0.25 V cable/connector allowance
    _rows = "| load | typ (mA) | peak (mA) | source |\n|---|---|---|---|\n" + "".join(
        f"| {n} | {t} | {p} | {s} |\n" for n, t, p, s in loads)
    mo.md(
        _rows
        + f"\n**3.3 V rail: {_typ:.0f} mA typical, {_peak:.0f} mA peak.** 5 V rail: the same (LDO pass-through) "
        f"= {5*_typ/1e3:.2f} W from USB typical.\n\n"
        f"AMS1117-3.3 (LCSC C6186, Basic part): dissipation {_p_typ:.2f} W typical -> "
        f"junction rise {_p_typ*theta_ja.value:.0f} C; WiFi bursts {_p_peak:.2f} W for ms-scale bursts "
        f"(thermal time constant of SOT-223 is seconds, so the average dominates). "
        f"Headroom at the LDO input after 0.25 V cable drop: {_drop_ok:.2f} V vs ~1.0 V dropout at 0.35 A: "
        f"{'OK' if _drop_ok > 1.0 else 'MARGINAL'}.\n\n"
        "**LDO chosen over a buck:** 0.25 W saved is irrelevant on USB power, an LDO adds no switching spurs "
        "next to a 2.4 GHz receiver, it is a JLC Basic part, and it needs 2 capacitors. "
        "Total heat in the case is < 1 W, so the enclosure needs no ventilation (surface ~0.08 m^2, "
        "natural convection ~5 W/m^2K -> < 3 C internal rise)."
    )
    return


@app.cell
def _(mo):
    mo.md(
        r"""
    ## 8. Cost model (5 units)

    Prices from the JLCPCB parts API on **2026-12-19** ("checked") or estimates ("EST"). Quantities
    are per unit; the price tier is chosen for the total over 5 units. JLC fees from
    jlcpcb.com/help/article/pcb-assembly-price (updated 2026-10-22), Economic PCBA: setup $8.18
    per assembled design, stencil $1.53, $3.07 feeder loading per unique Extended part, $0.0016 per
    joint. Economic PCBA accepts 0.8-1.6 mm boards only; the 2.0 mm row uses Standard PCBA
    (setup $25.56, stencil $8.21, $1.53 feeder loading on every unique part, 2 fixtures $16.42,
    packing ~$0.5). The FAQ page (Sep 2026) quotes slightly older figures ($8 / $1.50 / $3 / $0.0017).
    PCB fabrication, shipping and
    import VAT are **estimates**; check the instant quote before ordering.
    """
    )
    return


@app.cell
def _(mo):
    variant = mo.ui.dropdown(["single board", "two boards"], value="single board", label="build")
    chip = mo.ui.dropdown(["EFR32BG22", "nRF52833"], value="nRF52833", label="AoA radio (chosen: nRF52833)")
    ship = mo.ui.slider(10, 60, 1, value=30, label="shipping DHL (USD, EST)", show_value=True)
    vat = mo.ui.slider(0, 25, 1, value=20, label="UK import VAT %", show_value=True)
    mo.hstack([variant, chip, ship, vat])
    return chip, ship, variant, vat


@app.cell
def _():
    N_UNITS = 5
    # (item, qty per unit, LCSC, lib, [(min_qty, price)], board, status, joints per part)
    # board: ant = antenna board, low = lower board, both = split across boards, hdr = only for two boards
    BOM = [
        ("EFR32BG22C224F512IM32", 1, "C3606807", "ext", [(1, 3.2481), (10, 2.8394), (30, 2.5838)], "ant", "checked", 33),
        ("nRF52833-QDAA", 1, "C3007767", "ext", [(1, 4.8794), (10, 4.7003), (30, 4.5945)], "ant", "checked", 41),
        ("SKY13351-378LF SPDT", 7, "C129189", "ext", [(1, 0.705), (10, 0.5862), (30, 0.5275), (100, 0.4689)], "ant", "checked", 7),
        ("38.4 MHz crystal 2016 (TZ3398B) [EFR32]", 1, "C498202", "ext", [(1, 0.2283), (50, 0.1845)], "ant", "checked", 4),
        ("32 MHz crystal 2016 (X201632MMB4SI) [nRF]", 1, "C383840", "ext", [(1, 0.1083), (50, 0.0885)], "ant", "checked", 4),
        ("10 pF C0G 0402 (DC blocks, RF)", 16, "C32949", "basic", [(1, 0.0049)], "ant", "checked", 2),
        ("100 nF 0402", 12, "C1525", "basic", [(1, 0.0029)], "ant", "checked", 2),
        ("1 uF 0402", 4, "C52923", "basic", [(1, 0.0043)], "ant", "checked", 2),
        ("10 uF 0603", 4, "C19702", "basic", [(1, 0.0098)], "both", "checked", 2),
        ("RF match L/C 0402 (2-3 parts, values TBD)", 3, "TBD", "ext", [(1, 0.02)], "ant", "EST", 2),
        ("0R 0402 (RF select, U.FL path DNP)", 2, "C17168", "basic", [(1, 0.001)], "ant", "checked", 2),
        ("U.FL receptacle (GT-RF1125A-01G)", 1, "C5299419", "ext", [(1, 0.0394)], "ant", "checked", 3),
        ("10k / 5.1k / misc 0402 resistors", 10, "C25744", "basic", [(1, 0.0009)], "both", "checked", 2),
        ("ESP32-C3-MINI-1-N4", 1, "C2838502", "ext", [(1, 3.1097), (10, 2.7466)], "low", "checked", 61),
        ("AMS1117-3.3 SOT-223", 1, "C6186", "basic", [(1, 0.2003)], "low", "checked", 4),
        ("USBLC6-2SC6 ESD", 1, "C7519", "ext", [(1, 0.1614)], "low", "checked", 6),
        ("USB-C 16P TYPE-C-31-M-12", 1, "C165948", "ext", [(1, 0.186)], "low", "checked", 20),
        ("Tactile switch TS-1187A (boot, reset)", 2, "C318884", "basic", [(1, 0.0196)], "low", "checked", 4),
        ("LED 0603 red KT-0603R", 1, "C2286", "basic", [(1, 0.0076)], "low", "checked", 2),
        ("2.54 mm header 1x40 (cut, hand-soldered) [two-board only]", 1, "C2337", "thru", [(1, 0.1635)], "hdr", "checked", 0),
    ]
    PCB_EST = {"ant": 32.0, "low": 6.0}   # USD for 5 boards: 188x180 mm 2-layer 2.0 mm; 60x55 mm 2-layer. ESTIMATES

    def cost_model(two, chip, ship, vat_pct, n=N_UNITS, standard_ant=False):
        """Return (lines, summary) for a build variant."""
        def price(tiers, q):
            p = tiers[0][1]
            for mq, pr in tiers:
                if q >= mq:
                    p = pr
            return p
        skip = "nRF52833" if chip == "EFR32BG22" else "EFR32BG22"
        skipx = "[nRF]" if chip == "EFR32BG22" else "[EFR32]"
        lines, parts = [], 0.0
        joints = {"ant": 0, "low": 0}
        ext = {"ant": set(), "low": set()}
        uniq = {"ant": set(), "low": set()}
        for name, q, code, lib, tiers, board, status, j in BOM:
            if name.startswith(skip) or skipx in name or (board == "hdr" and not two):
                continue
            tq = q * n
            bq = max(tq, 20) if lib == "basic" else tq      # JLC minimum placement qty for small Basic parts
            c = price(tiers, bq) * bq
            parts += c
            brd = "ant" if (board in ("ant", "both") or not two) else "low"
            if board == "both" and two:
                joints["low"] += j * q // 2
                joints["ant"] += j * q - j * q // 2
                if lib == "ext":
                    ext["low"].add(code)
            elif board != "hdr":
                joints[brd] += j * q
            if lib == "ext":
                ext[brd].add(code)
            if lib != "thru":
                uniq[brd].add(code)
            lines.append((name, q, code, lib, status, c))
        boards = ["ant", "low"] if two else ["ant"]
        s = dict(parts=parts, setup=8.18 * len(boards), stencil=1.53 * len(boards),
                 ext_n=sum(len(ext[b]) for b in boards), joints_n=sum(joints[b] for b in boards),
                 pcb=sum(PCB_EST[b] for b in boards), ship=ship + (3 if two else 0))
        s["ext"] = 3.07 * s["ext_n"]
        if standard_ant:   # antenna board on Standard PCBA (needed for a 2.0 mm board)
            s["setup"] += 25.56 - 8.18
            s["stencil"] += 8.21 - 1.53
            s["ext"] += 1.53 * len(uniq["ant"]) - 3.07 * len(ext["ant"]) + 16.42 + 0.5
            s["pcb"] += 5.0          # EST: 2.0 mm thickness option
        s["joints"] = 0.0016 * n * s["joints_n"]
        s["sub"] = s["parts"] + s["setup"] + s["stencil"] + s["ext"] + s["joints"] + s["pcb"]
        s["vat"] = (s["sub"] + s["ship"]) * vat_pct / 100
        s["total"] = s["sub"] + s["ship"] + s["vat"]
        s["unit"] = s["total"] / n
        return lines, s
    return (cost_model,)


@app.cell
def _(chip, cost_model, mo, ship, variant, vat):
    _two = variant.value == "two boards"
    _lines, _s = cost_model(_two, chip.value, ship.value, vat.value)
    cost_per_unit = _s["unit"]
    _t = "| line | qty/unit | LCSC | lib | price | 5-unit cost (USD) |\n|---|---|---|---|---|---|\n"
    for name, q, code, lib, status, c in _lines:
        _t += f"| {name} | {q} | {code} | {lib} | {status} | {c:.2f} |\n"
    _t += (f"| PCB fabrication ({'2 designs' if _two else '1 design'}, 5 each) | | | | EST | {_s['pcb']:.2f} |\n"
           f"| JLC setup fee | | | | checked (price page) | {_s['setup']:.2f} |\n"
           f"| stencil | | | | checked (price page) | {_s['stencil']:.2f} |\n"
           f"| Extended-part loading ({_s['ext_n']} unique x $3.07) | | | | checked (price page) | {_s['ext']:.2f} |\n"
           f"| SMT joints ({_s['joints_n']}/set x5 x $0.0016) | | | | checked (price page) | {_s['joints']:.2f} |\n"
           f"| shipping | | | | EST | {_s['ship']:.2f} |\n"
           f"| UK import VAT {vat.value} % on goods + shipping | | | | rule | {_s['vat']:.2f} |\n"
           f"| **total for 5** | | | | | **{_s['total']:.2f}** |\n"
           f"| **per unit** (budget $50) | | | | | **{_s['unit']:.2f}** |\n")
    _cmp = "| build | radio | per unit (USD) | total for 5 (USD) |\n|---|---|---|---|\n"
    for _v in (False, True):
        for _c in ("EFR32BG22", "nRF52833"):
            _u = cost_model(_v, _c, ship.value, vat.value)[1]
            _cmp += f"| {'two boards' if _v else 'single board'}, 1.6 mm | {_c} | {_u['unit']:.2f} | {_u['total']:.2f} |\n"
    _u = cost_model(False, "EFR32BG22", ship.value, vat.value, standard_ant=True)[1]
    _cmp += f"| single board, 2.0 mm (Standard PCBA) | EFR32BG22 | {_u['unit']:.2f} | {_u['total']:.2f} |\n"
    mo.md(_t + "\n**All variants**\n\n" + _cmp +
          "\nNot included: the PETG case (printed at home), NanoVNA/SDR test gear. "
          "Customs: JLC collects UK VAT at checkout for consignments up to GBP 135; above that the courier "
          "collects VAT plus a handling fee (~GBP 10-15, not modelled).")
    return (cost_per_unit,)


if __name__ == "__main__":
    app.run()
