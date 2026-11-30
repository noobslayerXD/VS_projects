"""
Figures and tables for the design-study report (Photonics/mdm-design-study/report.tex).

Reads the EMode results (results_emode/) and writes report-sized PDF figures and
LaTeX table bodies:

    ../mdm-design-study/figures/report_*.pdf
    ../mdm-design-study/generated/table_designs.tex      Table 1: the couplers at W_pm
    ../mdm-design-study/generated/table_robust.tex       Table 2: their robustness

    python report_figures.py

It also prints the numbers quoted in the report text. Rerun it after a new EMode run;
the report picks the new files up on the next build.
"""
import json
import os

import matplotlib.pyplot as plt
import numpy as np
from matplotlib.lines import Line2D

import plots
from adc_study import conversion, load_modes, symmetric_tolerance
from plots import COUPLER, _field_panel

plt.switch_backend("Agg")                         # draw to files only: no windows, works without a display

HERE = os.path.dirname(os.path.abspath(__file__))
EMODE = os.path.join(HERE, "results_emode")
REPORT = os.path.join(HERE, "..", "mdm-design-study")
FIGS = os.path.join(REPORT, "figures")
GEN = os.path.join(REPORT, "generated")
TEXTWIDTH = 6.5                                   # inches; LaTeX scales to the 17 cm (6.69 in) text width

# DejaVu Sans ships with matplotlib, so the figures look the same on any machine.
plt.rcParams.update({"font.family": "DejaVu Sans", "mathtext.fontset": "dejavusans",
                     "font.size": 7.5, "axes.titlesize": 7.8, "axes.labelsize": 7.5, "legend.fontsize": 6.6,
                     "xtick.labelsize": 7, "ytick.labelsize": 7,
                     "lines.linewidth": 1.4, "lines.markersize": 4.6, "lines.markeredgewidth": 0.9,
                     "savefig.dpi": 300, "pdf.fonttype": 42})


def load(folder):
    with open(os.path.join(folder, "results.json")) as f:
        return json.load(f)


def save(fig, name):
    os.makedirs(FIGS, exist_ok=True)
    path = os.path.join(FIGS, name)
    fig.savefig(path, bbox_inches="tight", pad_inches=0.02)
    plt.close(fig)
    print("wrote", os.path.relpath(path, HERE))


def panel_label(ax, text):
    ax.set_title(text, loc="left", fontweight="bold")


def access_ticks(ax, res):
    """x ticks at the studied access widths."""
    ax.set_xticks(sorted({d["wa"] for d in res["design"]}))


def by_key(rows):
    """{(coupler, W_a): row} of a list of results."""
    return {(r["m"], r["wa"]): r for r in rows}


# ---------------------------------------------------------------------- figures
def fig_tradeoff(res):
    """(a) coupling coefficient, (b) sensitivity mismatch, (c) their ratio."""
    fig, axes = plt.subplots(1, 3, figsize=(TEXTWIDTH, 1.72))
    panels = [("(a) Coupling coefficient", "$\\kappa$ (µm$^{-1}$)", lambda d: d["kappa_per_um"]),
              ("(b) Sensitivity mismatch", "$S_a - S_m$ (10$^{-3}$ nm$^{-1}$)", lambda d: 1e3 * (d["s_a"] - d["s_b"])),
              ("(c) Coupling over mismatch", "$\\Delta n_{min}/(S_a - S_m)$ (nm)", lambda d: d["fom_nm"])]
    for ax, (title, ylab, f) in zip(axes, panels):
        for m in (1, 2):
            ds = sorted((d for d in res["design"] if d["m"] == m), key=lambda d: d["wa"])
            ax.plot([d["wa"] for d in ds], [f(d) for d in ds], "o-", color=f"C{m - 1}", label=COUPLER[m])
        panel_label(ax, title)
        ax.set_xlabel("Access width $W_a$ (nm)")
        ax.set_ylabel(ylab)
        ax.set_ylim(bottom=0)
        access_ticks(ax, res)
    axes[0].legend(loc="upper right")
    fig.tight_layout(w_pad=1.2)
    save(fig, "report_tradeoff.pdf")


