// The 10-minute talk on the ADC design study, as presentation.pptx.
//
//   python make_assets.py      (mode-field images and assets/data.json from the EMode results)
//   node build_deck.js         (needs pptxgenjs and playwright: npm install pptxgenjs playwright)
//
// Every number on the slides comes from assets/data.json, which make_assets.py reads
// from ../../adc-emode-study/results_emode/results.json. If APPLY_THEME points to the
// pptx skill's scripts/apply_theme.js, the theme colours and fonts are written into the
// deck afterwards; without it PowerPoint shows its stock palette for the scheme colours.
const fs = require("fs");
const path = require("path");
const pptxgen = require("pptxgenjs");

const HERE = __dirname;
const A = (f) => path.join(HERE, "assets", f);
const D = JSON.parse(fs.readFileSync(A("data.json"), "utf8"));
const OUT = path.join(HERE, "presentation.pptx");

// Colours from EMode's plasma scale, the scale of every mode picture in the talk
const THEME = {
  name: "Plasma",
  headFontFace: "Cambria",
  bodyFontFace: "Calibri",
  colors: {
    dk1: "1D1A2B", lt1: "FFFFFF", dk2: "160F29", lt2: "EEEBF3",
    accent1: "6A00A8", accent2: "E16462", accent3: "FCA636", accent4: "8C8A99",
    accent5: "B12A90", accent6: "0D0887", hlink: "6A00A8", folHlink: "B12A90",
  },
};
const HEX = THEME.colors;               // for the options that take hex only
const INK = "3A3550";                   // body text on white
const MUTED = "6E6985";                 // captions
const TE1 = HEX.accent1, TE2 = HEX.accent2, REF = HEX.accent4, AMBER = HEX.accent3;

const pres = new pptxgen();
pres.layout = "LAYOUT_WIDE";            // 13.333 x 7.5 in
pres.theme = { headFontFace: THEME.headFontFace, bodyFontFace: THEME.bodyFontFace };
pres.author = "Jacob Holm";
pres.title = "Access-waveguide width and the fabrication tolerance of silicon ADCs";
const C = pres.SchemeColor;

// ------------------------------------------------------------------------- layouts
pres.defineSlideMaster({
  title: "Title dark",
  background: { color: C.text2 },
  objects: [
    { placeholder: { options: { name: "title", type: "title", x: 0.6, y: 1.55, w: 6.6, h: 2.6, fontSize: 40,
      color: C.background1, valign: "bottom", align: "left", margin: 0 }, text: "" } },
    { placeholder: { options: { name: "subtitle", type: "body", x: 0.6, y: 4.35, w: 6.4, h: 1.0, fontSize: 18,
      color: C.background2, valign: "top", align: "left", margin: 0 }, text: "" } },
    { placeholder: { options: { name: "byline", type: "body", x: 0.6, y: 6.15, w: 6.6, h: 0.8, fontSize: 13,
      color: C.accent3, valign: "bottom", align: "left", margin: 0 }, text: "" } },
  ],
});
pres.defineSlideMaster({
  title: "Content",
  background: { color: C.background1 },
  objects: [
    { placeholder: { options: { name: "title", type: "title", x: 0.6, y: 0.4, w: 12.13, h: 1.2, fontSize: 30,
      color: C.text1, valign: "top", align: "left", margin: 0 }, text: "" } },
  ],
  slideNumber: { x: 12.33, y: 7.0, w: 0.5, h: 0.3, fontFace: "Calibri", fontSize: 10, color: MUTED, align: "right" },
});
pres.defineSlideMaster({
  title: "Closing dark",
  background: { color: C.text2 },
  objects: [
    { placeholder: { options: { name: "title", type: "title", x: 0.6, y: 0.6, w: 7.2, h: 1.9, fontSize: 34,
      color: C.background1, valign: "top", align: "left", margin: 0 }, text: "" } },
    { placeholder: { options: { name: "body", type: "body", x: 0.6, y: 2.85, w: 6.9, h: 3.9, fontSize: 18,
      color: C.background2, valign: "top", align: "left", margin: 0 }, text: "" } },
  ],
  slideNumber: { x: 12.33, y: 7.0, w: 0.5, h: 0.3, fontFace: "Calibri", fontSize: 10, color: "8C8A99", align: "right" },
});

