"""
Does a narrower access waveguide make a silicon asymmetric directional coupler
(ADC) more tolerant to fabrication width errors?

Two couplers are studied on 220 nm silicon-on-insulator with oxide cladding:
    coupler 1:  TE0 (access waveguide)  ->  TE1 (bus waveguide)
    coupler 2:  TE0 (access waveguide)  ->  TE2 (bus waveguide)

Method (2D cross-section mode solves only, so it runs in EMode2D)
-----------------------------------------------------------------
A coupler cross-section (access strip | gap | bus strip) has two "supermodes"
that share power between the two strips. Their index difference is dn_s.

1. Scan the bus width through the anticrossing and fit
        dn_s(W_bus)^2 = dn_min^2 + [c * (W_bus - W_star)]^2
   W_star is the bus width of minimum splitting, dn_min gives the coupling
   coefficient kappa = pi*dn_min/lambda and the coupling length
   L_c = lambda/(2*dn_min). Steps 2 and 3 treat W_star as the phase-matched width;
   the mode fields (step 4) show that it is wider than that when the coupling
   changes with the bus width.
2. For a coupler that is detuned (wrong width or wavelength) the converted power
   after a length L is (two-mode coupled-mode theory):
        eta = (dn_min/dn_s)^2 * sin^2(pi * dn_s * L / lambda)
   The first factor is the phase-matching penalty, the second the length penalty.
3. Fabrication tolerance: every waveguide is dW wider (dW < 0: narrower) while the
   centre lines stay where they are. So access -> W_a + dW, bus -> W_star + dW and
   gap -> gap - dW. The coupler length stays at the nominal L_c. The tolerance is
   the largest |dW| for which the unconverted power 1 - eta stays below -15 dB.
4. Mode fields ('modes' step): the supermodes and the two strip modes are solved
   on one grid and saved, and each supermode is fitted with the two strip modes.
   That checks the two-mode picture behind step 2 directly on the fields, and gives
   the bus width W_pm at which the supermodes are an even mixture (phase matching).
5. Phase-matched couplers ('matched' step): each coupler is rebuilt with its bus at
   W_pm and its tolerance is taken from the fields. The same solves also give a mode
   expansion of the straight section (every mode of the coupler cross-section, with E
   and H), an independent check of the two-mode formula, and a fit of each supermode
   with every guided mode of the two strips (is a third mode taking part?).
6. Robustness of the phase-matched couplers, all from the fields: the bus at W_iso
   instead ('iso'), an error on one waveguide only ('split'), the whole C-band with
   width errors ('band'), silicon thickness errors ('thickness'), and the grid
   convergence of the main quantities ('converge').

Usage
-----
    python adc_study.py --steps check            # one solve and one field read: tests the EMode link
    python adc_study.py --quick                  # coarse first look (minutes)
    python adc_study.py                          # full study
    python adc_study.py --steps modes,plots      # add the mode fields to a finished run
    python adc_study.py --steps matched,plots    # tolerance with the bus at the phase-matched width
    python adc_study.py --steps iso,split,band,thickness,converge   # robustness of those couplers
    python adc_study.py --steps plots            # redraw figures from saved results

Steps: check, sweep, design, tolerance, wavelength, bend, validate, modes, matched, iso,
split, band, thickness, converge, plots.
Every mode solve is done by EMode2D (solver_emode.py). Results go to
results_emode/ next to this script (or --out). Solved
cross-sections are cached in its cache.json, so a rerun only solves what is new.
Delete that file to force new solves. Saved mode fields (modes/*.npz) are reused
the same way.
"""
import argparse
import json
import math
import os
import time
from typing import Any, cast

import numpy as np
from scipy.interpolate import PchipInterpolator
from scipy.optimize import brentq

# ----------------------------------------------------------------------------
# Study parameters (all lengths in nm). Edit these.
# ----------------------------------------------------------------------------
CFG: dict[str, Any] = {
    "wavelength": 1550,                      # design wavelength
    "gap": 200,                              # coupling gap = smallest feature allowed in this study
    "access_widths": [280, 320, 360, 400, 440, 480],   # access widths to compare
    "baseline": 400,                         # conventional access width used in the literature
    "access_sweep": (240, 520, 20),          # isolated-strip sweep for TE0: start, stop, step
    "bus_sweep": (600, 1700, 50),            # isolated-strip sweep for TE1, TE2: start, stop, step
    "scan_half_range": 30, "scan_step": 10,     # anticrossing scan of the bus width: +/- range, step
    "width_errors": [-20, -10, 0, 10, 20],   # uniform width errors dW that are re-solved
    "wavelengths": [1500, 1530, 1550, 1565, 1600],
    "c_band": (1530, 1565),
    "residual_limit_dB": -15.0,              # tolerance criterion on the unconverted power
    "tolerance_step": 0.01,                  # nm, grid on which a tolerance crossing is read
    "bend_radii": [3000, 5000, 10000],       # S-bend radii for the access waveguide
    "resolution": 10,                        # grid step
    "convergence_resolutions": [40, 20, 10], # for the mesh-convergence check
    "modes_single": 10, "modes_coupled": 10,    # number of modes requested per solve
    "couplers": [1, 2],                      # 1: TE0-TE1, 2: TE0-TE2
    "mode_errors": [-10, 0, 10],             # width errors dW whose mode fields are saved ('modes' step)
    "mode_crop": 600,                        # cladding kept around the strips in the saved fields
    "matched_errors": [-10, -5, 0, 5, 10],   # width errors for the couplers rebuilt at the phase-matched width
    "split_errors": [-10, 10],               # width errors of the access alone and of the bus alone ('split')
    "thickness_errors": [-10, 10],           # silicon thickness errors ('thickness')
    "band_wavelengths": [1530, 1550, 1565],  # C-band edges and centre ('band')
    "band_errors": [-10, 0, 10],             # width errors solved at the other band wavelengths
    "converge_designs": [[1, 320], [1, 480], [2, 320], [2, 480]],   # (coupler, W_a) of the 'converge' step
    "converge_resolutions": [20, 10, 5],     # grids of the 'converge' step
}
QUICK: dict[str, Any] = {            # coarse settings for a first look
    "access_widths": [320, 400, 480], "width_errors": [-10, 0, 10],
    "wavelengths": [1530, 1550, 1565], "bus_sweep": (600, 1700, 100),
    "access_sweep": (280, 520, 40), "scan_half_range": 20,
    "resolution": 20, "convergence_resolutions": [40, 20],
    "converge_designs": [[1, 320]], "converge_resolutions": [40, 20],
}
N_GUIDED = 1.46        # modes with n_eff below this are not guided in oxide cladding

# Published designs used as benchmarks in the 'validate' step
# Wang et al. 2022: TE0-TE1 at 1550 nm; 820 nm is the bus of their corrugated coupler.
WANG_2022 = {"access": 400, "gap": 200, "bus": 820, "Lc_um": 17.0}
# Dai et al. 2013: TM0-TM1 at 1500 nm, with constant indices.
DAI_2013 = {"access": 400, "gap": 300, "bus": 1020, "Lc_um": 4.5, "wavelength": 1500,
            "n_si": 3.455, "n_sio2": 1.445}


# ----------------------------------------------------------------------------
# Physics helpers
# ----------------------------------------------------------------------------
def conversion(dn_min, dn_det, length, wavelength):
    """Converted power fraction of a detuned coupler (two-supermode model)."""
    dn_s = np.hypot(dn_min, dn_det)
    return (dn_min / dn_s) ** 2 * np.sin(np.pi * dn_s * length / wavelength) ** 2


def to_dB(x):
    return 10 * np.log10(np.maximum(x, 1e-6))


def width_at_index(w, n, n_target):
    """Width at which a sweep n(w), rising with w, reaches n_target, on the PCHIP curve
    through the sweep points. A straight line between the points would put the width up
    to about 1 nm too high here: n_eff(W) is concave, so the chord lies below the curve."""
    w, n = np.asarray(w, dtype=float), np.asarray(n, dtype=float)
    i = int(np.searchsorted(n, n_target))
    if not 0 < i < len(n):
        raise ValueError(f"n_eff = {n_target:.4f} is outside the sweep ({n[0]:.4f} to {n[-1]:.4f})")
    f = PchipInterpolator(w, n)
    root = brentq(lambda x: float(f(x)) - n_target, w[i - 1], w[i])
    return float(cast(float, root))                   # a float unless brentq is asked for full_output


def read_json(path):
    """The contents of a JSON file, or an empty dict if the file does not exist yet."""
    if not os.path.exists(path):
        return {}
    with open(path) as f:
        return json.load(f)


def tolerance_sides(dw, residual_dB, limit_dB):
    """The error range (lo, hi), lo <= 0 <= hi, inside which the residual stays at or below
    the limit, each end interpolated linearly between the two points of dw around the
    crossing. A side on which the residual never crosses ends at the end of dw."""
    dw, r = np.asarray(dw, dtype=float), np.asarray(residual_dB, dtype=float)
    ends = []
    for side in (-1.0, 1.0):
        sel = side * dw >= -1e-9
        a, v = side * dw[sel], r[sel]
        o = np.argsort(a)
        a, v = a[o], v[o]
        bad = np.flatnonzero(v > limit_dB)
        if len(bad) == 0:
            t = a[-1]
        elif bad[0] == 0:
            t = 0.0
        else:
            i = bad[0]
            t = a[i - 1] + (limit_dB - v[i - 1]) * (a[i] - a[i - 1]) / (v[i] - v[i - 1])
        ends.append(side * float(t))
    return ends[0], ends[1]


def symmetric_tolerance(dw, residual_dB, limit_dB):
    """Largest |dW| such that the residual stays at or below the limit for every smaller
    |dW| on both sides (crossings interpolated, see tolerance_sides). If dw holds only
    dW >= 0, the tolerance of that side."""
    dw = np.asarray(dw, dtype=float)
    lo, hi = tolerance_sides(dw, residual_dB, limit_dB)
    return float(hi) if dw.min() >= -1e-9 else float(min(-lo, hi))


