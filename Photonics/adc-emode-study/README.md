# ADC tolerance study in EMode2D

Does a narrower access waveguide make a silicon asymmetric directional coupler (ADC)
more tolerant to width errors? These scripts answer that for two couplers,
TE0→TE1 and TE0→TE2, on 220 nm silicon-on-insulator with oxide cladding at 1550 nm
and a 200 nm gap. Everything is a 2D cross-section mode solve, so it runs in EMode2D.

## Files

| File | What it does |
| --- | --- |
| `adc_study.py` | The study: parameters at the top, the checks on mode fields and the saved `modes/*.npz` files (`load_modes`), one function per step. |
| `solver_emode.py` | Every EMode call lives here (settings, shape, reset, FDM, get, get_grid, get_fields). EMode2D functions only; EMode2D is the only solver. |
| `plots.py` | The figures. |
| `report_figures.py` | Figures (PDF) and tables for the report in `../mdm-design-study/report.tex`, from `results_emode/`. |
| `CODE_GUIDE.md` | What every function in the four scripts does, and every design decision with its reason. |
| `ruff.toml` | Settings for the ruff linter: its default rules, with lines of up to 120 characters. Section 8 of `CODE_GUIDE.md` says how to check the code with ruff and Pylance. |
| `../tests/` | In `Photonics/tests`: a test double of `emodeconnection` and two test scripts. The double accepts only the documented EMode arguments and answers with a made-up coupled-mode model; it is not a mode solver and none of the study's results come from it. Run the tests from `Photonics/`, for example `python tests/test_modes_step.py`. |
| `results_emode/` | The EMode2D run (10 nm grid). |
| `results_emode_quick/` | The coarse EMode2D run (`--quick`, 20 nm grid). |

## Run it

EMode must be installed and logged in (`pip install emodeconnection`, then
`emode-install`, then `emode login`). Python also needs `numpy`, `scipy`,
`matplotlib`. The solver asks for an EMode2D licence (`license_type='2d'`) and
saves `adc_study.eph` in the results folder.

```
python adc_study.py --steps check            # one solve and one field read: tests the EMode link
python adc_study.py --quick                  # coarse first look
python adc_study.py                          # full study, every step in order
python adc_study.py --steps modes,plots      # add the mode fields to a finished run
python adc_study.py --steps matched,plots    # couplers rebuilt at the phase-matched width
python adc_study.py --steps iso,split,band,thickness,converge   # robustness of those couplers
python adc_study.py --steps plots            # redraw figures from saved results
python report_figures.py                     # report figures, Tables 1 and 2, quoted numbers
```

From a finished run of the earlier code, the full study solves about 1,300 new
cross-sections: the 280 nm couplers, the `matched` sets again (they now also hold H
for the mode expansion), and the steps `iso`, `split`, `band`, `thickness` and
`converge`. Everything else comes from the cache. `converge` runs last; its 5 nm
solves are the slowest, and stopping there keeps every earlier step.

EMode2D is the only solver, so there is no solver option. Other options:
`--access 300,340,400` (access widths in nm), `--couplers 1`, `--resolution 5`,
`--out folder`. Results go to `results_emode/` next to
`adc_study.py`, wherever the script is started from: figures, `summary.csv`,
`results.json`, `cache.json`, and from the `modes` step `modes/*.npz` and
`modes_summary.csv`. Solved cross-sections are cached, so a rerun only solves what is
new; saved mode fields are reused the same way. Delete `cache.json` (or `modes/`) to
force new solves.

## Status: what has been tested

- `solver_emode.py` was checked line by line against the EMode documentation
  (version 1.0.8): the Python interface, Simulation setup, Solver analysis, File
  management, Variables and Material pages, the release notes and troubleshooting,
  and the EMode2D examples. The full study has since been run with a licensed EMode
  (`results_emode/`).
