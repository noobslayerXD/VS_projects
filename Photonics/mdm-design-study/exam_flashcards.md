# Exam flashcards: ADC design study

**How to use:** open this file in a Markdown preview (VS Code: `Ctrl+Shift+V`, or on
GitHub). Every answer is folded away. Read the question, answer it **out loud**, then click
to open the answer and check. Mark the ones you missed with an `x` in the box, and repeat
only those.

---

## Part 1: the 8 hooks

Four keywords, in the order of the argument: **pace → tail → sensitive → ratio**.

<details><summary><b>PACE</b>: hooks 4 and 7</summary>

- **4. Supermodes beat.** Half a wavelength apart at L_c → light in the bus. At 2L_c → back in the access.
- **7. Make the bus width where the supermodes are 50/50 (W_pm), then cut at L_c.** Not at the splitting minimum W*, which is up to 26 nm too wide.

</details>

<details><summary><b>TAIL</b>: hooks 1 and 6</summary>

- **1. Narrow → loose grip → long tail → stronger coupling.**
- **6. Too close → squashed and overlapping →** a −15 dB floor at 320 nm, so don't go below 320 to 360 nm.

</details>

<details><summary><b>SENSITIVE</b>: hooks 2 and 3</summary>

- **2. Narrow waveguides are width-sensitive; wide ones barely notice.** This explains why TE2 is worse (fat bus), why bus errors are harmless and why negative errors hurt more.
- **3. Detuning is a difference.** Equal errors on both waveguides partly cancel; an access-only error doesn't.

</details>

<details><summary><b>RATIO</b>: hooks 5 and 8</summary>

- **5. Tolerance ∝ coupling ÷ mismatch.** 6.4 times against 2.3 times → ±3.1 → ±8.0 nm.
- **8. Accuracy: finer grid, walls far away, compare with papers.** Dai's L_c is 2.5 times off; be honest about it.

</details>

---

## Part 2: core flashcards

- [ ] **PACE:** What does it mean that the supermodes beat?
<details><summary>Answer</summary>

They travel at slightly different speeds (different n_eff), so they drift out of step. Their
sum moves the light back and forth. Half a wavelength apart at L_c → all light in the bus.
A whole wavelength apart at 2L_c → back in the access, 0 % converted.

</details>

- [ ] **PACE:** Where does the bus go?
<details><summary>Answer</summary>

At the width where each supermode is half access mode, half bus mode (s = ½, W_pm), with
length L_c. Not at the splitting minimum W*: at 320 nm the upper supermode is only 37 % access
there, so at most 93 % converts and −11.6 dB stays behind with no error. W* is 1.4 to 12 nm
too wide (W_a ≥ 320 nm), and up to 26 nm at 280 nm, because the coupling weakens as the bus widens.

</details>

- [ ] **TAIL:** Why does narrowing raise the coupling?
<details><summary>Answer</summary>

A narrow waveguide holds its light loosely, so the evanescent tail reaches further into the
oxide and the bus. From 480 to 320 nm the access intensity at the bus wall rises from −21.0 to
−12.4 dB (8.6 dB). κ grows 6.4 times.

</details>

- [ ] **TAIL:** Why not go narrower than 320 nm?
<details><summary>Answer</summary>

1. **The floor:** the modes overlap (0.06 at 480 → 0.34 at 280) and get squashed. A mode expansion with no width error leaves −15 dB at 320 nm and about −10 dB at 280 nm.
2. **Bend loss** at 280 nm: 0.99 dB at 3 µm radius, 0.21 dB at 5 µm, so it needs about 10 µm bends. At 320 nm: 0.05 dB at 3 µm, 0.001 dB at 5 µm.
3. Below about 360 nm the results grow uncertain (abrupt junctions; S-bends not simulated).

</details>

- [ ] **SENSITIVE:** Why is a narrow waveguide more sensitive to width?
<details><summary>Answer</summary>

More of its light sits at the sidewalls, so moving a sidewall changes its index more. It's not
just the percentage: S_a levels off below 320 nm (4.62 and 4.66 × 10⁻³/nm at 320 and 280 nm),
because so much of the mode is already out in the oxide. Same root cause as the long tail.