def fit_tolerance(x, pts, length, wavelength, limit_dB, step, keep_every=10):
    """Quadratic fits of dn_min and dn_det over the errors x of the solved points pts
    (dicts with 'dn_min' and 'dn_det'), the unconverted power 1 - eta of a coupler of the
    given length on a grid of `step` nm, and the tolerance read from it. Returns a dict:
    the fit coefficients (highest power first), the curve (every keep_every-th point),
    tol (symmetric), tol_lo and tol_hi (the two ends) and tol_is_lower_bound."""
    x = np.asarray(x, dtype=float)
    deg = min(2, len(x) - 1)
    fm = np.polyfit(x, [p["dn_min"] for p in pts], deg)
    fd = np.polyfit(x, [p["dn_det"] for p in pts], deg)
    fine = np.round(np.arange(x.min(), x.max() + step / 2, step), 6)
    residual = to_dB(1 - conversion(np.polyval(fm, fine), np.polyval(fd, fine), length, wavelength))
    lo, hi = tolerance_sides(fine, residual, limit_dB)
    tol = float(min(-lo, hi))
    return {"fit_dn_min": fm.tolist(), "fit_dn_det": fd.tolist(),
            "dw": fine[::keep_every].tolist(), "residual_dB": residual[::keep_every].tolist(),
            "tol": tol, "tol_lo": float(lo), "tol_hi": float(hi),
            "tol_is_lower_bound": bool(tol >= min(-x.min(), x.max()) - 1e-9)}


def tolerance_from_points(dw, unconverted, limit_dB):
    """(lo, hi) error range read from solved points alone, without a coupled-mode model:
    sqrt(1 - eta), which grows about linearly with |dW| away from its floor, is
    interpolated (PCHIP) on each side of dW = 0. A side that never crosses ends at its
    last point."""
    dw = np.asarray(dw, dtype=float)
    amp = np.sqrt(np.clip(np.asarray(unconverted, dtype=float), 0, None))
    target = 10 ** (limit_dB / 20)
    ends = []
    for side in (-1.0, 1.0):
        sel = side * dw >= -1e-9
        x, y = side * dw[sel], amp[sel]
        o = np.argsort(x)
        x, y = x[o], y[o]
        if y[0] > target:
            t = 0.0
        elif len(x) < 2 or y.max() <= target:
            t = x[-1]
        else:
            g = np.linspace(x[0], x[-1], 4001)
            v = PchipInterpolator(x, y)(g)
            i = int(np.flatnonzero(v > target)[0])
            t = g[i - 1] + (target - v[i - 1]) * (g[i] - g[i - 1]) / (v[i] - v[i - 1])
        ends.append(side * float(t))
    return ends[0], ends[1]


def field_point(meta):
    """Two-mode quantities of one solved coupler set, from the upper supermode's access
    share s: dn_det = (1 - 2 s) dn_s and dn_min = 2 sqrt(s (1 - s)) dn_s, with the
    largest two-mode residual and (newer sets) the residual left by every guided mode."""
    ck = meta["checks"]
    s, dn_s = ck["upper"]["share"], meta["dn_s"]
    return {"share": s, "dn_s": dn_s, "dn_det": (1 - 2 * s) * dn_s, "dn_min": 2 * math.sqrt(s * (1 - s)) * dn_s,
            "residual": max(ck["upper"]["residual"], ck["lower"]["residual"]),
            "residual_all": max(ck["upper"].get("residual_all", float("nan")),
                                ck["lower"].get("residual_all", float("nan")))}


# ----------------------------------------------------------------------------
# Mode fields: the checks done on them and the saved field files
# ----------------------------------------------------------------------------
# A mode is {"Ex": array (x, y), "Ey": array (x, y)}, its transverse electric field on
# the cell centres x, y (nm) of one grid, as EMode gives it: scaled to carry 1 W.
#
# A saved set, modes/TE0-TE<m>_wa<access>_dw<error>.npz, holds four modes of one
# coupler geometry on one grid (x along the chip, y up; the silicon from -h_si/2 to
# +h_si/2, the access strip centred on x = 0):
#     access   the access strip alone (TE0), solved in the coupler's window
#     bus      the bus strip alone (TE1 or TE2), solved in the coupler's window
#     upper    the coupler supermode with the higher effective index
#     lower    the coupler supermode with the lower effective index
# Each mode is multiplied by a phase that makes it real (a lossless mode is real up to
# one phase factor): the access mode with Ex > 0 at the centre of the access strip, the
# bus mode with Ex > 0 in its lobe next to the gap, and the supermodes with their
# access-mode part in phase with the stored access mode, so the sign of their bus lobe
# next to the gap shows whether the two strips oscillate in phase (+) or in anti-phase
# (-). The files keep cfg["mode_crop"] nm of cladding around the strips; the checks
# are done on the full window before cropping.
#     data = load_modes("results_emode/modes/TE0-TE1_wa320_dw+0.npz")
#     data["x"], data["y"], data["modes"]["upper"]["Ex"], data["meta"]
def cell_sizes(v):
    """Width of the grid cell around each point of a 1D axis (nm). The cell walls lie
    halfway between neighbouring points, the two outer walls half a spacing outside."""
    edges = np.concatenate(([1.5 * v[0] - 0.5 * v[1]], (v[:-1] + v[1:]) / 2, [1.5 * v[-1] - 0.5 * v[-2]]))
    return np.diff(edges)


def inner(f, g, w):
    """<f, g>: the integral of conj(E_f) . E_g over the transverse electric field
    (w: the area of each grid cell)."""
    return complex(np.sum((np.conj(f["Ex"]) * g["Ex"] + np.conj(f["Ey"]) * g["Ey"]) * w))


def decompose(s, a, b, w):
    """Fit a supermode with the two strip modes: s ~ alpha a + beta b.

    Least squares on the transverse electric field, with a and b as EMode gives them
    (1 W each). Returns (alpha, beta, share, residual):
        share     |alpha|^2 / (|alpha|^2 + |beta|^2), the supermode's share of power
                  in the a-mode (0.5: an even mixture, as at phase matching)
        residual  the fraction of the supermode's field that a and b do not explain
                  (0 for a pure two-mode mixture)
    """
    gram = np.array([[inner(a, a, w), inner(a, b, w)], [inner(b, a, w), inner(b, b, w)]])
    rhs = np.array([inner(a, s, w), inner(b, s, w)])
    alpha, beta = np.linalg.solve(gram, rhs)
    d = {k: s[k] - alpha * a[k] - beta * b[k] for k in ("Ex", "Ey")}
    residual = inner(d, d, w).real / inner(s, s, w).real
    share = abs(alpha) ** 2 / (abs(alpha) ** 2 + abs(beta) ** 2)
    return complex(alpha), complex(beta), float(share), float(residual)


def decompose_many(s, basis, w):
    """Least-squares fit of a mode with several modes, s ~ sum_k c_k basis_k, on the
    transverse electric field. Returns (c, residual), the residual as in decompose()."""
    gram = np.array([[inner(a, b, w) for b in basis] for a in basis])
    rhs = np.array([inner(a, s, w) for a in basis])
    c = np.linalg.lstsq(gram, rhs, rcond=None)[0]
    d = {k: s[k] - sum(ck * b[k] for ck, b in zip(c, basis)) for k in ("Ex", "Ey")}
    return c, float(inner(d, d, w).real / inner(s, s, w).real)


def cross(f, g, w):
    """Integral of (E_f x H_g) . z over the cross-section, without complex conjugate."""
    return complex(np.sum((f["Ex"] * g["Hy"] - f["Ey"] * g["Hx"]) * w))


def power(f, w):
    """Power carried by a mode, (1/2) Re integral of (E x H*) . z (1 W for EMode's modes)."""
    return float(0.5 * np.real(np.sum((f["Ex"] * np.conj(f["Hy"]) - f["Ey"] * np.conj(f["Hx"])) * w)))


def overlap(f, g, w):
    """Symmetric overlap (1/2) integral of [(E_f x H_g) + (E_g x H_f)] . z, unconjugated.
    The amplitude of mode g in a field f is overlap(f, g) / cross(g, g): exact when f is a
    sum of modes of g's own cross-section, and the junction transmission of an eigenmode
    expansion (without reflections) when f comes from another cross-section."""
    return 0.5 * (cross(f, g, w) + cross(g, f, w))


def expansion(inp, out, modes, neffs, w):
    """Mode expansion of a straight coupler section between two abrupt junctions (an
    eigenmode expansion without reflections). The input mode `inp` (the access strip
    alone) is launched into the section and expanded over the section's modes, which
    propagate with their own effective indices; at the output the field is split between
    `inp` and `out` (the two strips alone), as when the access strip bends away.

    The input amplitudes a solve G a = r (least squares) with G_kj = overlap(mode j, mode k) and
    r_k = overlap(inp, mode k): for orthogonal modes this is a_j = overlap(inp, j) /
    cross(j, j), and the solve keeps it right if the modes are not quite orthogonal. At
    the output each mode j is written as d_j inp + c_j out, from the 2 x 2 system of the
    overlaps with inp and out (the two strip modes overlap a little, so a projection on
    `out` alone would also count part of the access strip's field). c_j and d_j are scaled
    so that |.|^2 is a fraction of the input power; eta_expansion() sums them. Modes
    without field (or not propagating) are left out; 'captured' is the power of the
    expanded input field over the power of `inp`.
    """
    p_in, p_out = power(inp, w), power(out, w)
    norms = [abs(cross(f, f, w)) for f in modes]
    big = max(norms)
    keep = [i for i in range(len(modes)) if norms[i] >= 1e-9 * big and np.real(neffs[i]) > 0]
    fs = [modes[i] for i in keep]
    gram = np.array([[overlap(fj, fk, w) for fj in fs] for fk in fs])
    a = np.linalg.lstsq(gram, np.array([overlap(inp, fk, w) for fk in fs]), rcond=None)[0]
    pair = np.array([[overlap(inp, inp, w), overlap(out, inp, w)], [overlap(inp, out, w), overlap(out, out, w)]])
    dc = np.linalg.solve(pair, np.array([[overlap(f, inp, w) for f in fs], [overlap(f, out, w) for f in fs]]))
    d, c = dc[0], dc[1] * math.sqrt(p_out / p_in)
    # power of the expanded field: (1/2) Re sum_jk a_j conj(a_k) integral of (E_j x H_k*) . z
    xp = np.array([[np.sum((fj["Ex"] * np.conj(fk["Hy"]) - fj["Ey"] * np.conj(fk["Hx"])) * w) for fk in fs]
                   for fj in fs])
    captured = float(0.5 * np.real(a @ xp @ np.conj(a)) / p_in)

    def pairs(v):
        return [[float(z.real), float(z.imag)] for z in v]

    return {"n": [float(np.real(neffs[i])) for i in keep], "a": pairs(a), "c": pairs(c), "d": pairs(d),
            "captured": captured}