- `mode_fields()`, the field reading of the `modes` and `matched` steps, produced
  `results_emode/modes/` with EMode's `get('x')`, `get('Ex')`, ... calls. Those are
  deprecated, so it then read the grid with `get_grid()` and the fields with
  `get_fields(['Ex', 'Ey', 'Hx', 'Hy'])`, as the EMode documentation asks. That
  version ran in EMode: the `matched` step read all its fields through it, and they
  agree with the fields of the `modes` step (the couplers rebuilt at the W_pm of the
  `modes` step are even mixtures, access share 0.499 to 0.506; two-mode residuals up
  to 2.75 %, as before). The `check` step does one field solve and prints the grid and
  where the TE0 field is centred (should be x = 0, y = 0). `get()` is still used for
  `effective_index`,
  `TE_fraction`, `loss_dB_per_m`, `BC`, `PML_indices` and `emode_version`, which are
  not deprecated.
- A test double of `emodeconnection` that only accepts the documented keyword
  arguments and applies the documented conventions was used to run the whole study,
  including the `modes` and `matched` steps, through the EMode code path. It refuses
  the deprecated `get('x')`, `get('Ex')`, ... calls. Its numbers come from a made-up
  coupled-mode model, so it tests the Python, not EMode's numbers.
- The `matched` step has been run in EMode (`results_emode/`).
- 23 Nov: the isolated phase-matching width W_iso is now found on the smooth (PCHIP)
  curve through the width sweep. Straight lines between sweep points 50 nm apart had
  put it 0.1 to 0.9 nm too wide: n_eff(W) is concave, so the chord lies below the
  curve. Checked against EMode solves of each bus strip at W_pm and W*, the PCHIP value
  is within 0.3 nm. The bus slope S_m, taken at W_iso, moved by 0.04 to 0.31 %. The
  `design`, `modes` and `validate` steps were first rerun from the cached EMode solves,
  then `tolerance`, `validate`, `modes` and `matched` were rerun in EMode, so every
  result in `results_emode/` now comes from the corrected code. That rerun changed one
  point of the tolerance step (TE0→TE1, 320 nm access, dW = +10 nm: its anticrossing
  scan started elsewhere and gave a 0.56 % lower dn_min) without moving any tolerance;
  the matched couplers, rebuilt at a W_pm that moved by at most 0.023 nm, kept every
  tolerance; and the Dai benchmark's W_iso is now 1034.95 nm.
- 25 Nov: the code was simplified (`CODE_GUIDE.md`, section 7). It uses EMode's own
  scaling of every mode to 1 W and reads only `get_fields(['Ex', 'Ey'])`; there is no
  solver option; and the functions of `modefields.py` are now in `adc_study.py`. Rerun
  from the EMode cache, every step that reads no fields gives byte-identical results,
  and on the test double the field analysis agrees with the old one to rounding. This
  version has since run in EMode (`results_emode/`): the `modes` and `matched` steps
  were solved again (150 new solves for `matched`, no W_pm correction needed) and every
  other solve came from the cache. Against the previous run, the access shares moved by
  at most 6.5e-5, W_pm by at most 0.006 nm and L_pm by at most 0.21 nm; the two-mode
  residuals and every tolerance are unchanged. The shares move because EMode's 1 W
  scaling and the study's old power sum over the cell centres differ very slightly; the
  residuals do not depend on how the modes are scaled. Of the numbers in the report,
  one changed in its last digit: the unconverted power at W* of the TE0→TE2 coupler
  with a 480 nm access waveguide, -24.3 to -24.2 dB (Table 1 and the text).

- 30 Nov, after a critical review of the report (`CODE_GUIDE.md`, section 7):
  tolerances are read between grid points instead of rounded down to 0.25 nm steps;
  280 nm access added; the `matched` step adds a mode expansion of the coupler section
  (E and H, every mode, an independent check of the two-mode formula) and a fit of each
  supermode with every guided strip mode; new steps `iso` (bus at W_iso), `split` (one
  waveguide wrong), `band` (width tolerance over the whole C-band), `thickness` and
  `converge` (20, 10 and 5 nm grids). Rerun from the EMode cache, the `design` and
  `tolerance` steps need no new solve. This version has since run in EMode2D 1.0.8, every
  step included (`results_emode/`, results below).

### Changes after reading the EMode documentation (18 Nov)

