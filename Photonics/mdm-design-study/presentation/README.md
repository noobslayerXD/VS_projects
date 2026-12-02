# Presentation (10 minutes)

`presentation.pptx`: the oral-exam talk on the design study, 10 slides, about one minute
each. Every slide has speaker notes with what to say. Every number and chart comes from
the EMode results in `../../adc-emode-study/results_emode/results.json`, and the mode
pictures are the saved EMode fields, drawn on EMode's own colour scale.

| Slide | Message |
| --- | --- |
| 1 | Title: how narrow should the access waveguide be? |
| 2 | The device, the width error and the −15 dB criterion |
| 3 | Narrow access: stronger coupling, more sensitive index; the hypothesis |
| 4 | Method: phase matching read off the mode fields |
| 5 | Coupling grows 6.4-fold, sensitivity mismatch 2.3-fold |
| 6 | Tolerance at 1550 nm |
| 7 | The splitting minimum is not phase matching |
| 8 | C-band, one-waveguide and thickness errors |
| 9 | Where the two-mode picture fails, and bend loss |
| 10 | Conclusion |

The charts are native PowerPoint charts, so their data can be edited in PowerPoint.

## Rebuilding it

```
python make_assets.py      # mode pictures and assets/data.json from the EMode results
node build_deck.js         # presentation.pptx (npm install pptxgenjs playwright)
```

`build_deck.js` writes the theme colours and fonts into the deck if the environment
variable `APPLY_THEME` points to a theme script (the one used here comes with Claude's
pptx skill); without it PowerPoint shows its stock colours for the theme slots.