def eta_expansion(exp, length, wavelength):
    """(converted, remaining): the fractions of the input power in the output mode and
    still in the input mode after `length` nm of the section described by expansion().
    `length` may be an array."""
    n = np.asarray(exp["n"], dtype=float)
    a, c, d = (np.array([complex(*v) for v in exp[k]]) for k in ("a", "c", "d"))
    phase = np.exp(2j * np.pi * (n - n[0]) * np.asarray(length, dtype=float)[..., None] / wavelength)
    return np.abs((a * c * phase).sum(-1)) ** 2, np.abs((a * d * phase).sum(-1)) ** 2


def phase_at(f, x, y, point):
    """Phase factor that makes Ex real and positive at the grid point nearest `point`."""
    v = f["Ex"][int(np.argmin(np.abs(x - point[0]))), int(np.argmin(np.abs(y - point[1])))]
    return np.conj(v) / abs(v)


def rotated(f, phase):
    """The mode multiplied by a phase factor."""
    return {k: v * phase for k, v in f.items()}


def level_dB(f, x, y, x0):
    """|Ex|^2 at x0 along the middle of the silicon (y nearest 0), relative to its peak
    on that line (dB)."""
    v = np.abs(f["Ex"][:, int(np.argmin(np.abs(y)))]) ** 2
    return float(10 * np.log10(max(np.interp(x0, x, v / v.max()), 1e-30)))


def edge_fraction(f, x, y, w, depth=300.0):
    """Share of |E_t|^2 within `depth` nm of the window walls. It should be tiny:
    otherwise the walls of the simulation window are distorting the mode."""
    e = (np.abs(f["Ex"]) ** 2 + np.abs(f["Ey"]) ** 2) * w
    keep = np.outer((x > x.min() + depth) & (x < x.max() - depth),
                    (y > y.min() + depth) & (y < y.max() - depth))
    return float(1 - e[keep].sum() / e.sum())


def save_modes(path, x, y, modes, meta, xlim, ylim):
    """Save the four modes of one geometry, cropped to xlim, ylim (nm).

    modes : {name: {"Ex": ..., "Ey": ...}} on the grid x, y, already phase aligned.
    meta  : JSON-serialisable dictionary stored with them.
    """
    ix = (x >= xlim[0]) & (x <= xlim[1])
    iy = (y >= ylim[0]) & (y <= ylim[1])
    arrays = {"x": x[ix].astype(np.float32), "y": y[iy].astype(np.float32)}
    for name, f in modes.items():
        for comp in ("Ex", "Ey"):
            v = f[comp][np.ix_(ix, iy)]
            real = np.abs(np.imag(v)).max() <= 1e-3 * np.abs(v).max()
            arrays[f"{name}_{comp}"] = np.real(v).astype(np.float32) if real else v.astype(np.complex64)
    arrays["meta"] = np.array(json.dumps(meta))
    np.savez_compressed(path, **arrays)


def load_modes(path):
    """Read a saved set: {"x", "y", "meta", "modes": {name: {"Ex", "Ey", "neff", "te"}}}."""
    with np.load(path) as z:
        meta = json.loads(str(z["meta"]))
        modes = {n: {"Ex": z[f"{n}_Ex"], "Ey": z[f"{n}_Ey"], **meta["modes"][n]} for n in meta["modes"]}
        return {"x": z["x"].astype(float), "y": z["y"].astype(float), "meta": meta, "modes": modes}


