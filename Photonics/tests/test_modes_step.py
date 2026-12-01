"""The 'modes' and 'matched' steps through the EMode code path, and the mode-field
functions in adc_study.py. The test double of emodeconnection answers with a made-up
coupled-mode model (no mode solver), so this tests the Python, not EMode's numbers.

    python tests/test_modes_step.py
"""
import importlib
import os
import sys
import tempfile

import numpy as np

here = os.path.dirname(os.path.abspath(__file__))
study = next(p for p in (os.path.join(here, ".."), os.path.join(here, "..", "adc-emode-study"))
             if os.path.exists(os.path.join(p, "adc_study.py")))
sys.path.insert(0, os.path.join(here, "mock_emode"))
sys.path.insert(0, os.path.abspath(study))
# Imported only now that the paths are set: the study and the solver under test.
adc_study = importlib.import_module("adc_study")
plots = importlib.import_module("plots")
EModeSolver = importlib.import_module("solver_emode").EModeSolver

# 1. Cell sizes add up to the span of the grid, uniform or not.
for x in (np.arange(5.0, 100, 10), np.array([0.0, 10, 30, 35, 60])):
    assert abs(adc_study.cell_sizes(x).sum() - (x[-1] - x[0] + (x[1] - x[0]) / 2 + (x[-1] - x[-2]) / 2)) < 1e-9

# 2. A symmetric coupler's supermodes are exactly even mixtures of the two strip modes.
s = EModeSolver(resolution=20)
pair = [(0.0, 400.0), (600.0, 400.0)]
nc, tc, fc = s.mode_fields(pair, 1550, 6)
na, ta, fa = s.mode_fields(pair[:1], 1550, 6, frame=pair)
nb, tb, fb = s.mode_fields(pair[1:], 1550, 6, frame=pair)
w = np.outer(adc_study.cell_sizes(fc["x"]), adc_study.cell_sizes(fc["y"]))


def pick(f, i):
    return {"Ex": f["Ex"][i], "Ey": f["Ey"][i]}


A, B = pick(fa, 0), pick(fb, 0)
for i in (0, 1):
    _, _, share, residual = adc_study.decompose(pick(fc, i), A, B, w)
    assert abs(share - 0.5) < 2e-3 and residual < 0.02, (i, share, residual)
print("symmetric coupler: both supermodes are 50/50 mixtures")

# 3. The test double scales every mode to 1 W, as EMode does and the study relies on;
#    and the phase alignment makes a mode real, positive at the chosen point.
raw = s.em.get_fields(["Ex", "Ey", "Hx", "Hy"]).field          # the last solve: the bus strip alone
k = int(np.argmax(s.em.get("effective_index")))
power = 0.5 * np.real(np.sum((raw[0, k] * np.conj(raw[3, k]) - raw[1, k] * np.conj(raw[2, k])) * w))
assert abs(power - 1) < 1e-9, power
Ar = adc_study.rotated(A, adc_study.phase_at(A, fc["x"], fc["y"], (0.0, 0.0)))
assert np.abs(np.imag(Ar["Ex"])).max() < 1e-9 * np.abs(Ar["Ex"]).max()
assert np.real(Ar["Ex"][np.argmin(abs(fc["x"])), np.argmin(abs(fc["y"]))]) > 0

# 4. The whole step through the EMode code path, on a small coarse study.
cfg = dict(adc_study.CFG, **adc_study.QUICK)
cfg.update(resolution=40, couplers=[1], access_widths=[400], mode_errors=[-10, 0, 10])
out = tempfile.mkdtemp()
st = adc_study.Study(EModeSolver(resolution=40, save_path=out), cfg, out)
for step in ("design", "tolerance", "modes"):
    getattr(st, f"step_{step}")()
rows = st.res["modes"]
assert [r["dw"] for r in rows] == [-10, 0, 10]
for r in rows:
    assert r["residual_upper"] < 0.05 and r["residual_lower"] < 0.05, r
    assert r["bus_sign_upper"] > 0 > r["bus_sign_lower"], "upper not in phase or lower not in anti-phase"
    assert abs(r["dn_s"] - r["dn_s_model"]) / r["dn_s_model"] < 0.05, (r["dn_s"], r["dn_s_model"])
    assert r["edge_fraction"] < 1e-2 and r["te_upper"] > 0.8
up = [r["share_upper"] for r in rows]
assert up[0] < up[1] < up[2], f"access share should grow with dW (access index grows faster): {up}"
data = adc_study.load_modes(os.path.join(out, rows[1]["file"]))
assert set(data["modes"]) == {"access", "bus", "upper", "lower"}
assert data["modes"]["upper"]["Ex"].shape == (data["x"].size, data["y"].size)
print("modes step through the EMode code path: shares", [round(u, 3) for u in up])

