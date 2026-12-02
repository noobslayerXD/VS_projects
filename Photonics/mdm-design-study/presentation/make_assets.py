"""
Images and chart data for the 10-minute talk (presentation.pptx).

Reads the EMode results of the study (../../adc-emode-study/results_emode/) and writes
    assets/*.png      mode-field pictures from the saved EMode fields
    assets/data.json  every number the slides plot or quote

    python make_assets.py
    node build_deck.js
"""
import importlib
import json
import os
import sys

import matplotlib.pyplot as plt
import numpy as np
from matplotlib.colors import LogNorm
from matplotlib.patches import Rectangle

plt.switch_backend("Agg")                         # draw to files only

HERE = os.path.dirname(os.path.abspath(__file__))
STUDY = os.path.abspath(os.path.join(HERE, "..", "..", "adc-emode-study"))
sys.path.insert(0, STUDY)
adc_study = importlib.import_module("adc_study")  # the study's own field helpers
cell_sizes, inner, load_modes = adc_study.cell_sizes, adc_study.inner, adc_study.load_modes

RES = os.path.join(STUDY, "results_emode")
OUT = os.path.join(HERE, "assets")
os.makedirs(OUT, exist_ok=True)


def modes(m, wa, dw="+0"):
    return load_modes(os.path.join(RES, "modes", f"TE0-TE{m}_wa{wa}_dw{dw}.npz"))


def outline(ax, data, color="white", lw=1.2, ls="-"):
    """The two silicon strips of a saved set, as rectangles in nm."""
    h = data["meta"]["h_si"]
    for c, w in data["meta"]["cores"]:
        ax.add_patch(Rectangle((c - w / 2, -h / 2), w, h, fill=False, ec=color, lw=lw, ls=ls))


def field_png(data, name, path, xlim, ylim, log=False, width_in=6.0, strips=True):
    """|Ex| (or |Ex|^2 on a log scale) of one mode on EMode's plasma scale, no axes."""
    x, y = data["x"], data["y"]
    e = np.abs(data["modes"][name]["Ex"]).T
    if log:
        img, norm = (e / e.max()) ** 2, LogNorm(vmin=1e-3, vmax=1)
    else:
        img, norm = e / e.max(), None
    aspect = (ylim[1] - ylim[0]) / (xlim[1] - xlim[0])
    fig = plt.figure(figsize=(width_in, width_in * aspect))
    ax = fig.add_axes((0, 0, 1, 1))
    ax.imshow(img, origin="lower", extent=(x[0], x[-1], y[0], y[-1]), cmap="plasma", norm=norm,
              interpolation="bilinear", aspect="equal")
    if strips:
        outline(ax, data)
    ax.set_xlim(xlim)
    ax.set_ylim(ylim)
    ax.axis("off")
    fig.savefig(path, dpi=300, facecolor="black")
    plt.close(fig)


def window(data, margin=350, half_height=330):
    xs = [c - w / 2 for c, w in data["meta"]["cores"]] + [c + w / 2 for c, w in data["meta"]["cores"]]
    return (min(xs) - margin, max(xs) + margin), (-half_height, half_height)


# --------------------------------------------------------------------- images
# Title: the four modes of the 320 nm TE0->TE1 coupler (bus at W*)
d320 = modes(1, 320)
xl, yl = window(d320)
for name in ("access", "bus", "upper", "lower"):
    field_png(d320, name, os.path.join(OUT, f"te1_320_{name}.png"), xl, yl, width_in=6.4)

# Evanescent tail: the access mode alone at 480 and 320 nm, |Ex|^2 on a log scale, the same
# physical window measured from the access strip's gap-side wall
for wa in (480, 320):
    d = modes(1, wa)
    edge = wa / 2
    field_png(d, "access", os.path.join(OUT, f"tail_{wa}.png"), (edge - 600, edge + 650), (-330, 330),
              log=True, width_in=5.2)