def fig_tolerance(res):
    """(a, b) unconverted power against width error; (c) tolerance against access width."""
    lim = -15.0
    widths = sorted({t["wa"] for t in res["tolerance"]})
    fig, axes = plt.subplots(1, 3, figsize=(TEXTWIDTH, 1.85), gridspec_kw={"width_ratios": [1, 1, 1.05]})
    for ax, m, tag in ((axes[0], 1, "(a)"), (axes[1], 2, "(b)")):
        for t in sorted((t for t in res["tolerance"] if t["m"] == m), key=lambda t: t["wa"]):
            col = f"C{widths.index(t['wa'])}"
            ax.plot(t["dw"], t["residual_dB"], color=col, label=f"{t['wa']:.0f} nm")
            ax.plot([p["dw"] for p in t["points"]],
                    [10 * np.log10(max(1 - p["eta"], 1e-6)) for p in t["points"]], "o", color=col, ms=3.6)
        ax.axhline(lim, color="k", lw=0.8, ls=(0, (4, 3)))
        ax.set_ylim(-40, 0)
        ax.set_xlim(-20.5, 20.5)
        ax.set_xticks([-20, -10, 0, 10, 20])
        ax.set_xlabel("Width error $\\Delta W$ (nm)")
        panel_label(ax, f"{tag} {COUPLER[m]}")
    axes[0].set_ylabel("Unconverted power at $L_c$ (dB)")
    axes[1].legend(title="$W_a$", loc="lower right", fontsize=6, title_fontsize=6.4, ncol=1, handlelength=1.2,
                   labelspacing=0.25, borderaxespad=0.2)
    ax = axes[2]
    band = by_key(res.get("band", []))
    for m in (1, 2):
        col = f"C{m - 1}"
        ts = sorted((t for t in res["tolerance"] if t["m"] == m), key=lambda t: t["wa"])
        ds = {d["wa"]: d for d in res["design"] if d["m"] == m}
        wa = [t["wa"] for t in ts]
        ax.plot(wa, [ds[w]["tol_cmt"] for w in wa], "s", ls=(0, (1, 1.5)), color=col, mfc="none", ms=3.4)
        ax.plot(wa, [t["tol"] for t in ts], "o-", color=col)
        bw = [w for w in wa if (m, w) in band]
        if bw:
            ax.plot(bw, [band[(m, w)]["tol"] for w in bw], "^", ls=(0, (4, 2)), color=col, mfc="none", ms=3.8)
    panel_label(ax, "(c) Tolerance at $-$15 dB")
    ax.set_xlabel("Access width $W_a$ (nm)")
    ax.set_ylabel("Tolerance $\\pm\\Delta W$ (nm)")
    ax.set_ylim(0, None)
    access_ticks(ax, res)
    # One legend entry per coupler (colour) and per kind of tolerance (marker and line)
    handles = [Line2D([], [], color=f"C{m - 1}", lw=3, label=COUPLER[m]) for m in (1, 2)]
    handles += [Line2D([], [], color="0.25", marker="o", label="1550 nm"),
                Line2D([], [], color="0.25", marker="^", mfc="none", ls=(0, (4, 2)), label="C-band"),
                Line2D([], [], color="0.25", marker="s", mfc="none", ls=(0, (1, 1.5)), label="first order")]
    ax.legend(handles=[h for h in handles if h.get_label() != "C-band" or band], loc="upper right", fontsize=5.6,
              handlelength=2.0, labelspacing=0.15, borderaxespad=0.2)
    fig.tight_layout(w_pad=1.0)
    save(fig, "report_tolerance.pdf")