# 5. A rerun reuses the saved fields: no new solve.
st2 = adc_study.Study(EModeSolver(resolution=40, save_path=out), cfg, out)
st2.step_modes()
assert st2.n_new == 0, st2.n_new

# 5b. The coupler rebuilt at the phase-matched width: an even mixture at dW = 0, and a tolerance.
cfg["matched_errors"] = [-10, 0, 10]
st.step_matched()
m0 = st.res["matched"][0]
assert abs(m0["share0"] - 0.5) <= 0.02, m0["share0"]
assert m0["wb_pm"] < m0["wb_star"] + 1 and 0 < m0["tol"] <= 10, (m0["wb_pm"], m0["wb_star"], m0["tol"])
assert [p["dw"] for p in m0["points"]] == [-10, 0, 10]
print(f"matched: W* {m0['wb_star']:.1f} -> W_pm {m0['wb_pm']:.1f} nm, share {m0['share0']:.3f}, "
      f"tolerance +/-{m0['tol']:.2f} nm (model at W* +/-{m0['tol_model']:.2f})")

# 5c. Tolerances are read between grid points: a linear residual crosses the limit exactly.
dw = np.arange(-10, 10.001, 0.5)
lo, hi = adc_study.tolerance_sides(dw, np.where(dw < 0, -20 - 2 * dw, -20 + 1.5 * dw), -15.0)
assert abs(lo + 2.5) < 1e-9 and abs(hi - 10 / 3) < 1e-9, (lo, hi)
assert abs(adc_study.symmetric_tolerance(dw, -20 + np.abs(dw), -15.0) - 5) < 1e-9
assert abs(adc_study.symmetric_tolerance(dw[dw >= 0], -20 + dw[dw >= 0], -15.0) - 5) < 1e-9   # one-sided
lo, hi = adc_study.tolerance_from_points([-10, 0, 10], [0.2, 0.0, 0.05], -15.0)
assert -10 < lo < 0 < hi < 10 and abs(lo) < hi, (lo, hi)

# 5d. The mode expansion: the expanded input carries the input power; at dW = 0 it converts as
#     the two-mode formula does (the test double is a coupled-mode model, so they should agree).
for p in m0["points"]:
    assert abs(p["captured"] - 1) < 1e-3, p["captured"]
    assert abs(p["eta_expansion"] - p["eta"]) < 0.02, (p["dw"], p["eta_expansion"], p["eta"])
    assert p["residual_all"] <= p["residual"] + 1e-12
assert m0["expansion_best_eta"] > 0.99 and 0 < m0["tol_expansion"] <= 10

# 5e. The robustness steps run on the same coupler.
cfg.update(split_errors=[-10, 10], thickness_errors=[-10, 10], band_wavelengths=[1530, 1550, 1565],
           band_errors=[-10, 0, 10], converge_designs=[[1, 400]], converge_resolutions=[40])
for step in ("iso", "split", "band", "thickness", "converge"):
    getattr(st, f"step_{step}")()
iso, sp, band, th, cv = (st.res[k][0] for k in ("iso", "split", "band", "thickness", "converge"))
assert abs(iso["wb"] - st.res["design"][0]["wb_iso"]) < 1e-9 and iso["tol"] > 0
assert set(sp) >= {"access", "bus"} and sp["access"]["tol"] > 0 and sp["bus"]["tol"] > 0
assert band["tol"] <= band["tol_1550"] + 1e-9 and len(band["unconverted_dW0_dB"]) == len(band["wl"])
assert th["tol_is_lower_bound"], "the test double has no thickness dependence: the tolerance is the range end"
assert abs(cv["wb_star"] - st.res["design"][0]["wb_star"]) < 1e-6, "converge at the study grid must repeat the design"
print(f"robustness: W_iso +/-{iso['tol']:.2f}, access only +/-{sp['access']['tol']:.2f}, "
      f"bus only +/-{sp['bus']['tol']:.2f}, C-band +/-{band['tol']:.2f} nm (1550 nm +/-{band['tol_1550']:.2f})")

# 6. The figures render from the saved results.
plots.make_all(st.res, cfg, out)
for name in ("fig8_modes_TE0-TE1", "fig10_supermodes_width_error", "fig11_mode_checks", "fig12_tolerance_fields",
             "fig13_tolerance_matched"):
    assert os.path.exists(os.path.join(out, name + ".png")), name
print("all modes-step checks passed; output in", out)