// ------------------------------------------------------------------------- helpers
const CATS = D.widths.map(String);
const ser = (name, values) => ({ name, labels: CATS, values });
const flat = (name, v) => ser(name, CATS.map(() => v));

// Keep a number on the same line as its unit, and print negative numbers with a minus sign
const nb = (s) => s.replace(/(\d) (nm|dB|µm|%|×)/g, "$1\u00A0$2");
const num = (v, d = 1) => v.toFixed(d).replace("-", "\u2212");

function text(slide, runs, opts) {
  runs = runs.map((r) => ({ ...r, text: nb(r.text) }));
  slide.addText(runs, { isTextBox: true, fontFace: "Calibri", fontSize: 16, color: INK, margin: 0,
    valign: "top", paraSpaceAfter: 8, ...opts });
}

// Text with subscripts: "S_a" -> S with subscript a ("_" followed by letters, digits or "pm")
function sub(s, base = {}) {
  const out = [];
  const re = /_\{([^}]*)\}|_([A-Za-z0-9]+)/g;
  let last = 0, m;
  s = nb(s);
  while ((m = re.exec(s)) !== null) {
    if (m.index > last) out.push({ text: s.slice(last, m.index), options: { ...base } });
    out.push({ text: m[1] || m[2], options: { ...base, subscript: true } });
    last = re.lastIndex;
  }
  if (last < s.length) out.push({ text: s.slice(last), options: { ...base } });
  return out;
}

function caption(slide, s, opts) {
  text(slide, sub(s), { fontSize: 12, color: MUTED, ...opts });
}

// A native line chart in the deck's style; `ref` adds a dashed grey threshold series
function lineChart(slide, { x, y, w, h, title, series, colors, yTitle, yMin, yMax, yStep, legend = false, ref, objectName }) {
  const common = {
    x, y, w, h, objectName,
    showTitle: !!title, title: title || "", titleFontFace: "+mn-lt", titleFontSize: 14, titleColor: INK,
    catAxisLabelFontFace: "+mn-lt", valAxisLabelFontFace: "+mn-lt", catAxisLabelFontSize: 12,
    valAxisLabelFontSize: 12, catAxisLabelColor: INK, valAxisLabelColor: INK,
    showCatAxisTitle: true, catAxisTitle: "Access width (nm)", catAxisTitleFontSize: 12,
    catAxisTitleColor: MUTED, catAxisTitleFontFace: "+mn-lt",
    showValAxisTitle: !!yTitle, valAxisTitle: yTitle || "", valAxisTitleFontSize: 12,
    valAxisTitleColor: MUTED, valAxisTitleFontFace: "+mn-lt",
    valGridLine: { color: "E4E1EC", size: 0.75 }, catGridLine: { style: "none" },
    catAxisLineShow: true, valAxisLineShow: false,
    valAxisMinVal: yMin, valAxisMaxVal: yMax, valAxisMajorUnit: yStep,
    showLegend: legend, legendPos: "t", legendFontFace: "+mn-lt", legendFontSize: 12, legendColor: INK,
  };
  const main = { type: pres.charts.LINE, data: series,
    options: { chartColors: colors, lineSize: 2.5, lineDataSymbol: "circle", lineDataSymbolSize: 8 } };
  if (!ref) {
    slide.addChart(pres.charts.LINE, series, { ...common, chartColors: colors, lineSize: 2.5,
      lineDataSymbol: "circle", lineDataSymbolSize: 8 });
    return;
  }
  const dashed = { type: pres.charts.LINE, data: [flat(ref.name, ref.value)],
    options: { chartColors: [REF], lineSize: 1.5, lineDash: "dash", lineDataSymbol: "none" } };
  slide.addChart([main, dashed], common);
}

const pct = (v) => Math.round(100 * v);
const f1 = (v) => num(v, 1);
const t1 = D.tol_1550["TE0-TE1"], t2 = D.tol_1550["TE0-TE2"];
const c1 = D.tol_cband["TE0-TE1"], c2 = D.tol_cband["TE0-TE2"];
const i = (w) => D.widths.indexOf(w);
const k = D.kappa["TE0-TE1"], mm = D.mismatch["TE0-TE1"];
const accessOnly = [...D.access_only_fraction["TE0-TE1"], ...D.access_only_fraction["TE0-TE2"]];