def fig_modes(res):
    """Mode gallery: access mode, bus mode and the two supermodes of three nominal couplers."""
    widths = sorted({d["wa"] for d in res["design"]})
    rows = [(1, widths[0]), (1, widths[-1]), (2, widths[0])]
    sets = [load_modes(os.path.join(EMODE, "modes", f"TE0-TE{m}_wa{wa:g}_dw+0.npz")) for m, wa in rows]
    info = {(r["m"], r["wa"]): r for r in res["modes"] if r["dw"] == 0}
    views = [xlim for xlim, _ in plots._views([[s] for s in sets], margin=380)]
    xlim, ylim = views[0], (-110 - 300, 110 + 300)
    pw = (TEXTWIDTH - 1.25) / 4
    ph = pw * (ylim[1] - ylim[0]) / (xlim[1] - xlim[0])
    fig, axes, cax = plots._field_grid(len(rows), 4, pw, ph, left=0.82, right=0.55, top=0.2, bottom=0.05,
                                       gapw=0.04, gaph=0.06)
    cols = [("access", "Access strip alone"), ("bus", "Bus strip alone"),
            ("upper", "Upper supermode"), ("lower", "Lower supermode")]
    for i, ((m, wa), data) in enumerate(zip(rows, sets)):
        r, xlim = info[(m, wa)], views[i]
        for j, (name, title) in enumerate(cols):
            ax = axes[i, j]
            _field_panel(ax, data, name, xlim, ylim)
            for p in ax.patches:
                p.set_linewidth(0.5)
            label = f"{data['modes'][name]['neff']:.3f}"
            if name in ("upper", "lower"):
                label += f", {100 * r['share_' + name]:.0f} %"
            ax.text(0.02, 0.94, label, transform=ax.transAxes, va="top", ha="left", fontsize=6.2, color="white")
            if i == 0:
                ax.set_title(title, fontsize=7.2, fontweight="bold", loc="left")
        wb = data["meta"]["cores"][1][1]
        axes[i, 0].text(-0.04, 0.5, f"{COUPLER[m]}\n$W_a$ {wa:g} nm\nbus {wb:.0f} nm", transform=axes[i, 0].transAxes,
                        ha="right", va="center", fontsize=6.4, linespacing=1.15)
    plots._scale_bar(axes[-1, 0], xlim, ylim, length=500)
    for t in axes[-1, 0].texts[-1:]:
        t.set_fontsize(5.8)
    cb = fig.colorbar(axes[0, 0].images[0], cax=cax, ticks=[0, 0.5, 1])
    cb.set_label("$|E_x|$, scaled to peak", fontsize=6.4)
    cb.ax.spines["outline"].set_visible(False)    # = cb.outline, which matplotlib 3.10 types as Spines
    cb.ax.tick_params(length=0, labelsize=6.2)
    cb.ax.grid(False)
    save(fig, "report_modes.pdf")