| What | Before | Now | Source in the docs |
| --- | --- | --- | --- |
| Bend loss reference | `loss_dB_per_m` used as if it were per metre along the core | Rescaled by (R + x_off)/R. EMode gives n_eff and loss per metre along the window centre. That reference alone made the old 90° loss 14 % too low at R = 3 um. | Ring Resonator Design example |
| Bend window | East PML 1.5 um from the core edge; the 1 um top and bottom PMLs started at the silicon surface (the PML lies inside the window) | Window reaches past the radiation caustic R(n_eff/n_clad - 1) plus 0.5 um before a 1.5 um PML (6 um at R = 10 um); 1 um of oxide between the silicon and the top and bottom PMLs | Ring Resonator Design and Bending: SiN examples; Variables (`pml_extent`) |
| Bend solver shift | `n_eff + 0.05` at the core radius | `(n_eff + 0.05)` referenced to the window centre; falls back to `pml_seed_bool=True` if no TE mode is found; PML modes (`PML_indices`) skipped | Ring Resonator Design; Simulation setup |
| Settings between solves | `reset(kind='shapes')`, so PML and bend settings stayed on the profile | `reset(kind='all')`, then every setting given again | Simulation setup: `reset` |
| Window size | Any length; EMode grows it to an even cell count and warns | Rounded to an even number of cells, core on the mirror plane, so the 'TE' fold of the bend solve is kept | Release notes 1.0.7; Troubleshooting |
| Licence | `EMode()` tries EMode3D first | `EMode(license_type='2d')` | Python interface |
| Dai TM benchmark | Constant indices ignored by EMode | `emc.MaterialProperties(n=...)` for core and cladding | Scattering loss: Laser example; Simulation setup |
| Output | EMode printed every solve | `FDM(verbose=False)` | Release notes 1.0.5 |

Conventions confirmed and kept: lengths in nm; origin at the centre of the bottom
wall with `position` = shape centre; `boundary_condition='00'` (metal walls, full
window) for straight solves, as in the Straight Waveguide Convergence example;
explicit grid steps instead of the 1.0.8 default `'auto'`; `get('effective_index')`,
`get('TE_fraction')` and `get('loss_dB_per_m')`; materials `'Si'` and `'SiO2'` from
the database (Si is valid from 1357 nm, so 1500–1600 nm is covered).

EMode2D also offers `converge()` (automatic resolution and window convergence) and
`perturb()` (first-order dn_eff/dW for tolerance analysis). The study does its own
convergence and sensitivity checks, but these are an independent check if wanted.

The bend step is still the least certain part. To look at a bend solve, run
`python adc_study.py --steps bend` on its own (the straight solves
come from the cache, so the last solve in the file is a bend), then reopen the saved
file as in the 'Open a Simulation' example:

```python
import emodeconnection as emc
em = emc.EMode(simulation_name='adc_study', save_path='results_emode', open_existing=True)
em.plot(component='Ex', window_display=True)   # field, window and PMLs
em.close()
```

## Method

1. **Width sweep** (`step_sweep`). Single strips: n_eff of TE0, TE1, TE2 against
   width, and the slopes S = dn_eff/dW.
2. **Anticrossing scan** (`step_design`). The coupler cross-section (access | gap | bus)
   has two supermodes. Their index difference dn_s is smallest near phase matching.
   Scanning the bus width and fitting

       dn_s(W)^2 = dn_min^2 + [c (W - W*)]^2

   gives the bus width W*, the coupling coefficient kappa = pi dn_min / lambda and the
   coupling length L_c = lambda / (2 dn_min). The fit treats W* as the phase-matched
   width. The mode fields (step 7) show that this holds only when the coupling does
   not change with the bus width; for narrow access waveguides W* is several nm too
   wide (see the mode-field check below).
3. **Width error** (`step_tolerance`). Every waveguide is dW wider and the center lines
   stay fixed: access W_a + dW, bus W* + dW, gap g - dW. The scan is repeated for this
   geometry and the converted power at the nominal length L_c is

       eta = (dn_min / dn_s)^2 * sin^2(pi dn_s L_c / lambda)

   The first factor is the phase-matching penalty, the second the length penalty.
   **Tolerance** = largest |dW| for which the unconverted power 1 - eta stays below
   -15 dB.