</details>

- [ ] **SENSITIVE:** Why is TE2 worse than TE1?
<details><summary>Answer</summary>

1. Its bus is much wider (1276 against 837 nm at a 400 nm access), and a wide waveguide barely notices width (small S_m), so the mismatch |S_a − S_m| is bigger.
2. Its coupling is 14 to 19 % weaker.

</details>

- [ ] **SENSITIVE:** Why is an access-only error worse than a uniform one?
<details><summary>Answer</summary>

Detuning is the difference between the two indices. A uniform error shifts both in the same
direction, so they partly cancel. An access-only error has nothing to cancel against. It keeps
only 46 to 73 % of the uniform tolerance (at 480 nm, TE1: ±3.1 → ±1.7 nm). A bus-only error
keeps at least 80 %.

</details>

- [ ] **RATIO:** Why does the tolerance improve?
<details><summary>Answer</summary>

To first order, tolerance ≈ 0.18 Δn_min / |S_a − S_m| (Eq. 3), so coupling divided by mismatch.
From 480 to 320 nm the coupling grows 6.4 times and the mismatch only 2.3 times (TE2: 2.4).
Tolerance at 1550 nm: ±3.1 → ±8.0 nm (TE1), ±1.9 → ±5.3 nm (TE2), so 2.6 to 2.7 times better.

</details>

- [ ] **RATIO:** Why trust the simulations?
<details><summary>Answer</summary>

- **Grid:** 20, 10 and 5 nm grids. Going from 10 to 5 nm changes the tolerance by less than 0.3 % and L_c by 0.33 %.
- **Walls:** less than 0.2 % of any mode's |E|² within 300 nm of the simulation-box walls.
- **Papers:** Wang's L_c 19.8 against 17.0 µm. Dai's bus width 1035 against 1020 nm.
- **Honest part:** Dai's L_c is 11.4 µm against their 4.5 µm straight section (2.5 times). Their 3D FDTD includes S-bends, which also couple, but 2.5 times is too much to blame on the bends without testing.

</details>

---

## Part 3: likely examiner questions

- [ ] Why is mode-division multiplexing useful, and why use an ADC?
<details><summary>Answer</summary>

MDM raises the capacity of a link by sending independent channels on different spatial modes of
one waveguide. An ADC is simple and short, and couplers can be cascaded: one adds TE1, the next
adds TE2. The downsides: ADCs are sensitive to fabrication errors and narrowband.

</details>

- [ ] What is phase matching, and why must the bus be wider?
<details><summary>Answer</summary>

Both modes need the same effective index (the same pace), or only part of the light crosses.
Higher-order modes have a lower n_eff, so the bus must be wider for its TE1 or TE2 to reach the
index of the access TE0. At a 400 nm access: 837 nm bus for TE1, 1276 nm for TE2.

</details>

- [ ] What is a supermode?
<details><summary>Answer</summary>

When the two waveguides are close, the light travels as two modes of the coupled pair, the upper
and the lower supermode. Each is a mix of the access mode and the bus mode. Light launched in
the access excites both, and their beating moves it into the bus.

</details>

- [ ] What is the −15 dB criterion, and why that value?
<details><summary>Answer</summary>

At most 3.2 % of the light stays unconverted, about 0.14 dB of excess loss. The exact value
doesn't change the conclusion: at −20 dB the tolerances shrink to 0.49 to 0.57 of their values,
but the gain from 480 to 320 nm stays 2.5 to 2.8 times.

</details>

- [ ] What are W_iso, W* and W_pm?
<details><summary>Answer</summary>

- **W_iso:** each waveguide solved alone, bus width with equal indices. The textbook method, used by Dai.
- **W\*:** the bus width with the smallest supermode splitting. Up to 26 nm too wide.
- **W_pm:** the bus width where the supermodes are 50/50 (from the fields). **The design.**

W_iso is close (W_pm is 0.5 to 3 nm wider), but building at W_iso keeps only 60 to 70 % of the
TE2 tolerance (80 to 94 % for TE1), for W_a ≥ 320 nm.

</details>