async function main() {
  // The schematic of the report, as a PNG printed by Chromium from its SVG
  const { chromium } = require("playwright");
  const svg = fs.readFileSync(path.join(HERE, "..", "figures", "adc_schematic.svg"), "utf8");
  const browser = await chromium.launch();
  const page = await browser.newPage({ viewport: { width: 960, height: 574 }, deviceScaleFactor: 3 });
  await page.setContent(`<html><body style="margin:0">${svg}</body></html>`);
  await page.screenshot({ path: A("schematic_top.png"), clip: { x: 0, y: 0, width: 960, height: 298 } });
  await page.screenshot({ path: A("schematic_cross.png"), clip: { x: 14, y: 299, width: 464, height: 266 } });
  await browser.close();

  // ------------------------------------------------------------------ 1. title
  let s = pres.addSlide({ masterName: "Title dark" });
  s.addText("How narrow should the access waveguide be?", { placeholder: "title" });
  s.addText("Width tolerance of silicon asymmetric directional couplers for mode multiplexing",
    { placeholder: "subtitle" });
  s.addText("Jacob Holm · 202209855\nPhotonic Integrated Circuits, Aarhus University · December 2026",
    { placeholder: "byline" });
  const names = [["access", "access waveguide alone"], ["bus", "bus alone"], ["upper", "upper supermode"],
    ["lower", "lower supermode"]];
  names.forEach(([n, label], j) => {
    s.addImage({ path: A(`te1_320_${n}.png`), x: 7.93, y: j * 1.875, w: 5.403, h: 1.875,
      sizing: { type: "cover", w: 5.403, h: 1.875 }, objectName: `field ${n}`,
      altText: `|Ex| of the ${label}, 320 nm TE0 to TE1 coupler` });
    s.addText(label, { isTextBox: true, x: 8.08, y: j * 1.875 + 0.1, w: 3.0, h: 0.3, fontSize: 11,
      color: "FFFFFF", margin: 0, objectName: `label ${n}` });
  });
  s.addNotes(
    "Mode-division multiplexing sends separate channels on separate spatial modes, and on a silicon chip " +
    "those modes can be made with cascaded asymmetric directional couplers. The pictures on the right are " +
    "EMode solutions of one of my couplers: the access waveguide's mode, the bus mode, and the two " +
    "supermodes they form together. My question is how wide the access waveguide should be. It sounds like " +
    "a detail, but it decides how much fabrication error the coupler survives, and that is what I want to " +
    "show in the next ten minutes.");

  // ------------------------------------------------------------- 2. the device
  s = pres.addSlide({ masterName: "Content" });
  s.addText(sub("An ADC hands TE0 over to a higher-order bus mode as long as the two indices match"),
    { placeholder: "title" });
  s.addImage({ path: A("schematic_top.png"), x: 0.6, y: 1.65, w: 10.4, h: 10.4 * 298 / 960, objectName: "top view",
    altText: "Top view of two cascaded asymmetric directional couplers, TE0 to TE1 and TE0 to TE2" });
  s.addImage({ path: A("schematic_cross.png"), x: 0.6, y: 4.98, w: 3.4, h: 3.4 * 266 / 464,
    objectName: "cross-section", altText: "Cross-section with the uniform width error: every wall moves by dW/2" });
  text(s, [
    { text: "Two couplers, TE0→TE1 and TE0→TE2 (the TE1 and the TE2 coupler). Each bus width is chosen so that " +
      "its mode has the same effective index as the access TE0.", options: { breakLine: true } },
    { text: "A lithography or etch bias moves every wall by ΔW/2, so both widths change by ΔW and the coupler is " +
      "detuned by ", options: {} },
    ...sub("(S_m − S_a)·ΔW."), { text: "", options: { breakLine: true } },
    { text: "I call a coupler tolerant to ±ΔW when at most 3.2 % of the light (−15 dB) stays in the access waveguide.",
      options: {} },
  ], { x: 4.35, y: 5.05, w: 8.38, h: 1.95, fontSize: 15, paraSpaceAfter: 8, objectName: "explanation" });
  s.addNotes(
    "Here is the layout: each coupler takes the fundamental mode from a narrow access waveguide and puts it " +
    "into a higher mode of a wider bus. That only works while the two effective indices are equal. The " +
    "problem is fabrication. An etch bias moves every sidewall, so both waveguides get wider or narrower by " +
    "the same amount, but their indices do not move at the same rate, S_a and S_m. The difference detunes the " +
    "coupler. As a criterion I use minus 15 dB unconverted, so about 3 percent of the light left behind, and the " +
    "tolerance is the largest width error that still meets it.");

  // -------------------------------------------------------- 3. the trade-off
  s = pres.addSlide({ masterName: "Content" });
  s.addText(sub("A narrower access waveguide reaches further into the bus, but its index also reacts more to width"),
    { placeholder: "title" });
  [[480, 0.6], [320, 5.45]].forEach(([wa, x]) => {
    s.addImage({ path: A(`tail_${wa}.png`), x, y: 2.15, w: 4.45, h: 4.45 * 660 / 1250, objectName: `tail ${wa}`,
      altText: `Access mode alone, ${wa} nm, intensity on a log scale` });
    text(s, [{ text: `Access width ${wa} nm`, options: { bold: true, color: "1D1A2B" } }],
      { x, y: 1.75, w: 4.45, h: 0.35, fontSize: 15, objectName: `tail label ${wa}` });
    caption(s, `${f1(D.tail_dB[String(wa)])} dB at the bus wall, relative to the peak`,
      { x, y: 2.15 + 4.45 * 660 / 1250 + 0.08, w: 4.45, h: 0.3, objectName: `tail caption ${wa}` });
  });
  caption(s, "Access mode alone, |E_x|² on a log scale (30 dB), bus outlined on the right",
    { x: 10.25, y: 2.15, w: 2.48, h: 1.2, fontSize: 12 });
  text(s, [
    { text: "To first order the tolerance is coupling over sensitivity mismatch:", options: { breakLine: true } },
    ...sub("ΔW_tol ≈ 0.18 · Δn_min / |S_a − S_m|", { fontFace: "Cambria", fontSize: 24, color: "1D1A2B" }),
  ], { x: 0.6, y: 5.0, w: 8.0, h: 1.3, fontSize: 16, paraSpaceAfter: 6, objectName: "figure of merit" });
  text(s, [{ text: "Hypothesis: the coupling grows faster than the mismatch, until bend loss sets a lower limit.",
    options: { italic: true } }], { x: 0.6, y: 6.4, w: 11.0, h: 0.4, fontSize: 16, objectName: "hypothesis" });
  s.addNotes(
    "Why should the access width matter? On the left the access mode alone, at 480 and at 320 nm, with the " +
    "intensity on a log scale. The narrow one leaks much further into the gap: at the bus wall it is " +
    "minus 12 dB instead of minus 21. That gives stronger coupling. But a narrow waveguide is also more " +
    "sensitive to its width. To first order the tolerance is the coupling divided by the sensitivity " +
    "mismatch, so the question is which of the two grows faster. My hypothesis was that the coupling wins, " +
    "until bend loss of the very narrow waveguide stops it.");

  // ------------------------------------------------------------- 4. the method
  s = pres.addSlide({ masterName: "Content" });
  s.addText(sub("I read the phase matching off the mode fields: how evenly each supermode mixes the two waveguide modes"),
    { placeholder: "title" });
  const iw = 3.55, ih = 3.55 * 660 / 2141, iy = 2.45;
  const xs = [0.6, 4.88, 9.18];
  [["upper", "upper supermode"], ["access", "access alone"], ["bus", "bus alone"]].forEach(([n, label], j) => {
    s.addImage({ path: A(`te1_400_${n}.png`), x: xs[j], y: iy, w: iw, h: ih, objectName: `method ${n}`,
      altText: `|Ex| of the ${label}, 400 nm TE0 to TE1 coupler` });
    caption(s, label, { x: xs[j], y: iy + ih + 0.08, w: iw, h: 0.3, objectName: `method label ${n}` });
  });
  const a = Math.sqrt(D.share_400.upper), b = Math.sqrt(1 - D.share_400.upper);
  text(s, [{ text: `≈ ${a.toFixed(2)}`, options: {} }],
    { x: 4.17, y: iy + ih / 2 - 0.25, w: 0.69, h: 0.5, fontFace: "Cambria", fontSize: 20, color: "1D1A2B",
      align: "center", valign: "middle", objectName: "op a" });
  text(s, [{ text: `+ ${b.toFixed(2)}`, options: {} }],
    { x: 8.45, y: iy + ih / 2 - 0.25, w: 0.71, h: 0.5, fontFace: "Cambria", fontSize: 20, color: "1D1A2B",
      align: "center", valign: "middle", objectName: "op b" });
  text(s, [
    { text: `Access share of this supermode: s = ${D.share_400.upper.toFixed(2)}. `, options: {} },
    { text: "An even mixture, s = ½, means phase matching, so the bus width where s = ½ is the design: ", options: {} },
    ...sub("W_pm."),
  ], { x: 0.6, y: 4.3, w: 12.1, h: 0.9, fontSize: 18, objectName: "share" });
  caption(s, "EMode2D 1.0.8, 10 nm grid · single waveguides 240–1700 nm · bus-width scans through the anticrossing · " +
    "width errors up to ±20 nm · couplers rebuilt at W_pm and solved with width, single-waveguide, thickness and " +
    "wavelength errors · a mode expansion over all modes of the section · grid check at 20, 10 and 5 nm",
    { x: 0.6, y: 5.85, w: 12.1, h: 0.9, fontSize: 14, objectName: "pipeline" });
  s.addNotes(
    "Everything comes from 2D mode solves in EMode. The step I want to show is this one. I solve the " +
    "coupler and each waveguide alone on the same grid, and fit each supermode as a mix of the two " +
    "single-waveguide modes. The share of the access mode tells me how close the coupler is to phase " +
    "matching: at phase matching it is exactly one half. Here it is 0.43, so this bus is slightly too wide. " +
    "I use that to place the bus, then rebuild every coupler there and solve it with width errors, errors " +
    "of one waveguide only, thickness errors and at the edges of the C-band. I also checked the grid down " +
    "to 5 nm.");

  // ------------------------------------------------------ 5. coupling vs mismatch
  s = pres.addSlide({ masterName: "Content" });
  s.addText(sub(`From 480 to 320 nm the coupling grows ${(k[i(320)] / k[i(480)]).toFixed(1)}-fold, the ` +
    `sensitivity mismatch only ${(mm[i(320)] / mm[i(480)]).toFixed(1)}-fold`), { placeholder: "title" });
  lineChart(s, { x: 0.45, y: 1.75, w: 6.2, h: 4.4, title: "Coupling coefficient κ (µm⁻¹)",
    series: [ser("TE₀→TE₁", D.kappa["TE0-TE1"]), ser("TE₀→TE₂", D.kappa["TE0-TE2"])],
    colors: [TE1, TE2], yMin: 0, yMax: 0.4, yStep: 0.1, legend: true, objectName: "kappa chart" });
  lineChart(s, { x: 6.75, y: 1.75, w: 6.2, h: 4.4, title: "Sensitivity mismatch (10⁻³ nm⁻¹)",
    series: [ser("TE₀→TE₁", D.mismatch["TE0-TE1"]), ser("TE₀→TE₂", D.mismatch["TE0-TE2"])],
    colors: [TE1, TE2], yMin: 0, yMax: 3, yStep: 0.5, legend: true, objectName: "mismatch chart" });
  caption(s, `Below 320 nm the access sensitivity stops rising (S_a = ${D.s_a["320"].toFixed(2)} and ` +
    `${D.s_a["280"].toFixed(2)} × 10⁻³ nm⁻¹ at 320 and 280 nm) while κ keeps growing.`,
    { x: 0.6, y: 6.35, w: 12.1, h: 0.45, fontSize: 14, color: INK, objectName: "saturation" });
  s.addNotes(
    "And this is the answer to that question. On the left the coupling coefficient: from 480 to 320 nm it " +
    "goes up more than six times. On the right the sensitivity mismatch: it also goes up, but only a " +
    "little over two times. Below 320 nm something nice happens: the access sensitivity stops growing, so " +
    "the mismatch even drops while the coupling keeps rising. The TE0 to TE2 coupler behaves the same way; " +
    "its wide bus makes the mismatch larger and its coupling is 14 to 19 percent weaker, so it is always a " +
    "bit worse.");

  // -------------------------------------------------------------- 6. tolerance
  s = pres.addSlide({ masterName: "Content" });
  s.addText(sub(`So the tolerance grows from ±${f1(t1[i(480)])} to ±${f1(t1[i(320)])} nm (TE1 coupler) and from ` +
    `±${f1(t2[i(480)])} to ±${f1(t2[i(320)])} nm (TE2 coupler)`), { placeholder: "title" });
  lineChart(s, { x: 0.45, y: 1.7, w: 8.3, h: 5.0, title: "Width tolerance at 1550 nm, bus phase-matched (±nm)",
    series: [ser("TE₀→TE₁", t1), ser("TE₀→TE₂", t2)], colors: [TE1, TE2], yMin: 0, yMax: 11, yStep: 2,
    legend: true, ref: { name: "2.6 nm wafer-scale variation", value: 2.6 }, objectName: "tolerance chart" });
  text(s, [
    { text: "Dashed: the 2.6 nm linewidth variation across a 200 mm wafer after etching (Selvaraja et al. 2010).",
      options: { breakLine: true } },
    ...sub("At 280 nm the TE1 coupler stays below −15 dB over the whole ±10 nm that was solved."),
    { text: "", options: { breakLine: true } },
    { text: "The first-order estimate is 0.2 to 0.4 nm too optimistic for 400 nm and wider, more for narrower " +
      "access, where the coupling itself changes with the error.", options: {} },
  ], { x: 9.05, y: 1.95, w: 3.68, h: 4.6, fontSize: 15, paraSpaceAfter: 14, objectName: "tolerance notes" });
  s.addNotes(
    "So the tolerance follows. With the bus at the phase-matched width, TE0 to TE1 goes from plus minus 3.1 " +
    "nm at 480 to 8 nm at 320, and TE0 to TE2 from 1.9 to 5.3. The dashed line is the wafer-scale " +
    "linewidth variation reported by Selvaraja and co-workers: with a wide access waveguide the TE0 to TE2 " +
    "coupler is below it, with a narrow one it has room for a process bias too. That supports the " +
    "hypothesis. The simple first-order formula gets the trend right but is always a bit optimistic.");

  // --------------------------------------------------------------- 7. the bus
  s = pres.addSlide({ masterName: "Content" });
  const off = [...D.wstar_minus_wpm["TE0-TE1"], ...D.wstar_minus_wpm["TE0-TE2"]];
  s.addText(sub(`The minimum of the supermode splitting is not phase matching: it puts the bus up to ` +
    `${Math.round(Math.max(...off))} nm too wide`), { placeholder: "title" });
  const sw = 5.1, sh = 5.1 * 660 / 1917;
  text(s, [{ text: "320 nm TE0→TE1 coupler, bus at the splitting minimum", options: { bold: true, color: "1D1A2B" } }],
    { x: 0.6, y: 1.75, w: sw, h: 0.35, fontSize: 14, objectName: "wstar label" });
  [["upper", D.share_320.upper], ["lower", D.share_320.lower]].forEach(([n, sh2], j) => {
    const y = 2.15 + j * (sh + 0.5);
    s.addImage({ path: A(`te1_320_${n}.png`), x: 0.6, y, w: sw, h: sh, objectName: `wstar ${n}`,
      altText: `${n} supermode of the 320 nm TE0 to TE1 coupler with the bus at the splitting minimum` });
    caption(s, `${n} supermode: ${pct(sh2)} % in the access waveguide, not 50 %`,
      { x: 0.6, y: y + sh + 0.06, w: sw, h: 0.3, objectName: `wstar caption ${n}` });
  });
  lineChart(s, { x: 6.35, y: 1.7, w: 6.6, h: 4.45, title: "Built at the splitting minimum: unconverted power (dB)",
    series: [ser("TE₀→TE₁", D.unconverted_at_wstar_dB["TE0-TE1"]),
      ser("TE₀→TE₂", D.unconverted_at_wstar_dB["TE0-TE2"])], colors: [TE1, TE2], yMin: -26, yMax: -6, yStep: 4,
    legend: true, ref: { name: "−15 dB criterion", value: -15 }, objectName: "wstar chart" });
  caption(s, "The coupling weakens as the bus widens, which moves the splitting minimum above phase matching.",
    { x: 6.5, y: 6.3, w: 6.2, h: 0.5, fontSize: 14, color: INK, objectName: "wstar reason" });
  s.addNotes(
    "One finding I did not expect. A common shortcut is to place the bus where the two supermodes are " +
    "closest in index. The fields show that this is wrong for narrow access waveguides: at 320 nm the " +
    "upper supermode is only 37 percent access mode instead of 50. Built that way, the coupler already " +
    "leaves almost minus 12 dB behind before any fabrication error, and at 280 nm the bus is up to 26 nm " +
    "too wide. The reason is that the coupling itself gets weaker as the bus widens, which shifts the minimum. " +
    "Equal isolated indices are much closer, but for TE0 to TE2 they still cost 30 to 40 percent of the " +
    "tolerance, so I use the field-based width.");

  // --------------------------------------------------------------- 8. C-band
  s = pres.addSlide({ masterName: "Content" });
  s.addText(sub("Across the C-band the TE2 coupler keeps almost no width margin"), { placeholder: "title" });
  lineChart(s, { x: 0.45, y: 1.6, w: 6.2, h: 4.3, title: "TE₀→TE₁ tolerance (±nm)",
    series: [ser("1550 nm", t1), ser("1530–1565 nm", c1)], colors: [TE1, AMBER], yMin: 0, yMax: 11, yStep: 2,
    legend: true, objectName: "cband TE1" });
  lineChart(s, { x: 6.75, y: 1.6, w: 6.2, h: 4.3, title: "TE₀→TE₂ tolerance (±nm)",
    series: [ser("1550 nm", t2), ser("1530–1565 nm", c2)], colors: [TE2, AMBER], yMin: 0, yMax: 11, yStep: 2,
    legend: true, objectName: "cband TE2" });
  text(s, [
    ...sub(`Over the band the TE1 coupler still gains, from ±${f1(c1[i(480)])} to ±${f1(c1[i(320)])} nm. The TE2 ` +
      `couplers from 320 to 480 nm keep ±${c2[i(360)].toFixed(1)} to ±${c2[i(320)].toFixed(2)} nm, because at 1530 nm they ` +
      "already leave about −15 dB unconverted with no width error."), { text: "", options: { breakLine: true } },
    { text: `An error of the access width alone leaves ${pct(Math.min(...accessOnly))} to ` +
      `${pct(Math.max(...accessOnly))} % of the tolerance; ±10 nm of silicon thickness never reaches −15 dB.`,
      options: {} },
  ], { x: 0.6, y: 6.0, w: 12.1, h: 1.0, fontSize: 14, paraSpaceAfter: 6, objectName: "cband notes" });
  s.addNotes(
    "Then the wavelength. A real multiplexer has to work across the C-band, so I combined width errors with " +
    "wavelengths from 1530 to 1565 nm. For TE0 to TE1 the narrow access still helps, the band tolerance " +
    "goes from 1 to about 4.6 nm. TE0 to TE2 is the problem: without any width error it is already right at " +
    "minus 15 dB at 1530 nm, so almost no margin is left for fabrication. Two smaller checks: if only the " +
    "access width is wrong, about half to three quarters of the tolerance remains, and thickness errors of " +
    "10 nm are not a problem.");

  // ------------------------------------------------------------ 9. the limit
  s = pres.addSlide({ masterName: "Content" });
  s.addText(sub("Below about 360 nm the coupler stops behaving like two separate waveguide modes"),
    { placeholder: "title" });
  lineChart(s, { x: 0.45, y: 1.7, w: 7.0, h: 4.6, title: "Mode expansion: lowest unconverted power, no width error (dB)",
    series: [ser("TE₀→TE₁", D.expansion_floor_dB["TE0-TE1"]), ser("TE₀→TE₂", D.expansion_floor_dB["TE0-TE2"])],
    colors: [TE1, TE2], yMin: -32, yMax: -6, yStep: 4, legend: true,
    ref: { name: "−15 dB criterion", value: -15 }, objectName: "floor chart" });
  const rows = [
    [{ text: "Access", options: { bold: true } }, { text: "Field overlap of the two waveguide modes", options: { bold: true } },
      { text: "90° bend, 5 µm radius", options: { bold: true } }],
    ["480 nm", D["overlap_TE0-TE1"]["480"].toFixed(2), "< 0.001 dB"],
    ["320 nm", D["overlap_TE0-TE1"]["320"].toFixed(2), "0.001 dB"],
    ["280 nm", D["overlap_TE0-TE1"]["280"].toFixed(2), `${D.bend_280["5000"].toFixed(2)} dB`],
  ];
  s.addTable(rows, { x: 7.85, y: 1.95, w: 4.88, colW: [0.95, 2.18, 1.75], fontFace: "Calibri", fontSize: 14,
    color: INK, border: { type: "solid", pt: 0.75, color: "D9D5E2" }, rowH: 0.42, valign: "middle",
    objectName: "overlap table" });
  text(s, [{ text: "The expansion launches the access mode into the coupler section and keeps all ten solved modes, with " +
    "abrupt junctions. Real S-bends lie between that and a gradual entry, which only a propagation simulation " +
    "with the bends can settle.", options: {} }],
  { x: 7.85, y: 4.3, w: 4.88, h: 2.2, fontSize: 15, objectName: "floor notes" });
  s.addNotes(
    "There is a catch. The two-mode coupled-mode theory assumes the two waveguide modes are independent and " +
    "keep their shape. " +
    "As the access narrows they overlap more and more, the field overlap goes from 0.06 to 0.34. So I ran a " +
    "check that does not use the two-mode formula: a mode expansion with all ten modes of the coupler section. " +
    "At 480 nm it agrees with the formula. But at 320 nm it already leaves minus 15 dB unconverted with no " +
    "error at all, and minus 10 dB at 280. Part of that comes from the abrupt junctions in the expansion, " +
    "so the real number depends on the S-bends. And at 280 nm the bends themselves start to lose light.");

  // ------------------------------------------------------------ 10. closing
  s = pres.addSlide({ masterName: "Closing dark" });
  s.addText(sub("An access waveguide of 320 to 360 nm gives the best balance"), { placeholder: "title" });
  s.addText([
    { text: nb(`The tolerance at 1550 nm grows ${(t1[i(320)] / t1[i(480)]).toFixed(1)} to ` +
      `${(t2[i(320)] / t2[i(480)]).toFixed(1)}-fold from 480 to 320 nm, because the coupling outgrows the ` +
      "sensitivity mismatch."), options: { breakLine: true } },
    { text: nb("Narrower than that, the two-mode picture and the bends start to fail."),
      options: { breakLine: true } },
    { text: "Place the bus where the supermodes mix evenly, not at the splitting minimum.", options: { breakLine: true } },
    ...sub("Still open: a propagation simulation with the S-bends, and a broadband TE2 coupler.",
      { color: AMBER }),
  ], { placeholder: "body", paraSpaceAfter: 14 });
  names.forEach(([n, label], j) => {
    s.addImage({ path: A(`te2_480_${n}.png`), x: 7.93, y: j * 1.875, w: 5.403, h: 1.875,
      sizing: { type: "cover", w: 5.403, h: 1.875 }, objectName: `closing field ${n}`,
      altText: `|Ex| of the ${label}, 480 nm TE0 to TE2 coupler` });
  });
  s.addNotes(
    "To sum up. Making the access waveguide narrower does improve the fabrication tolerance, by about a " +
    "factor 2.6 to 2.7 from 480 to 320 nm, because the coupling grows faster than the sensitivity mismatch. " +
    "Narrower than that, the coupler stops being a clean two-mode device and the bends start to lose " +
    "light, so I would choose 320 to 360 nm. And the bus should be placed where the supermodes are an even " +
    "mixture. What is still open is a full propagation simulation with the S-bends, a broadband design " +
    "for the TE0 to TE2 stage, and the crosstalk of a complete multiplexer. Thank you.");

  await pres.writeFile({ fileName: OUT });
  const JSZip = require("jszip");
  const zip = await JSZip.loadAsync(fs.readFileSync(OUT));
  for (const f of Object.keys(zip.files).filter((n) => /^ppt\/slides\/slide\d+\.xml$/.test(n))) {
    const xml = await zip.file(f).async("string");
    zip.file(f, xml.replace(/baseline="-40000"/g, 'baseline="-25000"'));
  }
  fs.writeFileSync(OUT, await zip.generateAsync({ type: "nodebuffer", compression: "DEFLATE" }));
  if (process.env.APPLY_THEME) {
    const { applyTheme } = require(process.env.APPLY_THEME);
    await applyTheme(OUT, THEME);
  } else {
    console.warn("APPLY_THEME not set: theme colours not written (PowerPoint shows its stock palette)");
  }
  console.log("wrote", OUT);
}

main().catch((e) => { console.error(e); process.exit(1); });
