"""Static report figures from sim/results (PNG, light background)."""
import json, os
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

HERE = os.path.dirname(os.path.abspath(__file__))
R = os.path.join(HERE, "results")
OUT = os.path.join(R, "plots")
os.makedirs(OUT, exist_ok=True)
S1, S2, S3, S4 = "#257de0", "#f47230", "#00b894", "#6a4ce2"   # categorical slots, fixed order
INK, INK2, GRID = "#191919", "#666666", "#e6e6e6"
plt.rcParams.update({"axes.edgecolor": INK2, "axes.labelcolor": INK, "xtick.color": INK2, "ytick.color": INK2,
                     "axes.grid": True, "grid.color": GRID, "lines.linewidth": 2, "font.size": 9,
                     "axes.spines.top": False, "axes.spines.right": False})
BAND = (2.402, 2.480)


def patch(name):
    fn = os.path.join(R, "patch", name, "result.npz")
    return dict(np.load(fn)) if os.path.exists(fn) else None


def band(ax):
    ax.axvspan(*BAND, color="#dff3ea", zorder=0)
    ax.axhline(-10, color=INK2, lw=1, ls="--", zorder=1)


def s11_panels():
    groups = [("Lid effect", [("nominal_nolid", "no lid"), ("nominal_lid", "lid, PETG 2.8")]),
              ("FR4 eps_r (lid fitted)", [("er42_lid", "4.2"), ("nominal_lid", "4.4"), ("er46_lid", "4.6")]),
              ("Board thickness (lid fitted)", [("h14_lid", "1.44 mm"), ("nominal_lid", "1.60 mm"), ("h18_lid", "1.76 mm")]),
              ("Lid eps_r", [("lider26", "2.6"), ("nominal_lid", "2.8"), ("lider30", "3.0")]),
              ("Mesh convergence (lid)", [("nominal_lid", "nominal mesh"), ("conv07_lid", "0.7x cells"), ("conv05_lid", "0.5x cells")]),
              ("In the array (lid)", [("nominal_lid", "single patch"), ("@N", "array element N"), ("@E", "array element E")])]
    fig, axs = plt.subplots(2, 3, figsize=(12, 6.5), sharey=True)
    for ax, (title, runs) in zip(axs.flat, groups):
        band(ax)
        for (n, lbl), col in zip(runs, (S1, S2, S3)):
            if n.startswith("@"):
                fn = os.path.join(R, "array", "lid", "array.s8p")
                if not os.path.exists(fn):
                    continue
                import skrf
                nw = skrf.Network(fn)
                k = ["NW", "N", "NE", "E", "SE", "S", "SW", "W"].index(n[1:])
                f, s = nw.f / 1e9, 20 * np.log10(np.abs(nw.s[:, k, k]))
            else:
                d = patch(n)
                if d is None:
                    continue
                f = d["f"] / 1e9
                s = 20 * np.log10(np.abs(d["s11"]))
            ax.plot(f, s, color=col, label=lbl)
        ax.set_title(title, color=INK, loc="left")
        ax.set_xlim(2.35, 2.55); ax.set_ylim(-30, 0)
        ax.legend(frameon=False, fontsize=8, loc="lower left")
    for ax in axs[1]:
        ax.set_xlabel("Frequency (GHz)")
    for ax in axs[:, 0]:
        ax.set_ylabel("S11 (dB)")
    fig.suptitle("Single patch, S11 at the switch end of the 41.7 mm feed (green band = BLE 2402-2480 MHz)",
                 x=0.01, ha="left", color=INK)
    fig.tight_layout()
    fig.savefig(os.path.join(OUT, "patch_s11.png"), dpi=150)