- [ ] Why does a negative width error hurt more than a positive one?
<details><summary>Answer</summary>

The index doesn't change linearly with width: a narrower waveguide's index changes faster. A
negative error narrows the access, so the detuning grows faster than linear. At 400 nm (TE1)
it's 9 % above the linear value at −10 nm and 10 % below it at +10 nm. (Shown for W_a ≥ 360 nm.)

</details>

- [ ] What happens over the C-band?
<details><summary>Answer</summary>

TE1 still improves: ±1.0 → ±4.6 nm (480 → 320 nm). TE2 keeps only ±0.1 to ±0.55 nm, below even
the 0.6 nm within-chip variation, because at 1530 nm it already leaves −15.1 to −15.6 dB with no
width error. TE2 needs a broadband design (Lu et al. 2015 shows a route for power splitters).

</details>

- [ ] Is ±8 nm good enough for real fabrication?
<details><summary>Answer</summary>

Selvaraja et al. (193 nm lithography, dry etching): 2.6 nm linewidth uniformity across a 200 mm
wafer, under 2 nm chip to chip, under 0.6 nm within a chip, before any systematic process bias.
At 1550 nm, ±8.0 nm leaves room for the wafer variation plus some bias. Over the C-band, TE1 at
320 nm (±4.6 nm) is still above 2.6 nm, while at 480 nm (±1.0 nm) it isn't.

</details>

- [ ] What about silicon thickness errors?
<details><summary>Answer</summary>

±10 nm of thickness leaves at most −16.7 dB (TE1) and −15.3 dB (TE2) unconverted, so it stays
within the limit.

</details>

- [ ] What does the two-mode model ignore, and how did you check it?
<details><summary>Answer</summary>

1. **Distortion:** each mode is squashed by its neighbour. The two single-waveguide modes leave 0.35 % of a supermode unexplained at 480 nm, 2.8 % at 320 and 7.6 % at 280.
2. **Overlap:** the isolated modes overlap, 0.06 → 0.26 → 0.34.

**Checks:** a fit with all guided modes barely helped (7.4 → 6.1 % at 280 nm), so no third mode
takes part. A mode expansion with all ten solved modes (captures over 98 % of the power) agrees
at 480 nm (±3.1 and ±1.8 against ±3.1 and ±1.9 nm) but shows the floor for narrower access.

</details>

- [ ] What do "metal walls" and sub-pixel averaging mean in your method?
<details><summary>Answer</summary>

- **Walls:** the simulation box ends in metal walls, 1.5 µm beside and 1 µm above and below the silicon. The modes have faded before them (less than 0.2 % within 300 nm), so they don't affect the results.
- **Sub-pixel averaging:** a 10 nm cell that's partly silicon gets a mixed permittivity, so a 5 nm error (each wall moves 2.5 nm) changes the result smoothly instead of in steps.

</details>

- [ ] What does your study leave out?
<details><summary>Answer</summary>

Only 2D cross-sections are solved, so S-bends, tapers and reflections are not modelled. Also not
studied: sidewall angle, gap-only errors, scattering loss (which grows as the access narrows),
and the crosstalk of a full multiplexer.

</details>

- [ ] What would you do next?
<details><summary>Answer</summary>

A propagation simulation with the S-bends (to fix the junction floor), a broadband TE2 design,
the crosstalk of a full multiplexer, and in the end fabricating and measuring the couplers.

</details>

- [ ] Why TE polarisation, 1550 nm and 220 nm silicon?
<details><summary>Answer</summary>

220 nm silicon-on-insulator is the standard platform. 1550 nm is the middle of the telecom
C-band. Dai et al. showed the TM case, and this study treats TE. With oxide above and below, the
vertical symmetry keeps TE and TM modes from mixing.

</details>

- [ ] How did you work, and how did you use AI?
<details><summary>Answer</summary>

Answer honestly and consistently with your AI declaration. Be ready to explain every method
step in your own words: (i) single waveguides → n(W) and S; (ii) bus-width scans → W*,
Δn_min, L_c; (iii) the same with width errors → index model; (iv) bend solver; then the
mode-field fit → s and W_pm, the designs at W_pm with errors, and the mode expansion.

</details>