4. **Wavelength** (`step_wavelength`). The same at 1500 to 1600 nm with fixed geometry.
5. **Bend loss** (`step_bend`). The access waveguide in a bend. This sets how narrow it
   can be.
6. **Validation** (`step_validate`). Mesh convergence; the published couplers of
   Wang et al. 2022 (TE) and Dai et al. 2013 (TM); re-solved tolerance against the
   first-order estimate that uses only kappa and the slopes S.
7. **Mode fields** (`step_modes`). For every design and every width error in
   `mode_errors` (default -10, 0, +10 nm, same geometry rule as step 3) three
   cross-sections are solved on one grid and saved: the coupler (two supermodes), the
   access strip alone (TE0) and the bus strip alone (TE1 or TE2). Each supermode is
   fitted with the two strip modes (least squares on the transverse electric field,
   every mode at 1 W, as EMode scales it). From the fit:
   - **residual**: the share of the supermode the two strip modes do not explain. It
     stays small if the coupling is the intended two-mode coupling; a third mode
     taking part would raise it.
   - **access share s** of the upper supermode. Two-mode coupled-mode theory turns it
     into the detuning, dn_det = (1 - 2 s) dn_s, and the largest convertible power,
     4 s (1 - s). So the fields give their own unconverted power at the nominal length,

         eta = 4 s (1 - s) sin^2(pi dn_s L_c / lambda)

     which is compared with step 3. s = 0.5 means the coupler is phase matched.
   - **bus width for an even mixture**: W* moved by the detuning the fields show
     (dn_det / dn/dW of the bus mode).
   - also: dn_s solved at the exact geometry against the step 2 fit, the phase of the
     two strips in each supermode, TE fractions, the field within 300 nm of the window
     walls, and the access mode's tail at the bus edge (what sets the coupling).

   Results: console table, `modes_summary.csv`, `results.json` ('modes') and
   figures 8 to 12.
8. **Couplers at the phase-matched width** (`step_matched`). Each coupler is rebuilt
   with its bus at the even-mixture width W_pm from step 7 (checked with one solve and
   corrected until the access share is 0.50 +/- 0.02). For each width error in
   `matched_errors` (default -10, -5, 0, 5, 10 nm) the coupler and its strips are
   solved; the access share s gives dn_det = (1 - 2s) dn_s and
   dn_min = 2 sqrt(s(1 - s)) dn_s. With L_pm = lambda / (2 dn_s(0)) and quadratic fits of
   dn_min and dn_det over dW, eta follows from the formula of step 3 and gives the
   tolerance. Results: console table, `results.json` ('matched'), three extra columns in
   `summary.csv`, and figure 13. The checks are cached in `cache.json`; no fields are
   saved.

### Saved mode fields

Each `modes/TE0-TE<m>_wa<access>_dw<error>.npz` holds the four modes of one
geometry on one grid, real after a phase rotation, with 600 nm of cladding around
the strips (about 1 MB each at a 10 nm grid). Coordinates are in nm, with
the access strip centred on x = 0 and the silicon from y = -110 to +110 nm.

```python
from adc_study import load_modes
d = load_modes("results_emode/modes/TE0-TE1_wa320_dw+0.npz")
d["x"], d["y"]                          # grid (nm)
d["modes"]["upper"]["Ex"]               # Re(Ex) on (x, y); also "Ey", "neff", "te"
d["meta"]["cores"], d["meta"]["checks"] # strip positions and widths; share, residual
```

The names are `access`, `bus`, `upper`, `lower`. The access mode has Ex > 0 at the
centre of its strip, the bus mode in its lobe next to the gap, and each supermode's
access part is in phase with the access mode. So in the saved Re(Ex), a positive bus
lobe next to the gap means the two strips oscillate in phase. The figures draw |Ex|
instead, where a sign change shows as a dark line: an anti-phase supermode has one in
the gap.