class Study:
    def __init__(self, solver, cfg, outdir):
        self.s, self.cfg, self.out = solver, cfg, outdir
        os.makedirs(outdir, exist_ok=True)
        self.cache_file = os.path.join(outdir, "cache.json")
        self.res_file = os.path.join(outdir, "results.json")
        self.cache = read_json(self.cache_file)
        self.res = read_json(self.res_file)
        self.n_new = 0

    # ------------------------------------------------------------ solver access
    def solve(self, cores, wavelength, num_modes):
        """Cached mode solve. Returns (n_eff, TE_fraction) sorted by decreasing n_eff."""
        s = self.s
        key = "|".join(str(v) for v in (
            s.resolution, s.side_margin, s.vert_margin, s.h_si, wavelength, num_modes,
            s.fixed_indices, ";".join(f"{c:.2f},{w:.2f}" for c, w in cores)))
        if key not in self.cache:
            neff, te = s.modes(cores, wavelength, num_modes)
            self.cache[key] = [list(map(float, neff)), list(map(float, te))]
            self.n_new += 1
            if self.n_new % 10 == 0:
                self.save()
        neff, te = self.cache[key]
        return np.array(neff), np.array(te)

    def save(self):
        with open(self.cache_file, "w") as f:
            json.dump(self.cache, f)
        with open(self.res_file, "w") as f:
            json.dump(self.res, f, indent=1)

    def guided(self, cores, wavelength, pol, num_modes):
        """Guided modes of one polarisation ('TE' or 'TM'), highest index first."""
        neff, te = self.solve(cores, wavelength, num_modes)
        keep = (neff > N_GUIDED) & ((te > 0.5) if pol == "TE" else (te <= 0.5))
        return neff[keep]

    def n_iso(self, width, wavelength, order=0, pol="TE"):
        """Effective index of mode `order` of a single strip (NaN if not guided)."""
        n = self.guided([(0.0, float(width))], wavelength, pol, self.cfg["modes_single"])
        return float(n[order]) if len(n) > order else float("nan")

    def splitting(self, wa, gap, wb, wavelength, pol="TE"):
        """Index difference dn_s of the two supermodes built from the access
        fundamental mode and the bus mode it is (nearly) phase matched to."""
        cores = [(0.0, float(wa)), (wa / 2 + gap + wb / 2, float(wb))]
        n = self.guided(cores, wavelength, pol, self.cfg["modes_coupled"])
        if len(n) < 2:
            raise RuntimeError(f"fewer than two guided {pol} modes for {cores}")
        n_a = self.n_iso(wa, wavelength, 0, pol)
        mean = (n[:-1] + n[1:]) / 2                       # neighbouring pairs
        i = int(np.argmin(np.abs(mean - n_a)))            # the pair that sits around n_a
        return float(n[i] - n[i + 1])

    def anticrossing(self, wa, gap, wavelength, wb_guess, pol="TE") -> dict[str, Any]:
        """Scan the bus width and fit dn_s^2 = dn_min^2 + [c (W - W_star)]^2."""
        half, step = self.cfg["scan_half_range"], self.cfg["scan_step"]

        def scan(guess):
            """Solve a scan centred on `guess` (rounded to the step) and fit its parabola."""
            centre = step * round(guess / step)
            wb = np.arange(centre - half, centre + half + 1, step, dtype=float)
            dn = np.array([self.splitting(wa, gap, w, wavelength, pol) for w in wb])
            p2, p1, p0 = np.polyfit(wb - centre, dn**2, 2)
            if p2 <= 0:
                raise RuntimeError(f"no anticrossing found near W_bus = {centre} nm (W_a = {wa})")
            return centre, wb, dn, p2, p1, p0, centre - p1 / (2 * p2)

        centre, wb, dn, p2, p1, p0, w_star = scan(wb_guess)
        for _ in range(4):                                # re-centre until W_star is mid-scan: 5 scans at most
            if abs(w_star - centre) <= step / 2 + 0.5:
                break
            centre, wb, dn, p2, p1, p0, w_star = scan(centre + float(np.clip(w_star - centre, -2 * half, 2 * half)))
        dn_min2 = p0 - p1**2 / (4 * p2)
        if dn_min2 <= 0:
            raise RuntimeError(f"anticrossing fit failed near W_bus = {centre} nm (W_a = {wa})")
        fit = np.sqrt(dn_min2 + p2 * (wb - w_star) ** 2)
        return {"wb_star": float(w_star), "dn_min": float(math.sqrt(dn_min2)), "slope": float(math.sqrt(p2)),
                "scan_w": wb.tolist(), "scan_dn": dn.tolist(),
                "fit_rms": float(np.sqrt(np.mean((fit - dn) ** 2)))}

    # -------------------------------------------------------------------- steps
    def step_check(self):
        """One single-strip solve and one field read: use it to test the link to EMode."""
        wa, wl = self.cfg["baseline"], self.cfg["wavelength"]
        t = time.time()
        neff, te = self.s.modes([(0.0, float(wa))], wl, 4)
        print(f"\nSingle {wa} nm x {self.s.h_si} nm strip at {wl} nm ({time.time() - t:.1f} s):")
        for n, f in zip(neff, te):
            print(f"   n_eff = {n:.4f}   TE fraction = {f:.2f}")
        print("Expected: a TE0 mode with n_eff near 2.2 and TE fraction near 1, then a TM0 mode near 1.7.")
        print(self.s.describe())
        _, _, f = self.s.mode_fields([(0.0, float(wa))], wl, 4)   # the field reading used by the 'modes' step
        x, y, e = f["x"], f["y"], np.abs(f["Ex"][0]) ** 2
        xc, yc = (round(float((e.sum(axis) * v).sum() / e.sum())) + 0 for axis, v in ((1, x), (0, y)))
        print(f"Fields: {x.size} x {y.size} points, x {x[0]:.0f} to {x[-1]:.0f} nm, y {y[0]:.0f} to {y[-1]:.0f} nm")
        print(f"  TE0 |Ex|^2 is centred at x = {xc:.0f} nm, y = {yc:.0f} nm "
              "(expected 0, 0: the centre of the strip)")

    def step_sweep(self):
        """Isolated strips: n_eff of TE0, TE1, TE2 against width, and the slopes dn/dW."""
        wl = self.cfg["wavelength"]
        a0, a1, da = self.cfg["access_sweep"]
        b0, b1, db = self.cfg["bus_sweep"]
        widths = sorted(set(np.arange(a0, a1 + 1, da).tolist() + np.arange(b0, b1 + 1, db).tolist()
                            + [float(w) for w in self.cfg["access_widths"]]))
        print(f"\n[sweep] {len(widths)} isolated strips, {widths[0]:.0f}-{widths[-1]:.0f} nm")
        table = {m: [self.n_iso(w, wl, m) for w in widths] for m in (0, 1, 2)}

        def second_te(w):                                 # the second TE mode, guided or not
            neff, te = self.solve([(0.0, float(w))], wl, self.cfg["modes_single"])
            n = neff[te > 0.5]
            return float(n[1]) if len(n) > 1 else float("nan")

        # TE1_any keeps the second TE mode below N_GUIDED too: against n_clad it shows
        # where the TE1 mode of a strip reaches cutoff (the guided-mode threshold is higher).
        self.res["sweep"] = {"width": widths, "TE0": table[0], "TE1": table[1], "TE2": table[2],
                             "TE1_any": [second_te(w) for w in widths], "n_clad": self.s.clad_index(wl)}
        self.save()

    def _curves(self):
        """Interpolators n_eff(W) for the isolated TE0, TE1, TE2 modes."""
        if "sweep" not in self.res:
            self.step_sweep()
        sw = self.res["sweep"]
        w = np.array(sw["width"])
        out = {}
        for m in (0, 1, 2):
            n = np.array(sw[f"TE{m}"], dtype=float)
            ok = np.isfinite(n)
            out[m] = (w[ok], n[ok], PchipInterpolator(w[ok], n[ok]))
        return out

    def _phase_matched_width(self, n_target, m):
        """Width at which the isolated TEm mode has the index n_target (isolated phase matching)."""
        w, n, _ = self._curves()[m]
        if not (n.min() < n_target < n.max()):
            raise RuntimeError(f"TE{m} never reaches n_eff = {n_target:.3f}: widen bus_sweep")
        return width_at_index(w, n, n_target)

    def step_design(self):
        """Nominal design of both couplers for every access width."""
        cfg, wl, gap = self.cfg, self.cfg["wavelength"], self.cfg["gap"]
        curves = self._curves()
        rows = []
        print(f"\n[design] gap = {gap} nm, wavelength = {wl} nm")
        print("  coupler  W_a   W_bus(isolated)  W_bus(anticrossing)  dn_min    L_c(um)  S_a-S_b(1e-3/nm)")
        for m in cfg["couplers"]:
            for wa in cfg["access_widths"]:
                n_a = self.n_iso(wa, wl)
                wb_iso = self._phase_matched_width(n_a, m)
                s_a = float(curves[0][2].derivative()(wa))            # dn/dW of the access TE0
                s_b = float(curves[m][2].derivative()(wb_iso))        # dn/dW of the bus TEm
                ac = self.anticrossing(wa, gap, wl, wb_iso)
                lc = wl / (2 * ac["dn_min"])
                # First-order coupled-mode estimate: kappa fixed, detuning from the slopes only
                dw = np.arange(0, 40 + cfg["tolerance_step"] / 2, cfg["tolerance_step"])
                eta = conversion(ac["dn_min"], (s_a - s_b) * dw, lc, wl)
                tol_cmt = symmetric_tolerance(dw, to_dB(1 - eta), cfg["residual_limit_dB"])
                rows.append(dict(m=m, wa=wa, n_a=n_a, wb_iso=wb_iso, s_a=s_a, s_b=s_b, Lc=lc,
                                 kappa_per_um=math.pi * ac["dn_min"] / wl * 1e3,
                                 fom_nm=ac["dn_min"] / abs(s_a - s_b), tol_cmt=tol_cmt, **ac))
                print(f"  TE0-TE{m}  {wa:4.0f}  {wb_iso:12.1f}  {ac['wb_star']:17.1f}  "
                      f"{ac['dn_min']:9.4f}  {lc / 1e3:7.2f}  {(s_a - s_b) * 1e3:10.3f}")
        self.res["design"] = rows
        self.save()

    def _designs(self):
        if "design" not in self.res:
            self.step_design()
        return self.res["design"]

    def step_tolerance(self):
        """Re-solve each coupler with a uniform width error dW and get eta(dW)."""
        cfg, wl, gap = self.cfg, self.cfg["wavelength"], self.cfg["gap"]
        errors = sorted(cfg["width_errors"])
        out = []
        print(f"\n[tolerance] width errors {errors} nm, limit {cfg['residual_limit_dB']} dB")
        for d in self._designs():
            pts = []
            for dw in errors:
                if dw == 0:
                    ac = d
                else:   # every waveguide dW wider, centre lines fixed -> gap shrinks by dW
                    guess = d["wb_star"] + dw * d["s_a"] / d["s_b"]
                    ac = self.anticrossing(d["wa"] + dw, gap - dw, wl, guess)
                dn_det = ac["slope"] * ((d["wb_star"] + dw) - ac["wb_star"])
                pts.append({"dw": dw, "dn_min": ac["dn_min"], "dn_det": dn_det,
                            "eta": float(conversion(ac["dn_min"], dn_det, d["Lc"], wl))})
            fit = fit_tolerance(errors, pts, d["Lc"], wl, cfg["residual_limit_dB"], cfg["tolerance_step"])
            out.append({"m": d["m"], "wa": d["wa"], "points": pts, **fit})
            flag = ">=" if out[-1]["tol_is_lower_bound"] else "  "
            print(f"  TE0-TE{d['m']}  W_a = {d['wa']:4.0f} nm:  tolerance {flag}+/-{fit['tol']:5.2f} nm "
                  f"(first-order estimate +/-{d['tol_cmt']:.2f} nm)   "
                  + "  ".join(f"eta({p['dw']:+d})={p['eta']:.3f}" for p in pts))
        self.res["tolerance"] = out
        self.save()

    def step_wavelength(self):
        """Converted power against wavelength for the nominal couplers."""
        cfg, wl0, gap = self.cfg, self.cfg["wavelength"], self.cfg["gap"]
        wls = sorted(cfg["wavelengths"])
        fine = np.arange(wls[0], wls[-1] + 0.01, 1.0)
        band = (fine >= cfg["c_band"][0]) & (fine <= cfg["c_band"][1])
        out = []
        print(f"\n[wavelength] {wls} nm")
        for d in self._designs():
            pts = []
            for wl in wls:
                ac = d if wl == wl0 else self.anticrossing(d["wa"], gap, wl, d["wb_star"])
                dn_det = ac["slope"] * (d["wb_star"] - ac["wb_star"])
                pts.append({"wl": wl, "dn_min": ac["dn_min"], "dn_det": dn_det,
                            "eta": float(conversion(ac["dn_min"], dn_det, d["Lc"], wl))})
            deg = min(2, len(wls) - 1)
            dn_min_f = np.polyval(np.polyfit(wls, [p["dn_min"] for p in pts], deg), fine)
            dn_det_f = np.polyval(np.polyfit(wls, [p["dn_det"] for p in pts], deg), fine)
            eta = conversion(dn_min_f, dn_det_f, d["Lc"], fine)
            out.append({"m": d["m"], "wa": d["wa"], "points": pts, "wl": fine.tolist(),
                        "loss_dB": (-to_dB(eta)).tolist(),
                        "worst_residual_c_band_dB": float(to_dB(1 - eta[band]).max())})
            print(f"  TE0-TE{d['m']}  W_a = {d['wa']:4.0f} nm:  worst unconverted power in the C-band "
                  f"{out[-1]['worst_residual_c_band_dB']:6.1f} dB")
        self.res["wavelength"] = out
        self.save()

    def step_bend(self):
        """Bend loss of the access waveguide, which could set a lower limit on its width."""
        cfg, wl = self.cfg, self.cfg["wavelength"]
        out = []
        print("\n[bend] loss of the access waveguide per 90 degree bend")
        for wa in cfg["access_widths"]:
            n0 = self.n_iso(wa, wl)
            for r in cfg["bend_radii"]:
                key = f"bend2|{self.s.resolution}|{wl}|{wa}|{r}"   # bend2: loss referenced to the core radius
                if key not in self.cache:
                    try:
                        self.cache[key] = list(self.s.bend_loss(wa, r, wl, n_guess=n0))
                    except Exception as err:  # keep the rest of the study alive  # noqa: BLE001
                        print(f"  bend solve failed for W_a = {wa}, R = {r}: {err}")
                        self.cache[key] = [float("nan"), float("nan")]
                neff, loss = self.cache[key]
                per90 = loss * (math.pi / 2) * r * 1e-9            # dB/m (at the core) times the arc length in m
                out.append({"wa": wa, "radius": r, "neff": neff, "loss_dB_per_m": loss, "loss_dB_per_90deg": per90})
                print(f"  W_a = {wa:4.0f} nm, R = {r / 1e3:4.1f} um:  {loss:10.3g} dB/m  = {per90:9.3g} dB per 90 deg")
        self.res["bend"] = out
        self.save()

    def step_validate(self):
        """Checks that the numbers can be trusted: mesh convergence and published designs."""
        cfg, wl, gap, base = self.cfg, self.cfg["wavelength"], self.cfg["gap"], self.cfg["baseline"]
        val = {}
        d1 = next((d for d in self._designs() if d["m"] == 1 and d["wa"] == base), None)
        if d1 is None:
            print("\n[validate] skipped: needs the TE0-TE1 coupler at the baseline access width")
            return

        print("\n[validate] 1. Mesh convergence of the baseline TE0-TE1 coupler")
        print("  grid(nm)  n_eff(TE0, access)  W_bus*(nm)  L_c(um)")
        keep, rows = self.s.resolution, []
        for res in cfg["convergence_resolutions"]:
            self.s.resolution = res
            ac = self.anticrossing(base, gap, wl, d1["wb_star"])
            rows.append({"resolution": res, "n_a": self.n_iso(base, wl), "wb_star": ac["wb_star"],
                         "Lc": wl / (2 * ac["dn_min"])})
            print(f"  {res:6.0f}  {rows[-1]['n_a']:14.4f}  {ac['wb_star']:12.1f}  {rows[-1]['Lc'] / 1e3:8.2f}")
        self.s.resolution = keep
        val["convergence"] = rows

        w = WANG_2022
        print("\n[validate] 2. Published TE0-TE1 coupler (Wang et al. 2022: conventional ADC, "
              f"{w['access']} nm access, {w['gap']} nm gap)")
        print(f"  bus width, isolated phase matching:   {d1['wb_iso']:7.1f} nm    paper {w['bus']} nm "
              "(bus of its corrugated coupler)")
        print(f"  bus width, anticrossing (this study): {d1['wb_star']:7.1f} nm")
        print(f"  coupling length from supermodes:      {d1['Lc'] / 1e3:7.2f} um    paper {w['Lc_um']} um")
        val["wang"] = {"wb_iso": d1["wb_iso"], "wb_star": d1["wb_star"], "Lc": d1["Lc"], "paper": w}

        p = DAI_2013
        print("\n[validate] 3. Published TM0-TM1 coupler (Dai et al. 2013: "
              f"{p['access']} nm access, {p['gap']} nm gap, {p['wavelength']} nm)")
        saved = (self.s.side_margin, self.s.vert_margin, self.s.fixed_indices,
                 cfg["modes_single"], cfg["modes_coupled"])
        self.s.side_margin, self.s.vert_margin = 2000, 1500        # TM modes reach further out
        self.s.fixed_indices = (p["n_si"], p["n_sio2"])            # the paper's constant indices
        cfg["modes_single"], cfg["modes_coupled"] = 12, 14
        try:
            n_a = self.n_iso(p["access"], p["wavelength"], 0, "TM")
            wb = np.arange(900, 1151, 50, dtype=float)
            n_b = np.array([self.n_iso(x, p["wavelength"], 1, "TM") for x in wb])
            ok = np.isfinite(n_b)
            wb_iso = width_at_index(wb[ok], n_b[ok], n_a)
            ac = self.anticrossing(p["access"], p["gap"], p["wavelength"], wb_iso, "TM")
            lc = p["wavelength"] / (2 * ac["dn_min"])
            print(f"  bus width, isolated phase matching:   {wb_iso:7.1f} nm    paper {p['bus']} nm")
            print(f"  bus width, anticrossing:              {ac['wb_star']:7.1f} nm")
            print(f"  coupling length from supermodes:      {lc / 1e3:7.2f} um    paper {p['Lc_um']} um")
            print("  (The paper's lengths are straight sections from 3D FDTD. Its S-bends add coupling,")
            print("   so the straight section is shorter than the supermode coupling length.)")
            val["dai"] = {"wb_iso": wb_iso, "wb_star": ac["wb_star"], "Lc": lc, "paper": p}
        except Exception as err:  # report it and go on with the other checks  # noqa: BLE001
            print(f"  TM benchmark failed: {err}")
        finally:
            self.s.side_margin, self.s.vert_margin, self.s.fixed_indices = saved[:3]
            cfg["modes_single"], cfg["modes_coupled"] = saved[3:]

        if "tolerance" in self.res:
            print("\n[validate] 4. Re-solved tolerance against the first-order coupled-mode estimate")
            for t, d in zip(self.res["tolerance"], self._designs()):
                print(f"  TE0-TE{t['m']}  W_a = {t['wa']:4.0f} nm:  re-solved +/-{t['tol']:4.1f} nm   "
                      f"first-order +/-{d['tol_cmt']:4.1f} nm")
        self.res["validate"] = val
        self.save()

    def step_modes(self):
        """Mode fields of every coupler, saved for figures, and checks that the tolerance
        comes from the intended two-mode coupling and not from something else.

        For each design and each width error in cfg['mode_errors'] (same geometry rule as
        the tolerance step) three cross-sections are solved on the coupler's grid: the
        coupler (two supermodes), the access strip alone (TE0) and the bus strip alone
        (TE1 or TE2). Each supermode is fitted with the two strip modes. Checks:
          share     share of the upper supermode's power in the access mode, from the
                    fit, against the two-mode model of the tolerance step,
                    1/2 (1 - dn_det/dn_s). 0.5 is an even mixture (phase matched).
          dn_s      supermode index difference solved at this exact geometry, against
                    the anticrossing fit the tolerance step uses.
          residual  share of each supermode's field that the two strip modes do not
                    explain: a third mode taking part would show up here.
          edge      share of a mode's field within 300 nm of the window walls.
          tail      access mode alone: |Ex|^2 at the bus edge on the mid-plane, relative
                    to its peak. The coupling strength follows this tail.
        Fields go to <out>/modes/*.npz (read them with load_modes), the checks to
        results.json ('modes') and modes_summary.csv.
        """
        cfg, gap = self.cfg, self.cfg["gap"]
        folder = os.path.join(self.out, "modes")
        os.makedirs(folder, exist_ok=True)
        tol = {(t["m"], t["wa"]): t for t in self.res.get("tolerance", [])}
        print(f"\n[modes] width errors {cfg['mode_errors']} nm; fields saved in {folder}")
        print("                         dn_s (1e-3)     access share of    unconverted at   two-mode")
        print("                                         upper supermode    L_c (dB)         residual")
        print("  coupler  W_a   dW    solved  model     fields  model      fields  model    upper")
        rows = []
        for d in self._designs():
            t = tol.get((d["m"], d["wa"]))
            for dw in cfg["mode_errors"]:
                dw = float(dw)
                cores = [(0.0, d["wa"] + dw), (d["wa"] / 2 + gap + d["wb_star"] / 2, d["wb_star"] + dw)]
                tag = f"TE0-TE{d['m']}_wa{d['wa']:g}_dw{dw:+g}"
                path = os.path.join(folder, tag + ".npz")
                key = "|".join(str(v) for v in (
                    self.s.resolution, self.s.side_margin, self.s.vert_margin, self.s.h_si,
                    cfg["wavelength"], self.s.fixed_indices, cfg["mode_crop"],
                    ";".join(f"{c:.2f},{w:.2f}" for c, w in cores)))
                meta = None
                if os.path.exists(path):
                    try:
                        meta = load_modes(path)["meta"]
                    except Exception:  # an unreadable file is solved again  # noqa: BLE001
                        meta = None
                    if meta is not None and meta.get("key") != key:
                        meta = None                       # saved for another geometry or grid
                if meta is None:
                    meta = self._solve_mode_set(d, dw, cores, key, path, tag)
                r = self._mode_row(d, dw, meta, t)
                rows.append(r)
                print(f"  TE0-TE{d['m']}  {d['wa']:4.0f}  {dw:+4.0f}   {1e3 * r['dn_s']:6.2f} "
                      f"{1e3 * r['dn_s_model']:6.2f}     {r['share_upper']:5.3f}  {r['share_model']:5.3f}      "
                      f"{r['unconverted_fields_dB']:6.1f}  {r['unconverted_model_dB']:6.1f}   "
                      f"{100 * r['residual_upper']:5.2f} %")
        self.res["modes"] = rows
        self.save()
        self._modes_report(rows)

    def _guided_te(self, neff, te):
        """Indices of the guided TE modes, highest index first (neff is sorted)."""
        return [i for i in range(len(neff)) if neff[i] > N_GUIDED and te[i] > 0.5]

    def _solve_mode_set(self, d, dw, cores, key, path, tag, wl=None):
        """Solve a coupler and its two strips on one grid, check the fields, and save
        them to `path` (no file if path is None). Returns the checks (meta): per supermode
        the two-mode fit (share, residual, sign of the bus part) and the residual left
        when every guided mode of the two strips is used ('residual_all'); and the mode
        expansion of the straight section ('expansion', see expansion())."""
        s, cfg, m = self.s, self.cfg, d["m"]
        wl = wl or cfg["wavelength"]
        nc, tc, fc = s.mode_fields(cores, wl, cfg["modes_coupled"])
        na, ta, fa = s.mode_fields(cores[:1], wl, cfg["modes_single"], frame=cores)
        nb, tb, fb = s.mode_fields(cores[1:], wl, cfg["modes_single"], frame=cores)
        self.n_new += 3
        x, y = fc["x"], fc["y"]
        for f in (fa, fb):
            if f["x"].shape != x.shape or f["y"].shape != y.shape or not (
                    np.allclose(f["x"], x) and np.allclose(f["y"], y)):
                raise RuntimeError(f"{tag}: the strip solves are not on the coupler's grid")
        ga, gb, gc = self._guided_te(na, ta), self._guided_te(nb, tb), self._guided_te(nc, tc)
        if not ga or len(gb) <= m or len(gc) < 2:
            raise RuntimeError(f"{tag}: guided TE modes missing (access {len(ga)}, bus {len(gb)}, "
                               f"coupler {len(gc)})")
        n_a = self.n_iso(cores[0][1], wl)                 # picks the supermode pair, as in splitting()
        k = int(np.argmin(np.abs((nc[gc[:-1]] + nc[gc[1:]]) / 2 - n_a)))
        iu, il = gc[k], gc[k + 1]

        w = np.outer(cell_sizes(x), cell_sizes(y))       # area of each grid cell (nm^2)

        def mode(f, i):                                   # mode i of a solve, as EMode gives it (1 W)
            return {k: f[k][i] for k in ("Ex", "Ey", "Hx", "Hy")}

        (x_acc, _), (x_bus, w_bus) = cores
        lobe = (x_bus - w_bus / 2 + w_bus / (2 * (m + 1)), 0.0)   # centre of the bus lobe next to the gap
        acc, bus = mode(fa, ga[0]), mode(fb, gb[m])
        acc = rotated(acc, phase_at(acc, x, y, (x_acc, 0.0)))
        bus = rotated(bus, phase_at(bus, x, y, lobe))
        # Every guided mode of the two strips (TE and TM), for the test for a third mode
        basis = ([acc] + [mode(fa, i) for i in range(len(na)) if na[i] > N_GUIDED and i != ga[0]]
                 + [bus] + [mode(fb, i) for i in range(len(nb)) if nb[i] > N_GUIDED and i != gb[m]])
        out, checks = {"access": acc, "bus": bus}, {}
        for name, i in (("upper", iu), ("lower", il)):
            sup = mode(fc, i)
            alpha, beta, share, residual = decompose(sup, acc, bus, w)
            _, residual_all = decompose_many(sup, basis, w)
            out[name] = rotated(sup, np.conj(alpha) / abs(alpha))
            checks[name] = {"share": share, "residual": residual, "residual_all": residual_all,
                            "basis_modes": len(basis),
                            "bus_sign": int(np.sign(np.real(beta * np.conj(alpha))))}
        picked = {"access": (na, ta, ga[0]), "bus": (nb, tb, gb[m]), "upper": (nc, tc, iu), "lower": (nc, tc, il)}
        meta = {"key": key, "tag": tag, "resolution": s.resolution, "wavelength": wl, "h_si": s.h_si,
                "coupler": m, "access_width": d["wa"], "width_error": dw,
                "cores": [[float(c), float(cw)] for c, cw in cores],
                "modes": {n: {"neff": float(nn[i]), "te": float(tt[i])} for n, (nn, tt, i) in picked.items()},
                "checks": checks, "dn_s": float(nc[iu] - nc[il]),
                "tail_dB": level_dB(acc, x, y, x_bus - w_bus / 2),
                "edge_fraction": max(edge_fraction(f, x, y, w) for f in out.values()),
                "expansion": expansion(acc, bus, [mode(fc, i) for i in range(len(nc))], nc, w)}
        if path is not None:
            c = cfg["mode_crop"]
            xlim = (min(cc - cw / 2 for cc, cw in cores) - c, max(cc + cw / 2 for cc, cw in cores) + c)
            save_modes(path, x, y, out, meta, xlim, (-s.h_si / 2 - c, s.h_si / 2 + c))
        return meta

    # ------------------------------------------------- bus at the phase-matched width
    def _coupler_set(self, d, wb, dwa=0.0, dwb=0.0, wl=None):
        """Checks (with the mode expansion) of coupler d rebuilt with its bus at width wb:
        access W_a + dwa and bus wb + dwb with the centre lines fixed, so the gap is
        g - (dwa + dwb)/2; at wavelength wl (default: the design wavelength) and the
        solver's present silicon thickness. Cached in cache.json, without fields."""
        gap, wl = self.cfg["gap"], wl or self.cfg["wavelength"]
        cores = [(0.0, d["wa"] + dwa), (d["wa"] / 2 + gap + wb / 2, wb + dwb)]
        s = self.s
        key = "set2|" + "|".join(str(v) for v in (
            s.resolution, s.side_margin, s.vert_margin, s.h_si, wl, s.fixed_indices,
            ";".join(f"{c:.2f},{w:.2f}" for c, w in cores)))
        if key not in self.cache:
            self.cache[key] = self._solve_mode_set(d, dwa, cores, key, None, f"TE0-TE{d['m']} set", wl)
        return self.cache[key]

    def _matched(self):
        """The 'matched' results by (coupler, W_a); runs the step if needed."""
        if "matched" not in self.res:
            self.step_matched()
        return {(r["m"], r["wa"]): r for r in self.res["matched"]}

    def step_matched(self):
        """Tolerance of each coupler rebuilt with its bus at the phase-matched width.

        The 'modes' step shows that W*, the anticrossing minimum, is wider than the bus
        width at which the supermodes are an even mixture. Here each coupler is rebuilt
        with its bus at that width, W_pm, and its tolerance is taken from the fields:
          1. W_pm from an earlier 'matched' run or the 'modes' step, checked with one solve
             and corrected (at most twice) until the upper supermode's access share is
             0.5 +/- 0.02;
          2. for each dW in cfg['matched_errors'] (access W_a + dW, bus W_pm + dW,
             gap g - dW, centre lines fixed) the coupler and its two strips are solved;
             the access share s gives dn_det = (1 - 2 s) dn_s and
             dn_min = 2 sqrt(s (1 - s)) dn_s;
          3. the coupler length is L_pm = lambda / (2 dn_s) at dW = 0, and with quadratic
             fits of dn_min and dn_det over dW the converted power is the tolerance
             step's eta(dn_min, dn_det, L_pm);
          4. tolerance = largest |dW| for which 1 - eta stays below the limit.
        The same solves give, without the two-mode formula, the converted power of the
        mode expansion (every mode of the coupler cross-section, see expansion()) at L_pm,
        its best value over the length at dW = 0, and the tolerance read from it.
        """
        cfg, wl, lim = self.cfg, self.cfg["wavelength"], self.cfg["residual_limit_dB"]
        if "modes" not in self.res:
            self.step_modes()
        even = {(r["m"], r["wa"]): r["wb_even_fields"] for r in self.res["modes"] if r["dw"] == 0}
        before = {(r["m"], r["wa"]): r["wb_pm"] for r in self.res.get("matched", [])}
        errors = sorted(float(e) for e in cfg["matched_errors"])
        if 0.0 not in errors:
            errors = sorted(errors + [0.0])
        tol_w = {(t["m"], t["wa"]): t["tol"] for t in self.res.get("tolerance", [])}
        print(f"\n[matched] bus at the phase-matched width; width errors {errors} nm")
        print("  coupler  W_a    W*      W_pm   share   L_c(W*)  L_pm(um)  tolerance: model at W*  fields  expansion"
              "   expansion floor")
        out = []
        for d in self._designs():
            k = (d["m"], d["wa"])
            wb = before.get(k, even.get(k, d["wb_iso"]))
            meta = self._coupler_set(d, wb)               # check W_pm with one solve ...
            for _ in range(2):                            # ... and correct it at most twice
                s0 = meta["checks"]["upper"]["share"]
                if abs(s0 - 0.5) <= 0.02:
                    break
                wb -= (1 - 2 * s0) * meta["dn_s"] / d["s_b"]
                meta = self._coupler_set(d, wb)
            s0 = meta["checks"]["upper"]["share"]
            if abs(s0 - 0.5) > 0.02:
                print(f"  warning: TE0-TE{d['m']} W_a = {d['wa']:g} nm: access share {s0:.3f} "
                      f"after two corrections; W_pm = {wb:.1f} nm is kept")
            metas = [self._coupler_set(d, wb, dw, dw) for dw in errors]
            pts = [dict(field_point(mt), dw=dw) for dw, mt in zip(errors, metas)]
            p0 = next(p for p in pts if p["dw"] == 0)
            e0 = next(mt for dw, mt in zip(errors, metas) if dw == 0)["expansion"]
            L_pm = wl / (2 * p0["dn_s"])
            for p, mt in zip(pts, metas):
                p["eta"] = float(conversion(p["dn_min"], p["dn_det"], L_pm, wl))
                conv, rest = eta_expansion(mt["expansion"], L_pm, wl)
                p.update(eta_expansion=float(conv), access_expansion=float(rest),
                         captured=mt["expansion"]["captured"])
            fit = fit_tolerance(errors, pts, L_pm, wl, lim, cfg["tolerance_step"])
            lengths = L_pm * np.linspace(0.8, 1.2, 4001)
            best = eta_expansion(e0, lengths, wl)[0]
            j = int(np.argmax(best))
            lo, hi = tolerance_from_points(errors, [1 - p["eta_expansion"] for p in pts], lim)
            out.append({"m": d["m"], "wa": d["wa"], "wb_star": d["wb_star"], "wb_iso": d["wb_iso"], "wb_pm": float(wb),
                        "share0": p0["share"], "Lc_star": d["Lc"], "Lc_pm": float(L_pm), "points": pts, **fit,
                        "tol_model": tol_w.get(k, float("nan")),
                        "expansion_best_eta": float(best[j]), "expansion_best_L": float(lengths[j]),
                        "tol_expansion": float(min(-lo, hi)), "tol_expansion_lo": lo, "tol_expansion_hi": hi})
            r = out[-1]
            print(f"  TE0-TE{d['m']}  {d['wa']:4.0f}  {d['wb_star']:7.1f}  {wb:7.1f}  {p0['share']:5.3f}"
                  f"  {d['Lc'] / 1e3:7.2f}  {L_pm / 1e3:7.2f}        +/-{r['tol_model']:4.2f}"
                  f"    +/-{r['tol']:4.2f}   +/-{r['tol_expansion']:4.2f}"
                  f"      {to_dB(1 - r['expansion_best_eta']):6.1f} dB")
            self.save()                                   # keep the solved sets if a later one fails
        self.res["matched"] = out
        self.save()

    # ------------------------------------------- robustness of the phase-matched couplers
    def _field_tolerance(self, d, wb, x, sets, length=None, wl=None):
        """Points and tolerance (fit_tolerance) of coupler d over the errors x, from the
        solved sets (one per error). The length is L = lambda / (2 dn_s) at x = 0 unless
        given."""
        cfg = self.cfg
        wl = wl or cfg["wavelength"]
        x = [float(v) for v in x]
        pts = [dict(field_point(mt), dw=v) for v, mt in zip(x, sets)]
        order = np.argsort(x)
        x, pts = [x[i] for i in order], [pts[i] for i in order]
        p0 = next(p for p in pts if p["dw"] == 0)
        length = length or wl / (2 * p0["dn_s"])
        for p in pts:
            p["eta"] = float(conversion(p["dn_min"], p["dn_det"], length, wl))
        return {"m": d["m"], "wa": d["wa"], "wb": float(wb), "length": float(length), "share0": p0["share"],
                "points": pts, **fit_tolerance(x, pts, length, wl, cfg["residual_limit_dB"], cfg["tolerance_step"])}

    def step_iso(self):
        """Couplers built with the bus at W_iso, the width at which the isolated indices are
        equal (the usual design rule), instead of at W_pm. Same width errors and method as
        the 'matched' step; the length is lambda / (2 dn_s) of this coupler at dW = 0."""
        errors = sorted({float(e) for e in self.cfg["matched_errors"]} | {0.0})
        mat = self._matched()
        print(f"\n[iso] bus at W_iso (equal isolated indices); width errors {errors} nm")
        print("  coupler  W_a   W_iso    W_pm   share   tolerance at W_iso (lo, hi)   at W_pm")
        out = []
        for d in self._designs():
            sets = [self._coupler_set(d, d["wb_iso"], dw, dw) for dw in errors]
            r = self._field_tolerance(d, d["wb_iso"], errors, sets)
            r["wb_pm"] = mat[(d["m"], d["wa"])]["wb_pm"] if (d["m"], d["wa"]) in mat else float("nan")
            out.append(r)
            tp = mat.get((d["m"], d["wa"]), {}).get("tol", float("nan"))
            print(f"  TE0-TE{d['m']}  {d['wa']:4.0f}  {d['wb_iso']:7.1f}  {r['wb_pm']:7.1f}  {r['share0']:5.3f}"
                  f"   +/-{r['tol']:4.2f} ({r['tol_lo']:+5.2f}, {r['tol_hi']:+5.2f})        +/-{tp:4.2f}")
            self.save()
        self.res["iso"] = out
        self.save()

    def step_split(self):
        """Width error of one waveguide only, for the couplers at W_pm (fields): the access
        alone (W_a + e, bus unchanged) and the bus alone (W_pm + e, access unchanged), each
        with its centre line fixed (gap g - e/2), at the length L_pm. Shows how much of the
        tolerance comes from the two waveguides moving together."""
        cfg, wl = self.cfg, self.cfg["wavelength"]
        errors = sorted({float(e) for e in cfg["split_errors"]} | {0.0})
        mat = self._matched()
        print(f"\n[split] one waveguide wrong; errors {errors} nm")
        print("  coupler  W_a    tolerance: both   access only   bus only")
        out = []
        for d in self._designs():
            r = mat.get((d["m"], d["wa"]))
            if r is None:
                continue
            row = {"m": d["m"], "wa": d["wa"], "wb_pm": r["wb_pm"], "tol_both": r["tol"]}
            for kind in ("access", "bus"):
                sets = [self._coupler_set(d, r["wb_pm"], e if kind == "access" else 0.0,
                                          e if kind == "bus" else 0.0) for e in errors]
                row[kind] = self._field_tolerance(d, r["wb_pm"], errors, sets, r["Lc_pm"], wl)
            out.append(row)
            print(f"  TE0-TE{d['m']}  {d['wa']:4.0f}     +/-{r['tol']:5.2f}       +/-{row['access']['tol']:5.2f}"
                  f"      +/-{row['bus']['tol']:5.2f}")
            self.save()
        self.res["split"] = out
        self.save()

    def step_thickness(self):
        """Silicon thickness error dt (both waveguides, widths nominal) for the couplers at
        W_pm (fields), at the length L_pm: the tolerance in dt."""
        cfg, wl = self.cfg, self.cfg["wavelength"]
        errors = sorted({float(e) for e in cfg["thickness_errors"]} | {0.0})
        mat = self._matched()
        keep = self.s.h_si
        print(f"\n[thickness] silicon {keep} nm + dt, dt = {errors} nm")
        out = []
        try:
            for d in self._designs():
                r = mat.get((d["m"], d["wa"]))
                if r is None:
                    continue
                sets = []
                for dt in errors:
                    self.s.h_si = keep + dt
                    sets.append(self._coupler_set(d, r["wb_pm"]))
                self.s.h_si = keep
                row = self._field_tolerance(d, r["wb_pm"], errors, sets, r["Lc_pm"], wl)
                out.append(row)
                print(f"  TE0-TE{d['m']}  W_a = {d['wa']:4.0f} nm: thickness tolerance +/-{row['tol']:5.2f} nm "
                      f"({row['tol_lo']:+.2f}, {row['tol_hi']:+.2f})")
                self.save()
        finally:
            self.s.h_si = keep
        self.res["thickness"] = out
        self.save()

    def step_band(self):
        """Width tolerance over the whole C-band, for the couplers at W_pm (fields).

        The 'matched' points (1550 nm) and solves at the other cfg['band_wavelengths']
        for the errors cfg['band_errors'] give dn_min and dn_det as quadratics in the
        wavelength and dW together (with the cross term). At the fixed length L_pm, the
        worst unconverted power over the C-band (1 nm steps) is found for every dW; the
        tolerance is the largest |dW| for which that worst value stays below the limit.
        """
        cfg, wl0, lim = self.cfg, self.cfg["wavelength"], self.cfg["residual_limit_dB"]
        mat = self._matched()
        lam = np.arange(cfg["c_band"][0], cfg["c_band"][1] + 0.5, 1.0)
        print(f"\n[band] wavelengths {cfg['band_wavelengths']} nm, width errors {cfg['band_errors']} nm; "
              f"C-band {cfg['c_band']}")
        print("  coupler  W_a   worst in C-band at dW = 0   width tolerance: 1550 nm   whole C-band")
        out = []
        for d in self._designs():
            r = mat.get((d["m"], d["wa"]))
            if r is None:
                continue
            pts = [dict(p, wl=float(wl0)) for p in r["points"]]
            for wl in cfg["band_wavelengths"]:
                if wl == wl0:
                    continue
                for dw in cfg["band_errors"]:
                    meta = self._coupler_set(d, r["wb_pm"], float(dw), float(dw), wl)
                    pts.append(dict(field_point(meta), dw=float(dw), wl=float(wl)))
            u = np.array([(p["wl"] - wl0) / 10 for p in pts])
            v = np.array([p["dw"] for p in pts])
            basis = np.column_stack([np.ones_like(u), u, v, u * u, v * v, u * v])
            cm = np.linalg.lstsq(basis, [p["dn_min"] for p in pts], rcond=None)[0]
            cd = np.linalg.lstsq(basis, [p["dn_det"] for p in pts], rcond=None)[0]
            rms = float(np.sqrt(np.mean((basis @ cd - [p["dn_det"] for p in pts]) ** 2)))
            fine = np.round(np.arange(-max(np.abs(v)), max(np.abs(v)) + 1e-9, cfg["tolerance_step"]), 6)
            U, V = np.meshgrid((lam - wl0) / 10, fine)
            B = [np.ones_like(U), U, V, U * U, V * V, U * V]
            dn_min = sum(c * b for c, b in zip(cm, B))
            dn_det = sum(c * b for c, b in zip(cd, B))
            unconverted = to_dB(1 - conversion(dn_min, dn_det, r["Lc_pm"], lam[None, :]))
            worst = unconverted.max(axis=1)
            lo, hi = tolerance_sides(fine, worst, lim)
            i0 = int(np.argmin(np.abs(fine)))
            out.append({"m": d["m"], "wa": d["wa"], "wb_pm": r["wb_pm"], "Lc_pm": r["Lc_pm"], "points": pts,
                        "fit_dn_min": cm.tolist(), "fit_dn_det": cd.tolist(), "fit_rms_dn_det": rms,
                        "wl": lam.tolist(), "unconverted_dW0_dB": unconverted[i0].tolist(),
                        "worst_c_band_dW0_dB": float(worst[i0]), "dw": fine[::10].tolist(),
                        "worst_dB": worst[::10].tolist(), "tol": float(min(-lo, hi)), "tol_lo": float(lo),
                        "tol_hi": float(hi), "tol_1550": r["tol"]})
            print(f"  TE0-TE{d['m']}  {d['wa']:4.0f}   {worst[i0]:8.1f} dB                     "
                  f"+/-{r['tol']:5.2f}        +/-{out[-1]['tol']:5.2f}")
            self.save()
        self.res["band"] = out
        self.save()

    def step_converge(self):
        """Grid convergence of the quantities the conclusions rest on, for the couplers in
        cfg['converge_designs'] on the grids cfg['converge_resolutions']: n_a, the slopes
        S_a (central difference over +/-10 nm) and S_m, W_iso (bus TEm solved 10 nm either
        side of the study's W_iso, quadratic root), the anticrossing W*, dn_min and L_c,
        the first-order tolerance, and W_pm from the fields: W* moved by the detuning the
        fields show at W*, then checked with one more solve (its share is kept)."""
        cfg, wl, gap, lim = self.cfg, self.cfg["wavelength"], self.cfg["gap"], self.cfg["residual_limit_dB"]
        des = {(d["m"], d["wa"]): d for d in self._designs()}
        keep, out = self.s.resolution, []
        print(f"\n[converge] grids {cfg['converge_resolutions']} nm")
        print("  coupler  W_a  grid   W_iso     W*      W_pm   L_c(um)  S_a-S_m(1e-3/nm)  first-order tol"
              "  share at W_pm")
        try:
            for m, wa in cfg["converge_designs"]:
                d = des.get((m, wa))
                if d is None:
                    print(f"  TE0-TE{m} W_a = {wa} nm is not among the designs: skipped")
                    continue
                for res in cfg["converge_resolutions"]:
                    self.s.resolution = res
                    n_a = self.n_iso(wa, wl)
                    s_a = (self.n_iso(wa + 10, wl) - self.n_iso(wa - 10, wl)) / 20
                    wb3 = d["wb_iso"] + np.array([-10.0, 0.0, 10.0])
                    q = np.polyfit(wb3 - d["wb_iso"], [self.n_iso(w, wl, m) - n_a for w in wb3], 2)
                    roots = [z.real for z in np.roots(q) if abs(z.imag) < 1e-12]
                    r0 = min(roots, key=abs)
                    wb_iso, s_m = d["wb_iso"] + r0, float(np.polyval(np.polyder(q), r0))
                    ac = self.anticrossing(wa, gap, wl, wb_iso)
                    lc = wl / (2 * ac["dn_min"])
                    dw = np.arange(0, 40 + cfg["tolerance_step"] / 2, cfg["tolerance_step"])
                    tol1 = symmetric_tolerance(dw, to_dB(1 - conversion(ac["dn_min"], (s_a - s_m) * dw, lc, wl)), lim)
                    dd = dict(d, wb_iso=wb_iso, wb_star=ac["wb_star"], s_b=s_m, Lc=lc)
                    p1 = field_point(self._coupler_set(dd, ac["wb_star"]))
                    wb_pm = ac["wb_star"] - p1["dn_det"] / s_m
                    p2 = field_point(self._coupler_set(dd, wb_pm))
                    out.append({"m": m, "wa": wa, "resolution": res, "n_a": n_a, "s_a": s_a, "s_b": s_m,
                                "wb_iso": float(wb_iso), "wb_star": ac["wb_star"], "dn_min": ac["dn_min"], "Lc": lc,
                                "tol_first_order": tol1, "wb_pm": float(wb_pm), "share_at_wb_pm": p2["share"]})
                    print(f"  TE0-TE{m}  {wa:4.0f}  {res:4g}  {wb_iso:7.1f}  {ac['wb_star']:7.1f}  {wb_pm:7.1f}"
                          f"  {lc / 1e3:7.2f}      {1e3 * (s_a - s_m):6.3f}            +/-{tol1:5.2f}        "
                          f"{p2['share']:5.3f}")
                    self.save()
        finally:
            self.s.resolution = keep
        self.res["converge"] = out
        self.save()

    def _model_at(self, t, dw):
        """dn_min and dn_det of the tolerance step's two-mode model at width error dw."""
        pts = t["points"]
        p = next((p for p in pts if abs(p["dw"] - dw) < 1e-9), None)
        if p is not None:
            return p["dn_min"], p["dn_det"]
        e = [p["dw"] for p in pts]
        if not min(e) <= dw <= max(e):
            return float("nan"), float("nan")
        deg = min(2, len(e) - 1)
        return (float(np.polyval(np.polyfit(e, [p["dn_min"] for p in pts], deg), dw)),
                float(np.polyval(np.polyfit(e, [p["dn_det"] for p in pts], deg), dw)))

    def _mode_row(self, d, dw, meta, t) -> dict[str, Any]:
        """One line of the field checks, next to the two-mode model of the tolerance step.

        In two-mode coupled-mode theory the upper supermode's access share s fixes the
        detuning, dn_det = (1 - 2 s) dn_s (= n_bus - n_access; > 0: the bus is too wide),
        and the largest convertible power, 4 s (1 - s). At the nominal coupler length L_c:
            eta = 4 s (1 - s) sin^2(pi dn_s L_c / lambda)
        which is the tolerance step's formula with the mixing measured on the fields.
        """
        ck, md, wl = meta["checks"], meta["modes"], self.cfg["wavelength"]
        s_u, dn_s = ck["upper"]["share"], meta["dn_s"]
        eta = 4 * s_u * (1 - s_u) * np.sin(np.pi * dn_s * d["Lc"] / wl) ** 2
        row = {"m": d["m"], "wa": d["wa"], "dw": dw, "file": f"modes/{meta['tag']}.npz",
               "wb_star": d["wb_star"], "wb_iso": d["wb_iso"], "s_b": d["s_b"], "Lc": d["Lc"],
               "n_access": md["access"]["neff"], "n_bus": md["bus"]["neff"],
               "n_upper": md["upper"]["neff"], "n_lower": md["lower"]["neff"],
               "te_upper": md["upper"]["te"], "te_lower": md["lower"]["te"], "dn_s": dn_s,
               "share_upper": s_u, "share_lower": ck["lower"]["share"],
               "residual_upper": ck["upper"]["residual"], "residual_lower": ck["lower"]["residual"],
               "bus_sign_upper": ck["upper"]["bus_sign"], "bus_sign_lower": ck["lower"]["bus_sign"],
               "dn_det_fields": (1 - 2 * s_u) * dn_s, "eta_fields": float(eta),
               "unconverted_fields_dB": float(to_dB(1 - eta)),
               "tail_dB": meta["tail_dB"], "edge_fraction": meta["edge_fraction"]}
        # Bus width at which the nominal coupler's supermodes would be an even mixture:
        # W* moved by the detuning the fields show, over the bus slope dn/dW.
        row["wb_even_fields"] = float(d["wb_star"] - row["dn_det_fields"] / d["s_b"]) if dw == 0 else float("nan")
        dn_min, dn_det = self._model_at(t, dw) if t else (float("nan"), float("nan"))
        dn_s_model = float(np.hypot(dn_min, dn_det))
        eta_model = float(conversion(dn_min, dn_det, d["Lc"], wl))
        row.update(dn_min_model=dn_min, dn_det_model=dn_det, dn_s_model=dn_s_model,
                   share_model=0.5 * (1 - dn_det / dn_s_model) if dn_s_model > 0 else float("nan"),
                   eta_model=eta_model,
                   unconverted_model_dB=float(to_dB(1 - eta_model)) if np.isfinite(eta_model) else float("nan"))
        return row

    def _modes_report(self, rows):
        """Summary of the field checks, and modes_summary.csv."""
        fin = [r for r in rows if np.isfinite(r["share_model"])]
        res = max(max(r["residual_upper"], r["residual_lower"]) for r in rows)
        sign = all(r["bus_sign_upper"] > 0 and r["bus_sign_lower"] < 0 for r in rows)
        print("\n  Is the coupling the intended two-mode coupling?")
        print(f"    The two strip modes leave at most {100 * res:.2f} % of a supermode's |E|^2 unexplained "
              "(largest residual).")
        if fin:
            dn = max(abs(r["dn_s"] - r["dn_s_model"]) / r["dn_s_model"] for r in fin)
            print(f"    Supermode splitting solved at the exact geometry against the anticrossing fit: "
                  f"largest difference {100 * dn:.1f} %.")
        print(f"    Upper supermode in phase and lower in anti-phase across the gap in every case: {sign}.")
        print(f"    Lowest TE fraction of a supermode {min(min(r['te_upper'], r['te_lower']) for r in rows):.3f}; "
              f"largest share of a field within 300 nm of the window walls "
              f"{max(r['edge_fraction'] for r in rows):.1e}.")
        nominal = [r for r in rows if r["dw"] == 0]
        tails = {r["wa"]: r["tail_dB"] for r in nominal}
        if tails:
            print("  Why the coupling is stronger: |Ex|^2 of the access mode alone at the bus edge, "
                  "relative to its peak:")
            print("    " + ", ".join(f"{wa:.0f} nm: {v:.1f} dB" for wa, v in sorted(tails.items())))
        if nominal:
            print("  Phase matching of the nominal designs (dW = 0). The model assumes the upper supermode is")
            print("  an even mixture (access share 0.5) at the anticrossing minimum W*. The fields give:")
            print("    coupler  W_a   access share  unconverted   bus width (nm): anticrossing  isolated   "
                  "even mixture")
            print("                   (fields)      at L_c (dB)                   minimum W*    W_iso      (fields)")
            for r in nominal:
                print(f"    TE0-TE{r['m']}  {r['wa']:4.0f}     {r['share_upper']:5.3f}      "
                      f"{r['unconverted_fields_dB']:6.1f}                     {r['wb_star']:7.1f}     "
                      f"{r['wb_iso']:7.1f}     {r['wb_even_fields']:7.1f}")
            print("    'even mixture' is W* moved by the detuning the fields show, dn_det = (1 - 2 share) dn_s,")
            print("    divided by the bus slope dn/dW.")
        if fin:
            ds = max(abs(r["share_upper"] - r["share_model"]) for r in fin)
            print(f"  Access share of the upper supermode, fields against the model: largest difference {ds:.3f}.")
        else:
            print("  No tolerance results: the fields were not compared with the two-mode model.")

        path = os.path.join(self.out, "modes_summary.csv")
        cols = [("coupler", lambda r: f"TE0-TE{r['m']}"), ("access_width_nm", lambda r: f"{r['wa']:g}"),
                ("width_error_nm", lambda r: f"{r['dw']:g}"), ("n_upper", lambda r: f"{r['n_upper']:.5f}"),
                ("n_lower", lambda r: f"{r['n_lower']:.5f}"),
                ("dn_s_solved", lambda r: f"{r['dn_s']:.6f}"), ("dn_s_model", lambda r: f"{r['dn_s_model']:.6f}"),
                ("access_share_upper_fields", lambda r: f"{r['share_upper']:.4f}"),
                ("access_share_upper_model", lambda r: f"{r['share_model']:.4f}"),
                ("access_share_lower_fields", lambda r: f"{r['share_lower']:.4f}"),
                ("detuning_fields", lambda r: f"{r['dn_det_fields']:.6f}"),
                ("detuning_model", lambda r: f"{r['dn_det_model']:.6f}"),
                ("unconverted_at_Lc_fields_dB", lambda r: f"{r['unconverted_fields_dB']:.2f}"),
                ("unconverted_at_Lc_model_dB", lambda r: f"{r['unconverted_model_dB']:.2f}"),
                ("residual_upper", lambda r: f"{r['residual_upper']:.5f}"),
                ("residual_lower", lambda r: f"{r['residual_lower']:.5f}"),
                ("te_fraction_upper", lambda r: f"{r['te_upper']:.4f}"),
                ("te_fraction_lower", lambda r: f"{r['te_lower']:.4f}"),
                ("access_tail_at_bus_dB", lambda r: f"{r['tail_dB']:.2f}"),
                ("edge_fraction", lambda r: f"{r['edge_fraction']:.2e}"),
                ("bus_width_even_mixture_nm",
                 lambda r: f"{r['wb_even_fields']:.1f}" if np.isfinite(r["wb_even_fields"]) else ""),
                ("file", lambda r: r["file"])]
        with open(path, "w") as f:
            f.write(",".join(c for c, _ in cols) + "\n")
            for r in rows:
                f.write(",".join(fn(r) for _, fn in cols) + "\n")
        print(f"  Mode summary table: {path}")

    def step_plots(self):
        import plots
        plots.make_all(self.res, self.cfg, self.out)

    def write_summary(self):
        """One table with the main numbers, as CSV."""
        if not {"design", "tolerance"} <= set(self.res):
            return
        wav = {(w["m"], w["wa"]): w for w in self.res.get("wavelength", [])}
        mat = {(r["m"], r["wa"]): r for r in self.res.get("matched", [])}
        path = os.path.join(self.out, "summary.csv")
        with open(path, "w") as f:
            f.write("coupler,access_width_nm,bus_width_nm,coupling_length_um,kappa_per_um,"
                    "sensitivity_mismatch_per_nm,tolerance_nm,tolerance_is_lower_bound,"
                    "tolerance_first_order_nm,worst_residual_c_band_dB"
                    + (",bus_width_phase_matched_nm,coupling_length_phase_matched_um,"
                       "tolerance_phase_matched_nm" if mat else "") + "\n")
            for d, t in zip(self._designs(), self.res["tolerance"]):
                w = wav.get((d["m"], d["wa"]), {})
                f.write(f"TE0-TE{d['m']},{d['wa']},{d['wb_star']:.1f},{d['Lc'] / 1e3:.2f},"
                        f"{d['kappa_per_um']:.4f},{d['s_a'] - d['s_b']:.5f},{t['tol']:.2f},"
                        f"{t['tol_is_lower_bound']},{d['tol_cmt']:.2f},"
                        f"{w.get('worst_residual_c_band_dB', float('nan')):.1f}")
                if mat:
                    r = mat.get((d["m"], d["wa"]))
                    f.write(f",{r['wb_pm']:.1f},{r['Lc_pm'] / 1e3:.2f},{r['tol']:.2f}" if r else ",,,")
                f.write("\n")
        print(f"\nSummary table: {path}")