def fig_fieldchecks(res):
    """(a) access-mode tail, (b) W* against the phase-matched width, (c) coupler at W*."""
    nominal = [r for r in res["modes"] if r["dw"] == 0]
    gap = 200
    fig, axes = plt.subplots(1, 3, figsize=(TEXTWIDTH, 1.76))
    ax = axes[0]
    for k, wa in enumerate(sorted({r["wa"] for r in nominal})):
        data = load_modes(os.path.join(EMODE, "modes", f"TE0-TE1_wa{wa:g}_dw+0.npz"))
        x, y = data["x"], data["y"]
        j = int(np.argmin(np.abs(y)))
        ex2 = np.abs(np.real(data["modes"]["access"]["Ex"][:, j])) ** 2
        u = x - wa / 2
        keep = (u >= 0) & (u <= gap + 350)
        ax.plot(u[keep], 10 * np.log10(ex2[keep] / ex2.max() + 1e-12), color=f"C{k}", label=f"{wa:g} nm")
    ax.axvspan(gap, gap + 350, alpha=0.1, lw=0, zorder=0)
    ax.text(gap + 10, -1.2, "bus", ha="left", va="top", fontsize=6.4)
    ax.set_xlim(0, gap + 350)
    ax.set_ylim(-35, 1)
    ax.set_xlabel("Distance from access wall (nm)")
    ax.set_ylabel("Access $|E_x|^2$ (dB)")
    panel_label(ax, "(a) Evanescent tail")
    ax.legend(title="$W_a$", loc="upper right", fontsize=5.8, title_fontsize=6.2, handlelength=1.2,
              labelspacing=0.2, borderaxespad=0.2)
    ax = axes[1]
    for m in (1, 2):
        name, col = COUPLER[m], f"C{m - 1}"
        sel = sorted((r for r in nominal if r["m"] == m), key=lambda r: r["wa"])
        wa = [r["wa"] for r in sel]
        ax.plot(wa, [r["wb_star"] - r["wb_even_fields"] for r in sel], "o-", color=col, label=f"{name}, fields")
        ax.plot(wa, [r["wb_star"] - r["wb_iso"] for r in sel], "s", ls=(0, (3, 2)), color=col, mfc="none",
                label=f"{name}, $n_a = n_m$")
    ax.set_ylim(bottom=0)
    access_ticks(ax, res)
    ax.set_xlabel("Access width $W_a$ (nm)")
    ax.set_ylabel("$W^* - W_\\mathrm{pm}$ (nm)")
    panel_label(ax, "(b) Offset of $W^*$")
    ax.legend(loc="upper right", fontsize=5.8, handlelength=2.0, labelspacing=0.2)
    ax = axes[2]
    for m in (1, 2):
        sel = sorted((r for r in nominal if r["m"] == m), key=lambda r: r["wa"])
        ax.plot([r["wa"] for r in sel], [r["unconverted_fields_dB"] for r in sel], "o-", color=f"C{m - 1}",
                label=COUPLER[m])
    ax.axhline(-15, color="k", lw=0.8, ls=(0, (4, 3)))
    ax.set_ylim(top=-8)
    access_ticks(ax, res)
    ax.set_xlabel("Access width $W_a$ (nm)")
    ax.set_ylabel("Unconverted power (dB)")
    panel_label(ax, "(c) Built at $W^*$, $\\Delta W = 0$")
    ax.legend(loc="upper right", fontsize=6)
    fig.tight_layout(w_pad=1.0)
    save(fig, "report_fieldchecks.pdf")


# ----------------------------------------------------------------------- tables
def _num(v, fmt, dash="--"):
    """A table entry: the value in fmt, or a dash when it is missing or not finite."""
    return dash if v is None or not np.isfinite(v) else format(v, fmt)


def table_designs(res):
    """Table 1: the couplers with the bus at W_pm, and their width tolerance (EMode)."""
    tol, mod = by_key(res["tolerance"]), by_key(r for r in res["modes"] if r["dw"] == 0)
    mat, band = by_key(res.get("matched", [])), by_key(res.get("band", []))
    lines = []
    for m in (1, 2):
        ds = sorted((d for d in res["design"] if d["m"] == m), key=lambda d: d["wa"])
        lines.append(f"\\multicolumn{{10}}{{l}}{{\\TE{{0}}$\\to$\\TE{{{m}}}}} \\\\")
        for d in ds:
            k = (m, d["wa"])
            r, b = mat.get(k, {}), band.get(k, {})
            wb_pm = r.get("wb_pm", mod[k]["wb_even_fields"])
            lines.append(
                f"{d['wa']:.0f} & {wb_pm:.0f} & {d['wb_star'] - wb_pm:.1f} & "
                f"{_num(r.get('Lc_pm', float('nan')) / 1e3, '.1f')} & {1e3 * (d['s_a'] - d['s_b']):.2f} & "
                f"{d['tol_cmt']:.1f} & {tol[k]['tol']:.1f} & {_num(r.get('tol'), '.1f')} & "
                f"{_num(b.get('tol'), '.1f')} & \\num{{{mod[k]['unconverted_fields_dB']:.1f}}} \\\\")
        if m == 1:
            lines.append("\\addlinespace")
    write("table_designs.tex", lines)