def zin_and_pattern():
    d = patch("nominal_lid")
    if d is None:
        return
    fig, axs = plt.subplots(1, 3, figsize=(13, 3.8))
    f = d["f"] / 1e9
    ax = axs[0]
    ax.axvspan(*BAND, color="#dff3ea", zorder=0)
    ax.plot(f, d["zin"].real, color=S1, label="Re Zin"); ax.plot(f, d["zin"].imag, color=S2, label="Im Zin")
    ax.axhline(50, color=INK2, lw=1, ls="--")
    ax.set_xlabel("Frequency (GHz)"); ax.set_ylabel("ohm"); ax.legend(frameon=False)
    ax.set_title("Input impedance (lid fitted)", loc="left", color=INK)
    if "G_realised_dBi" in d:
        th, ph, G = d["theta"], d["phi"], d["G_realised_dBi"]
        for ax, phi_cut, title in ((axs[1], 90, "E-plane (y-z)"), (axs[2], 0, "H-plane (x-z)")):
            i = int(np.argmin(abs(ph - phi_cut))); j = int(np.argmin(abs(ph - (phi_cut + 180) % 360)))
            for fi, col in zip(range(3), (S1, S2, S3)):
                g = np.concatenate([G[fi, ::-1, j], G[fi, 1:, i]])
                ang = np.concatenate([-th[::-1], th[1:]])
                ax.plot(ang, g, color=col, label=f"{d['ff_freqs'][fi]/1e6:.0f} MHz")
            ax.set_xlim(-180, 180); ax.set_ylim(-25, 8); ax.set_xticks(range(-180, 181, 45))
            ax.set_xlabel("angle from boresight (deg)"); ax.set_ylabel("realised gain (dBi)")
            ax.set_title(title, loc="left", color=INK); ax.legend(frameon=False, fontsize=8)
    fig.tight_layout()
    fig.savefig(os.path.join(OUT, "patch_zin_pattern.png"), dpi=150)


def array_plots(name="lid"):
    d_dir = os.path.join(R, "array", name)
    fn = os.path.join(d_dir, "array.s8p")
    if not os.path.exists(os.path.join(d_dir, "embedded_patterns.npz")):
        return
    import skrf
    nw = skrf.Network(fn)
    f = nw.f
    b = (f >= 2.402e9) & (f <= 2.48e9)
    S = 20 * np.log10(np.abs(nw.s[b])).max(0)
    el = json.load(open(os.path.join(d_dir, "summary.json")))["elements"]
    fig, axs = plt.subplots(1, 2, figsize=(12, 4.8))
    ax = axs[0]
    im = ax.imshow(S, cmap="Blues_r", vmin=-40, vmax=-5)
    for i in range(8):
        for j in range(8):
            ax.text(j, i, f"{S[i, j]:.0f}", ha="center", va="center", fontsize=7,
                    color="white" if S[i, j] < -22 else INK)
    ax.set_xticks(range(8), el); ax.set_yticks(range(8), el); ax.grid(False)
    ax.set_title("max |Sij| in 2402-2480 MHz (dB), lid fitted", loc="left", color=INK)
    fig.colorbar(im, ax=ax, shrink=0.8)
    ax = axs[1]
    band(ax)
    for i, col in zip(range(8), [S1, S2, S3, S4] * 2):
        ax.plot(f / 1e9, 20 * np.log10(np.abs(nw.s[:, i, i])), color=col, lw=1.2 if i < 4 else 1, ls="-" if i < 4 else ":",
                label=el[i])
    ax.set_xlim(2.35, 2.55); ax.set_ylim(-30, 0); ax.set_xlabel("Frequency (GHz)"); ax.set_ylabel("Sii (dB)")
    ax.set_title("Active-terminated return loss of each element (C2 pairs share colour)", loc="left", color=INK)
    ax.legend(frameon=False, ncol=2, fontsize=8)
    fig.tight_layout(); fig.savefig(os.path.join(OUT, "array_sparams.png"), dpi=150)

    e = np.load(os.path.join(d_dir, "embedded_patterns.npz"))
    th, ph, G = e["theta"], e["phi"], e["G_realised"]
    fig, axs = plt.subplots(1, 2, figsize=(12, 3.8))
    for ax, phi_cut, title in ((axs[0], 90, "E-plane (y-z), 2441 MHz"), (axs[1], 0, "H-plane (x-z), 2441 MHz")):
        i = int(np.argmin(abs(ph - phi_cut))); j = int(np.argmin(abs(ph - (phi_cut + 180) % 360)))
        ang = np.concatenate([-th[::-1], th[1:]])
        for k, col in zip(range(4), (S1, S2, S3, S4)):
            g = 10 * np.log10(np.concatenate([G[k, 1, ::-1, j], G[k, 1, 1:, i]]) + 1e-12)
            ax.plot(ang, g, color=col, label=f"{el[k]} embedded")
        ax.set_xlim(-90, 90); ax.set_ylim(-20, 8); ax.set_xticks(range(-90, 91, 30))
        ax.set_xlabel("angle from boresight (deg)"); ax.set_ylabel("realised gain (dBi)")
        ax.set_title(title, loc="left", color=INK); ax.legend(frameon=False, fontsize=8)
    fig.tight_layout(); fig.savefig(os.path.join(OUT, "array_embedded_patterns.png"), dpi=150)


if __name__ == "__main__":
    s11_panels(); zin_and_pattern(); array_plots()
    print(sorted(os.listdir(OUT)))