## Figures

| Figure | Shows |
| --- | --- |
| `fig1_phase_matching` | n_eff against width and how the bus widths follow. |
| `fig2_anticrossing` | The scan and fit for the baseline coupler. |
| `fig3_design` | Coupling length, sensitivity mismatch and their ratio against access width. |
| `fig4_tolerance_curves` | Unconverted power against width error. |
| `fig5_tolerance_summary` | Tolerance against access width: the main result. |
| `fig6_wavelength` | Conversion loss against wavelength. |
| `fig7_bend_loss` | Loss per 90 degree bend against access width (EMode only). |
| `fig8_modes_TE0-TE1`, `fig9_modes_TE0-TE2` | Every nominal coupler: access mode alone, bus mode alone, upper and lower supermode, with the access share. |
| `fig10_supermodes_width_error` | Upper supermode of the narrowest and widest couplers at each saved width error. |
| `fig11_mode_checks` | Access-mode tail at the bus, two-mode residual, and how far W* is from the phase-matched bus width. |
| `fig12_tolerance_fields` | Unconverted power against width error: the model of step 3 (lines) and the fields (dots). |
| `fig13_tolerance_matched` | Tolerance with the bus at W* (model) and at the phase-matched width (fields). |

The mode maps (figures 8 to 10) use EMode's own colour
scale, matplotlib's `plasma` as in EMode's `plot()`: |Ex| with each mode scaled to its
own peak, dark where there is no field, and the silicon outlined in white. All other
figures use matplotlib's default colours: C0 for TE0→TE1, C1 for TE0→TE2, and one default
colour per access width.

## Results (EMode2D, 10 nm grid, `results_emode/`)

Index model (steps 2 and 3: the bus at W*, the anticrossing minimum, treated as phase matched):

| Coupler | Access (nm) | Bus W* (nm) | L_c (um) | kappa (1/um) | S_a - S_m (1e-3/nm) | Tolerance (nm) | First-order (nm) | Worst C-band, index model (dB) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| TE0→TE1 | 280 | 632.8 | 4.4 | 0.357 | 1.92 | ±12.86 | ±16.44 | -20.9 |
| TE0→TE1 | 320 | 697.2 | 7.1 | 0.222 | 2.02 | ±8.11 | ±9.70 | -17.1 |
| TE0→TE1 | 360 | 766.7 | 12.0 | 0.130 | 1.76 | ±5.79 | ±6.52 | -16.2 |
| TE0→TE1 | 400 | 840.8 | 19.8 | 0.079 | 1.42 | ±4.52 | ±4.93 | -16.5 |
| TE0→TE1 | 440 | 917.0 | 30.3 | 0.052 | 1.11 | ±3.85 | ±4.11 | -16.4 |
| TE0→TE1 | 480 | 994.5 | 45.2 | 0.035 | 0.87 | ±3.14 | ±3.54 | -16.6 |
| TE0→TE2 | 280 | 982.5 | 5.1 | 0.306 | 2.52 | ±9.66 | ±10.71 | -17.4 |
| TE0→TE2 | 320 | 1069.4 | 8.5 | 0.185 | 2.79 | ±5.39 | ±5.85 | -15.5 |
| TE0→TE2 | 360 | 1169.9 | 14.6 | 0.108 | 2.39 | ±3.63 | ±3.97 | -15.3 |
| TE0→TE2 | 400 | 1278.6 | 24.0 | 0.065 | 1.90 | ±2.77 | ±3.05 | -15.4 |
| TE0→TE2 | 440 | 1391.7 | 37.3 | 0.042 | 1.48 | ±2.24 | ±2.51 | -15.7 |
| TE0→TE2 | 480 | 1507.0 | 54.2 | 0.029 | 1.17 | ±1.96 | ±2.19 | -15.8 |

Couplers rebuilt at the phase-matched width W_pm (`matched`, fields), and their robustness (`band`, `iso`, `split`, `thickness`; all tolerances at -15 dB unconverted power, read between grid points):