def table_robust(res):
    """Table 2: robustness of the couplers at W_pm (fields): the bus at W_iso instead, one
    waveguide wrong, thickness errors, and the mode expansion."""
    mat, iso, th = by_key(res.get("matched", [])), by_key(res.get("iso", [])), by_key(res.get("thickness", []))
    split = by_key(res.get("split", []))
    lines = []
    for m in (1, 2):
        lines.append(f"\\multicolumn{{8}}{{l}}{{\\TE{{0}}$\\to$\\TE{{{m}}}}} \\\\")
        for wa in sorted(d["wa"] for d in res["design"] if d["m"] == m):
            k = (m, wa)
            r, sp = mat.get(k, {}), split.get(k, {})
            floor = 10 * np.log10(max(1 - r["expansion_best_eta"], 1e-6)) if "expansion_best_eta" in r else None
            lower = ">" if th.get(k, {}).get("tol_is_lower_bound") else ""
            lines.append(
                f"{wa:.0f} & {_num(r.get('tol'), '.1f')} & {_num(iso.get(k, {}).get('tol'), '.1f')} & "
                f"{_num(sp.get('access', {}).get('tol'), '.1f')} & {_num(sp.get('bus', {}).get('tol'), '.1f')} & "
                f"{lower}{_num(th.get(k, {}).get('tol'), '.1f')} & {_num(r.get('tol_expansion'), '.1f')} & "
                + (f"\\num{{{floor:.1f}}}" if floor is not None else "--") + " \\\\")
        if m == 1:
            lines.append("\\addlinespace")
    write("table_robust.tex", lines)


def write(name, lines):
    os.makedirs(GEN, exist_ok=True)
    path = os.path.join(GEN, name)
    with open(path, "w") as f:
        f.write("% Generated by adc-emode-study/report_figures.py. Do not edit by hand.\n")
        f.write("\n".join(lines) + "\n")
    print("wrote", os.path.relpath(path, HERE))


def _tolerance_at(fit, length, wl, limit_dB):
    """Symmetric tolerance of a quadratic two-mode fit (fit_tolerance's coefficients) at
    another limit."""
    x = np.arange(-10, 10.0005, 0.001)
    eta = conversion(np.polyval(fit["fit_dn_min"], x), np.polyval(fit["fit_dn_det"], x), length, wl)
    return symmetric_tolerance(x, 10 * np.log10(np.maximum(1 - eta, 1e-12)), limit_dB)


def _bus_tail_dB(data):
    """|Ex|^2 of the bus strip alone at the access strip's gap-side wall, on the mid-plane,
    relative to its peak on that line (dB)."""
    (_, wa), _ = data["meta"]["cores"]
    x, y = data["x"], data["y"]
    v = np.abs(data["modes"]["bus"]["Ex"][:, int(np.argmin(np.abs(y)))]) ** 2
    return float(10 * np.log10(np.interp(wa / 2, x, v / v.max())))