STEPS = ["sweep", "design", "tolerance", "wavelength", "bend", "validate", "modes", "matched",
         "iso", "split", "band", "thickness", "converge", "plots"]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--quick", action="store_true", help="coarse grid and fewer points")
    ap.add_argument("--steps", default=",".join(STEPS), help="comma-separated: check," + ",".join(STEPS))
    ap.add_argument("--resolution", type=float, help="grid step in nm (overrides the configuration)")
    ap.add_argument("--couplers", default="1,2", help="which couplers to run: 1 = TE0-TE1, 2 = TE0-TE2")
    ap.add_argument("--access", help="access widths in nm, comma-separated (overrides the configuration)")
    ap.add_argument("--out", help="results folder (default results_emode[_quick] next to this script)")
    args = ap.parse_args()

    cfg = dict(CFG, **(QUICK if args.quick else {}))
    if args.resolution:                               # 10, not 10.0: the cache keys contain it as text
        cfg["resolution"] = int(args.resolution) if args.resolution.is_integer() else args.resolution
    cfg["couplers"] = [int(c) for c in args.couplers.split(",")]
    if args.access:
        cfg["access_widths"] = [float(w) for w in args.access.split(",")]
    steps = [s.strip() for s in args.steps.split(",") if s.strip()]
    # Default results folder next to this script, so the run finds earlier results
    # (and its cache) wherever it is started from.
    outdir = args.out or os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                      "results_emode" + ("_quick" if args.quick else ""))

    if steps == ["plots"]:
        import plots
        with open(os.path.join(outdir, "results.json")) as f:
            plots.make_all(json.load(f), cfg, outdir)
        return
    os.makedirs(outdir, exist_ok=True)
    from solver_emode import EModeSolver
    solver = EModeSolver(resolution=cfg["resolution"], save_path=outdir)       # adc_study.eph goes there

    study, t0 = Study(solver, cfg, outdir), time.time()
    try:
        for step in steps:
            getattr(study, f"step_{step}")()
        study.write_summary()
    finally:
        study.save()
        solver.close()
    print(f"\nDone in {(time.time() - t0) / 60:.1f} min, {study.n_new} new mode solves. Results in {outdir}/")


if __name__ == "__main__":
    main()