| Coupler | Access (nm) | W_pm (nm) | L_pm (um) | Tolerance 1550 nm | Tolerance C-band | Worst C-band at dW = 0 (dB) | Bus at W_iso | Access only | Bus only | Worst at ±10 nm thickness (dB) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| TE0→TE1 | 280 | 611.8 | 4.19 | ≥ ±10.00 | ±8.30 | -21.0 | ±6.83 | ±5.27 | ≥ ±10.00 | -24.1 |
| TE0→TE1 | 320 | 686.1 | 6.90 | ±8.04 | ±4.59 | -17.1 | ±7.52 | ±3.72 | ±6.56 | -18.1 |
| TE0→TE1 | 360 | 761.1 | 11.98 | ±5.70 | ±2.00 | -16.2 | ±4.93 | ±2.90 | ±5.32 | -17.1 |
| TE0→TE1 | 400 | 837.2 | 19.71 | ±4.58 | ±1.55 | -16.4 | ±3.66 | ±2.24 | ±4.24 | -16.7 |
| TE0→TE1 | 440 | 914.7 | 30.48 | ±3.67 | ±1.17 | -16.4 | ±2.96 | ±1.96 | ±3.80 | -16.9 |
| TE0→TE1 | 480 | 992.7 | 44.56 | ±3.13 | ±1.03 | -16.6 | ±2.62 | ±1.70 | ±3.41 | -17.2 |
| TE0→TE2 | 280 | 956.5 | 4.84 | ±7.45 | ±3.85 | -17.9 | ±7.60 | ±4.32 | ±9.47 | -17.6 |
| TE0→TE2 | 320 | 1057.6 | 8.29 | ±5.29 | ±0.55 | -15.4 | ±3.71 | ±3.22 | ±8.02 | -15.7 |
| TE0→TE2 | 360 | 1164.3 | 14.50 | ±3.63 | ±0.11 | -15.1 | ±2.17 | ±2.41 | ±6.50 | -15.3 |
| TE0→TE2 | 400 | 1275.6 | 23.98 | ±2.74 | ±0.14 | -15.2 | ±1.63 | ±1.93 | ±5.47 | -15.4 |
| TE0→TE2 | 440 | 1389.6 | 37.15 | ±2.26 | ±0.20 | -15.4 | ±1.35 | ±1.61 | ±4.68 | -15.6 |
| TE0→TE2 | 480 | 1505.6 | 54.39 | ±1.94 | ±0.25 | -15.6 | ±1.23 | ±1.41 | ±4.20 | -15.7 |