def summary(res):
    """The numbers quoted in the report text."""
    des, tol = by_key(res["design"]), by_key(res["tolerance"])
    widths = sorted({d["wa"] for d in res["design"]})
    lo_w, hi_w = widths[0], widths[-1]
    print("=== coupling against mismatch, narrowest vs widest access")
    for m in (1, 2):
        for w0 in sorted({lo_w, 320} & set(widths)):
            lo, hi = des[(m, w0)], des[(m, hi_w)]
            print(f"TE0-TE{m} {hi_w:g}->{w0:g}: kappa {hi['kappa_per_um']:.4f} -> {lo['kappa_per_um']:.4f} "
                  f"({lo['kappa_per_um'] / hi['kappa_per_um']:.2f}x), mismatch {1e3 * (hi['s_a'] - hi['s_b']):.3f} -> "
                  f"{1e3 * (lo['s_a'] - lo['s_b']):.3f} ({(lo['s_a'] - lo['s_b']) / (hi['s_a'] - hi['s_b']):.2f}x), "
                  f"ratio {hi['fom_nm']:.1f} -> {lo['fom_nm']:.1f} nm ({lo['fom_nm'] / hi['fom_nm']:.2f}x), L_c "
                  f"{hi['Lc'] / 1e3:.2f} -> {lo['Lc'] / 1e3:.2f} um, tolerance (index) {tol[(m, hi_w)]['tol']:.2f} -> "
                  f"{tol[(m, w0)]['tol']:.2f} nm ({tol[(m, w0)]['tol'] / tol[(m, hi_w)]['tol']:.2f}x)")
        print("   first order minus index tolerance (nm):",
              {wa: round(d["tol_cmt"] - tol[(m, wa)]["tol"], 2) for (mm, wa), d in des.items() if mm == m})
        print("   S_a, S_m (1e-3/nm):", {wa: (round(1e3 * d["s_a"], 3), round(1e3 * d["s_b"], 3))
                                        for (mm, wa), d in des.items() if mm == m})
    print("=== index model: what makes the first-order estimate too large")
    for t in res["tolerance"]:
        d, pts = des[(t["m"], t["wa"])], {p["dw"]: p for p in t["points"]}
        x = np.array(sorted(pts))
        fd = np.polyfit(x, [pts[v]["dn_det"] for v in x], 2)
        xf = np.arange(-20, 20.0005, 0.001)
        eta = conversion(pts[0]["dn_min"], np.polyval(fd, xf), d["Lc"], 1550.0)
        const = symmetric_tolerance(xf, 10 * np.log10(np.maximum(1 - eta, 1e-12)), -15.0)
        lin = fd[1] * x
        dev = {int(v): round(float(100 * (pts[v]["dn_det"] / lin[i] - 1)), 1) for i, v in enumerate(x) if v != 0}
        kap = {int(v): round(100 * (pts[v]["dn_min"] / pts[0]["dn_min"] - 1), 1) for v in x if v != 0}
        print(f"  TE0-TE{t['m']} {t['wa']:g}: first order {d['tol_cmt']:.2f}, coupling held constant {const:.2f}, "
              f"index model {t['tol']:.2f} nm; detuning vs linear (%) {dev}; coupling change (%) {kap}")
    print("   first-order tolerance with one waveguide wrong, 0.179 dn_min/S (nm): access only",
          {k: round(0.17892 * d["dn_min"] / d["s_a"], 2) for k, d in des.items()},
          "\n   bus only", {k: round(0.17892 * d["dn_min"] / d["s_b"], 2) for k, d in des.items()})
    sw = res["sweep"]
    if "TE1_any" in sw:
        print("=== access TE1 near cutoff: n_clad", round(sw["n_clad"], 4), {
            w: round(n, 4) for w, n in zip(sw["width"], sw["TE1_any"]) if 400 <= w <= 520})

    rows = res["modes"]
    print("\n=== mode fields at W* ('modes')")
    worst = [max(r["residual_upper"], r["residual_lower"]) for r in rows]
    print(f"max two-mode residual (share of |E|^2): {max(worst):.4f}  at {hi_w:g} nm: "
          f"{max(v for v, r in zip(worst, rows) if r['wa'] == hi_w):.4f}")
    print(f"max |dn_s solved - fit| / fit: {max(abs(r['dn_s'] - r['dn_s_model']) / r['dn_s_model'] for r in rows):.4f}")
    print(f"min TE fraction: {min(min(r['te_upper'], r['te_lower']) for r in rows):.3f}; "
          f"max edge fraction: {max(r['edge_fraction'] for r in rows):.1e}; signs ok: "
          f"{all(r['bus_sign_upper'] > 0 > r['bus_sign_lower'] for r in rows)}")
    nominal = [r for r in rows if r["dw"] == 0 and r["m"] == 1]
    print("access tail at bus wall (dB):", {r["wa"]: round(r["tail_dB"], 1) for r in nominal})
    print("bus tail at access wall (dB):",
          {r["wa"]: round(_bus_tail_dB(load_modes(os.path.join(EMODE, r["file"]))), 1) for r in nominal})
    for r in rows:
        if r["dw"] == 0:
            print(f"  TE0-TE{r['m']} {r['wa']:g}: share {r['share_upper']:.3f}, unconverted at W* "
                  f"{r['unconverted_fields_dB']:.1f} dB, W* {r['wb_star']:.1f}, W_even {r['wb_even_fields']:.1f}, "
                  f"W_iso {r['wb_iso']:.1f}")
    offs = []
    for d in res["design"]:
        r = next(x for x in rows if x["m"] == d["m"] and x["wa"] == d["wa"] and x["dw"] == 0)
        w, dn = np.array(d["scan_w"]), np.array(d["scan_dn"])
        dmin = np.sqrt(np.maximum(dn ** 2 - (d["s_b"] * (w - r["wb_even_fields"])) ** 2, 0))
        slope = np.polyfit(w, dmin, 1)[0]
        offs.append((d["m"], d["wa"], -np.interp(r["wb_even_fields"], w, dmin) * slope / d["s_b"] ** 2,
                     d["wb_star"] - r["wb_even_fields"], bool(np.all(np.diff(dmin) < 0))))
    print("W* - W_pm predicted / found (nm), coupling falls monotonically:",
          [(m, wa, round(p, 1), round(f, 1), mono) for m, wa, p, f, mono in offs])

    v = res["validate"]
    print("\n=== validation")
    print("convergence (grid, W*, L_c):", [(c["resolution"], round(c["wb_star"], 1), round(c["Lc"] / 1e3, 2))
                                          for c in v["convergence"]])
    print("wang (W_iso, W*, L_c):", round(v["wang"]["wb_iso"], 1), round(v["wang"]["wb_star"], 1),
          round(v["wang"]["Lc"] / 1e3, 2), "paper", v["wang"]["paper"]["Lc_um"])
    if "dai" in v:
        print("dai (W_iso, W*, L_c):", round(v["dai"]["wb_iso"], 1), round(v["dai"]["wb_star"], 1),
              round(v["dai"]["Lc"] / 1e3, 2), "paper bus", v["dai"]["paper"]["bus"], "straight section",
              v["dai"]["paper"]["Lc_um"])
    print("bend (W_a, R, dB/90deg):", [(b["wa"], b["radius"], f"{b['loss_dB_per_90deg']:.2g}") for b in res["bend"]])
    print("C-band worst, index model (dB):", {(w["m"], w["wa"]): round(w["worst_residual_c_band_dB"], 1)
                                             for w in res["wavelength"]})
    for c in res.get("converge", []):
        print(f"  converge TE0-TE{c['m']} {c['wa']:g} @ {c['resolution']:g} nm: W_iso {c['wb_iso']:.2f}, "
              f"W* {c['wb_star']:.2f}, W_pm {c['wb_pm']:.2f} (share {c['share_at_wb_pm']:.3f}), "
              f"W*-W_pm {c['wb_star'] - c['wb_pm']:.2f}, W_pm-W_iso {c['wb_pm'] - c['wb_iso']:.2f}, "
              f"L_c {c['Lc'] / 1e3:.3f} um, S_a-S_m {1e3 * (c['s_a'] - c['s_b']):.4f}, "
              f"first-order tol {c['tol_first_order']:.3f}")

    mat = res.get("matched", [])
    if not mat:
        return
    wl = 1550.0
    print("\n=== couplers at W_pm ('matched')")
    shares = [r["share0"] for r in mat]
    print(f"access share at dW = 0: {min(shares):.4f} to {max(shares):.4f}")
    p0 = [next(p for p in r["points"] if p["dw"] == 0) for r in mat]
    print(f"two-mode unconverted at dW = 0: worst {max(10 * np.log10(1 - p['eta']) for p in p0):.1f} dB")
    print(f"largest |L_pm / L_c - 1|: {max(100 * abs(r['Lc_pm'] / r['Lc_star'] - 1) for r in mat):.2f} %")
    print(f"largest |fields - index tolerance|: {max(abs(r['tol'] - r['tol_model']) for r in mat):.2f} nm")
    if not all("tol_expansion" in r for r in mat):
        print("(the 'matched' results are from before the mode expansion: rerun the 'matched' step)")
        return
    print("tolerance fields / index / expansion / at -20 dB (nm):",
          [(r["m"], r["wa"], round(r["tol"], 2), round(r["tol_model"], 2), round(r["tol_expansion"], 2),
            round(_tolerance_at(r, r["Lc_pm"], wl, -20.0), 2)) for r in mat])
    print("expansion: best eta, best 1 - eta at dW = 0 (dB), L_best/L_pm, captured:",
          [(r["m"], r["wa"], round(r["expansion_best_eta"], 5),
            round(10 * np.log10(max(1 - r["expansion_best_eta"], 1e-6)), 1),
            round(r["expansion_best_L"] / r["Lc_pm"], 3), round(min(p["captured"] for p in r["points"]), 4))
           for r in mat])
    diffs = [abs(10 * np.log10(1 - p["eta_expansion"]) - 10 * np.log10(1 - p["eta"]))
             for r in mat for p in r["points"] if p["dw"] != 0]
    print(f"expansion vs two-mode unconverted power at dW != 0: largest difference {max(diffs):.2f} dB")
    res2 = [(p["residual"], p["residual_all"]) for r in mat for p in r["points"]]
    print(f"two-mode residual max {max(a for a, _ in res2):.4f}; with every guided strip mode max "
          f"{max(b for _, b in res2):.4f}")
    for m in (1, 2):
        sel = [r for r in mat if r["m"] == m]
        gaps = [r["wb_pm"] - des[(m, r["wa"])]["wb_iso"] for r in sel]
        offs_ = [r["wb_star"] - r["wb_pm"] for r in sel]
        print(f"TE0-TE{m}: W_pm - W_iso {min(gaps):.2f} to {max(gaps):.2f} nm; W* - W_pm {min(offs_):.2f} to "
              f"{max(offs_):.2f} nm")
        t = {r["wa"]: r["tol"] for r in sel}
        print(f"   fields tolerance {t[hi_w]:.2f} -> {t[lo_w]:.2f} nm ({t[lo_w] / t[hi_w]:.2f}x)"
              + (f"; 320 nm {t[320]:.2f} ({t[320] / t[hi_w]:.2f}x)" if 320 in t else ""))
    for name in ("iso", "split", "thickness", "band"):
        if name not in res:
            continue
        print(f"\n=== {name}")
        for r in res[name]:
            k = (r["m"], r["wa"])
            base = next(x for x in mat if (x["m"], x["wa"]) == k)
            if name == "split":
                print(f"  TE0-TE{k[0]} {k[1]:g}: both {base['tol']:.2f}, access only {r['access']['tol']:.2f} "
                      f"({r['access']['tol_lo']:+.2f}, {r['access']['tol_hi']:+.2f}), bus only {r['bus']['tol']:.2f}")
            elif name == "band":
                print(f"  TE0-TE{k[0]} {k[1]:g}: worst in C-band at dW = 0 {r['worst_c_band_dW0_dB']:.1f} dB, "
                      f"tolerance C-band {r['tol']:.2f} ({r['tol_lo']:+.2f}, {r['tol_hi']:+.2f}) vs 1550 "
                      f"{r['tol_1550']:.2f}; fit rms dn_det {r['fit_rms_dn_det']:.1e}")
            else:
                print(f"  TE0-TE{k[0]} {k[1]:g}: tolerance {r['tol']:.2f} ({r['tol_lo']:+.2f}, {r['tol_hi']:+.2f})"
                      f"{' (range end)' if r['tol_is_lower_bound'] else ''}, share at 0 {r['share0']:.3f}, "
                      f"vs W_pm fields {base['tol']:.2f} ({100 * (r['tol'] / base['tol'] - 1):+.0f} %)")


def main():
    res = load(EMODE)
    fig_tradeoff(res)
    fig_tolerance(res)
    fig_modes(res)
    fig_fieldchecks(res)
    table_designs(res)
    table_robust(res)
    summary(res)


if __name__ == "__main__":
    main()