# Method: the 400 nm TE0->TE1 coupler, the upper supermode and the two strip modes
d400 = modes(1, 400)
xl, yl = window(d400)
for name in ("access", "bus", "upper"):
    field_png(d400, name, os.path.join(OUT, f"te1_400_{name}.png"), xl, yl, width_in=5.0)

# Closing slide: the four modes of the 480 nm TE0->TE2 coupler, cut to the 2.88:1 panels
d = modes(2, 480)
(x0, x1), _ = window(d, margin=150)
half = (x1 - x0) / 2.88 / 2
for name in ("access", "bus", "upper", "lower"):
    field_png(d, name, os.path.join(OUT, f"te2_480_{name}.png"), (x0, x1), (-half, half), width_in=6.4)

# ------------------------------------------------------------------------ data
with open(os.path.join(RES, "results.json")) as f:
    res = json.load(f)


def by_key(rows):
    return {(r["m"], r["wa"]): r for r in rows}


des, mat, band = by_key(res["design"]), by_key(res["matched"]), by_key(res["band"])
mod = by_key(r for r in res["modes"] if r["dw"] == 0)
split, th = by_key(res["split"]), by_key(res["thickness"])
widths = sorted({d["wa"] for d in res["design"]})


def series(fn):
    return {f"TE0-TE{m}": [round(float(fn(m, w)), 4) for w in widths] for m in (1, 2)}


def overlap(m, wa):
    dd = modes(m, wa)
    w = np.outer(cell_sizes(dd["x"]), cell_sizes(dd["y"]))
    a, b = dd["modes"]["access"], dd["modes"]["bus"]
    return abs(inner(a, b, w)) / np.sqrt(inner(a, a, w).real * inner(b, b, w).real)


data = {
    "widths": widths,
    "kappa": series(lambda m, w: des[(m, w)]["kappa_per_um"]),
    "mismatch": series(lambda m, w: 1e3 * (des[(m, w)]["s_a"] - des[(m, w)]["s_b"])),
    "s_a": {w: round(1e3 * des[(1, w)]["s_a"], 3) for w in widths},
    "tol_1550": series(lambda m, w: mat[(m, w)]["tol"]),
    "tol_1550_lower_bound": {f"TE0-TE{m}": [bool(mat[(m, w)]["tol_is_lower_bound"]) for w in widths] for m in (1, 2)},
    "tol_cband": series(lambda m, w: band[(m, w)]["tol"]),
    "tol_first_order": series(lambda m, w: des[(m, w)]["tol_cmt"]),
    "unconverted_at_wstar_dB": series(lambda m, w: mod[(m, w)]["unconverted_fields_dB"]),
    "wstar_minus_wpm": series(lambda m, w: des[(m, w)]["wb_star"] - mat[(m, w)]["wb_pm"]),
    "expansion_floor_dB": series(lambda m, w: 10 * np.log10(max(1 - mat[(m, w)]["expansion_best_eta"], 1e-6))),
    "access_only_fraction": series(lambda m, w: split[(m, w)]["access"]["tol"] / mat[(m, w)]["tol"]),
    "thickness_worst_dB": series(lambda m, w: max(th[(m, w)]["residual_dB"])),
    "overlap_TE0-TE1": {w: round(float(overlap(1, w)), 3) for w in widths},
    "tail_dB": {w: round(mod[(1, w)]["tail_dB"], 1) for w in widths},
    "share_320": {"upper": round(mod[(1, 320)]["share_upper"], 3), "lower": round(mod[(1, 320)]["share_lower"], 3)},
    "share_400": {"upper": round(mod[(1, 400)]["share_upper"], 3)},
    "bend_280": {b["radius"]: round(b["loss_dB_per_90deg"], 4) for b in res["bend"] if b["wa"] == 280},
}
with open(os.path.join(OUT, "data.json"), "w") as f:
    json.dump(data, f, indent=1)
print("wrote", sorted(os.listdir(OUT)))