Checks of the two-mode picture on the same couplers (`matched`): the two-mode residual (share of a supermode's |E|^2 the two strip modes do not explain), the residual left by every guided strip mode, and the mode expansion (every mode of the coupler section, abrupt junctions):

| Coupler | Access (nm) | Residual, two modes (%) | Residual, all guided modes (%) | Captured power | Expansion: lowest 1 - eta at dW = 0 (dB) | Expansion tolerance (nm) |
| --- | --- | --- | --- | --- | --- | --- |
| TE0→TE1 | 280 | 7.40 | 6.05 | 0.9871 | -10.5 | ±0.00 |
| TE0→TE1 | 320 | 2.50 | 2.07 | 0.9944 | -14.8 | ±0.00 |
| TE0→TE1 | 360 | 1.09 | 0.99 | 0.9979 | -19.9 | ±2.68 |
| TE0→TE1 | 400 | 0.69 | 0.50 | 0.9994 | -22.8 | ±3.15 |
| TE0→TE1 | 440 | 0.45 | 0.32 | 0.9997 | -26.4 | ±3.19 |
| TE0→TE1 | 480 | 0.31 | 0.21 | 0.9998 | -28.9 | ±3.08 |
| TE0→TE2 | 280 | 8.37 | 6.78 | 0.9830 | -9.7 | ±0.00 |
| TE0→TE2 | 320 | 2.75 | 2.17 | 0.9939 | -14.8 | ±0.00 |
| TE0→TE2 | 360 | 1.25 | 0.81 | 0.9983 | -19.0 | ±1.60 |
| TE0→TE2 | 400 | 0.78 | 0.50 | 0.9992 | -22.6 | ±1.95 |
| TE0→TE2 | 440 | 0.51 | 0.34 | 0.9996 | -26.4 | ±1.97 |
| TE0→TE2 | 480 | 0.35 | 0.19 | 0.9998 | -28.1 | ±1.76 |

Bus placement at dW = 0 (`modes` at W*, `matched` for W_pm):

| Coupler | Access (nm) | W* (nm) | W_iso (nm) | W_pm (nm) | Access share at W* | Unconverted at W* (dB) |
| --- | --- | --- | --- | --- | --- | --- |
| TE0→TE1 | 280 | 632.8 | 615.5 | 611.8 | 0.31 | -8.6 |
| TE0→TE1 | 320 | 697.2 | 685.7 | 686.1 | 0.37 | -11.6 |
| TE0→TE1 | 360 | 766.7 | 760.0 | 761.1 | 0.41 | -15.0 |
| TE0→TE1 | 400 | 840.8 | 836.1 | 837.2 | 0.43 | -17.2 |
| TE0→TE1 | 440 | 917.0 | 913.4 | 914.7 | 0.45 | -19.4 |
| TE0→TE1 | 480 | 994.5 | 991.6 | 992.7 | 0.45 | -20.5 |
| TE0→TE2 | 280 | 982.5 | 959.3 | 956.5 | 0.32 | -8.7 |
| TE0→TE2 | 320 | 1069.4 | 1055.1 | 1057.6 | 0.38 | -12.6 |
| TE0→TE2 | 360 | 1169.9 | 1161.2 | 1164.3 | 0.43 | -16.6 |
| TE0→TE2 | 400 | 1278.6 | 1272.8 | 1275.6 | 0.45 | -20.0 |
| TE0→TE2 | 440 | 1391.7 | 1387.3 | 1389.6 | 0.46 | -22.0 |
| TE0→TE2 | 480 | 1507.0 | 1503.5 | 1505.6 | 0.47 | -24.2 |

Grid convergence (`converge`):

| Coupler | Access (nm) | Grid (nm) | W_iso (nm) | W* (nm) | W_pm (nm) | L_c (um) | S_a - S_m (1e-3/nm) | First-order tolerance (nm) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| TE0→TE1 | 320 | 20 | 686.39 | 698.20 | 686.38 | 7.087 | 2.268 | ±8.63 |
| TE0→TE1 | 320 | 10 | 685.79 | 697.22 | 685.97 | 7.081 | 2.087 | ±9.38 |
| TE0→TE1 | 320 | 5 | 685.57 | 697.08 | 685.75 | 7.085 | 2.087 | ±9.38 |
| TE0→TE1 | 480 | 20 | 993.21 | 995.18 | 993.85 | 44.634 | 0.880 | ±3.53 |
| TE0→TE1 | 480 | 10 | 991.90 | 994.48 | 992.72 | 45.171 | 0.875 | ±3.51 |
| TE0→TE1 | 480 | 5 | 991.54 | 994.37 | 992.50 | 45.322 | 0.874 | ±3.50 |
| TE0→TE2 | 320 | 20 | 1056.67 | 1070.60 | 1058.53 | 8.483 | 3.046 | ±5.37 |
| TE0→TE2 | 320 | 10 | 1055.09 | 1069.37 | 1057.61 | 8.475 | 2.826 | ±5.79 |
| TE0→TE2 | 320 | 5 | 1054.67 | 1069.11 | 1057.35 | 8.480 | 2.827 | ±5.78 |
| TE0→TE2 | 480 | 20 | 1505.76 | 1508.31 | 1506.98 | 53.738 | 1.239 | ±2.08 |
| TE0→TE2 | 480 | 10 | 1503.57 | 1507.04 | 1505.61 | 54.205 | 1.174 | ±2.18 |
| TE0→TE2 | 480 | 5 | 1503.31 | 1506.81 | 1505.26 | 54.381 | 1.172 | ±2.18 |

Bend loss per 90° (dB): 280 nm: 0.99 at 3 um, 0.21 at 5 um, 0.0026 at 10 um; 320 nm: 0.051 at 3 um, 0.0011 at 5 um, 4.8e-08 at 10 um; 360 nm: 0.0018 at 3 um, 3.4e-06 at 5 um, 3.1e-13 at 10 um; wider access waveguides lose less than 2e-6 dB at 5 um.

What the run shows (the report, `../mdm-design-study/report.tex`, discusses each point):

- From 480 to 320 nm access the coupling grows 6.4-fold and the sensitivity mismatch
  2.3 to 2.4-fold; below 320 nm the access sensitivity stops rising, so at 280 nm the
  ratio is 4.6 to 4.9 times that at 480 nm. The tolerance of the couplers at W_pm grows
  from ±3.13 to ±8.04 nm (TE0→TE1) and from ±1.94 to ±5.29 nm (TE0→TE2) at 1550 nm.
- Over the C-band the TE0→TE1 tolerance grows from ±1.03 to ±4.59 nm (±8.30 at 280 nm);
  the TE0→TE2 couplers keep only ±0.11 to ±0.55 nm for 320 to 480 nm (±3.85 at 280 nm),
  because they leave -15.1 to -15.6 dB unconverted at 1530 nm even without a width
  error.
- An error of the access alone leaves 46 to 73 % of the uniform tolerance; the bus
  alone is tolerated within 20 % of it or better; ±10 nm of thickness leaves at most
  -15.3 dB unconverted.
- W* lies 1.4 to 12 nm above W_pm for 320 to 480 nm access and 21 to 26 nm at 280 nm.
  Built at W_iso instead of W_pm, the couplers keep 80 to 94 % (TE0→TE1) and 60 to 70 %
  (TE0→TE2) of their tolerance for 320 to 480 nm access.
- The two-mode residual is 0.3 to 8.4 %, and every guided strip mode together removes
  only part of it: no third guided mode takes part. The isolated access and bus modes
  overlap (field overlap 0.06 at 480 nm, 0.26 at 320 nm, 0.34 at 280 nm for TE0→TE1).
  The mode expansion confirms the two-mode tolerance at 480 nm but finds an unconverted
  floor at dW = 0 that rises from -28 to -29 dB (480 nm) to -15 dB (320 nm) and -10 dB
  (280 nm) for abrupt junctions; where the modes overlap, its access and bus powers add
  up to 0.91 to 1.04 (320 nm), so the read-out itself is uncertain by a few per cent.
  Below about 360 nm the coupler-level numbers need a propagation simulation with the
  S-bends.
- From 10 to 5 nm grid, the first-order tolerance changes by less than 0.3 %, L_c by
  0.33 %, the bus widths by at most 0.4 nm and the offsets W* - W_pm and W_pm - W_iso by
  at most 0.17 nm. The slopes from the width sweep differ from local differences by up
  to 3 % (TE0→TE1, 320 nm), which affects only the first-order estimate.
- Benchmarks: L_c = 19.8 um against 17.0 um for Wang et al.'s conventional 400 nm
  coupler; for Dai et al.'s TM0→TM1 coupler the isolated phase-matching bus width is
  1035 nm against their 1020 nm, but L_c = 11.4 um is 2.5 times their 4.5 um straight
  section from 3D FDTD with S-bends.

## Limits of the method

- 2D cross-sections only. Coupling in the S-bends, the tapers between bus sections
  and reflections are not modelled. A real coupler needs a shorter straight section
  than L_c, and the size of the junction floor the mode expansion finds for narrow
  access waveguides depends on the S-bends.
- The two-mode formula ignores the overlap of the two waveguides' modes and their
  mutual distortion; the mode expansion includes both but uses abrupt junctions.
- The bus widths W* of the index-model table are too wide (see above); use W_pm
  (`bus_width_phase_matched_nm` in `summary.csv`) for a layout.
- The unconverted power is a coupler-level number. Channel crosstalk in a complete
  multiplexer needs a propagation simulation (EME or FDTD).
- Width, one-waveguide and thickness errors are studied; sidewall angle and gap-only
  errors are not.
