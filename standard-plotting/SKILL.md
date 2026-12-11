---
name: standard-plotting
description: Default skill for all charts and figures unless the user explicitly requests another visual system. Creates stable Matplotlib layouts with fixed width, external legends, no titles, Chinese/English publication fonts, and SVG/PNG output.
---

# Standard Plotting

## Contents

- [Scope](#scope)
- [Workflow](#workflow)
- [Decisions you must make](#decisions-you-must-make)
- [Invariants](#invariants)
- [Resources](#resources)

## Scope

Use this skill for every chart or figure request: time series, diagnostics,
comparison plots, multi-panel report figures, and presentation-ready plots.
Switch to another visual system only when the user explicitly asks for it. The
layout, legend, typography, and export rules apply unchanged across report,
paper, analysis, and presentation contexts.

Do not create a figure for a few counts or a single scalar. Use prose or a table
unless the visual reveals a trend, distribution, relationship, or another
non-obvious pattern. One figure answers one visual question; unrelated topics get
separate files.

## Workflow

1. Resolve the input data and confirm the plotted columns and units. Convert
   coordinates and units **before** plotting, in the skill that owns that data;
   this skill never keeps a second copy of a conversion.
2. Read [references/figure-spec.md](references/figure-spec.md). It is the only
   place where numeric limits live.
3. Call `create_figure(...)` from `scripts/figure_core.py`. It owns width,
   margins, panel spacing, and typography (it applies `configure_style()`
   internally). Do not re-implement layout or fonts locally.
4. Draw the data, then call `style_axis(...)` for every panel to apply ticks,
   grid, spines, labels, and the panel letter.
5. Attach exactly one legend mode (see below) through `add_shared_legend` or
   `add_subplot_legend`.
6. Call `save_figure(fig, output_base)`. It fits the left margin to the measured
   label width and writes one SVG plus one PNG.
7. Verify before reporting success (spec §9). A missing-glyph or font-fallback
   warning is a failure, not a cosmetic note.

Do not add a figure-level title. Put units in the axis labels; the file name
identifies the figure.

## Decisions you must make

- **Legend mode.** All panels share one legend → one legend above the whole
  figure. Panels need different legends → one legend above each panel. There is
  no third option.
- **Panel axis sharing.** `sharex=True` is the default; the x-axis label appears
  only on the bottom panel. Pass `sharex=False` when panels show different x
  quantities.
- **Panel dimensions.** Keep the default panel height and margins unless the user
  asks otherwise. They are already in inches; see spec §3.

## Invariants

These are the rules that must never drift. Numeric values live only in
[references/figure-spec.md](references/figure-spec.md).

- Width is fixed at 140 mm. Never use `tight_layout()` or
  `bbox_inches="tight"`.
- Panels stack vertically by default and each carries only an `(a)`, `(b)`, `(c)`
  label at its upper-left corner.
- No figure-level titles and no panel titles.
- Every y-axis label states its unit, for example `位置 (m)`.
- Legends stay outside the axes, are the topmost element, and are Chinese by
  default. Units, special symbols, and untranslated model or product names are
  the only Latin exceptions.
- Chinese uses SimSun; Latin text, numbers, and panel labels use Times New Roman.
- Output is one SVG and one PNG per figure at the fixed width.

## Resources

- [references/figure-spec.md](references/figure-spec.md): the numeric contract for
  size, layout, legend, fonts, labels, output, and validation.
- [references/domain-data-prep.md](references/domain-data-prep.md): how project
  data such as NavPlot output must be converted before plotting.
- `scripts/figure_core.py`: the only implementation of style, layout, legends,
  margin fitting, and export.
- `scripts/plotting_template.py`: runnable template covering both legend modes.
- `scripts/check_ylabel_alignment.py`: regression check for width, y-label
  centering, legend clearance, and excess whitespace. Run it after changing
  `figure_core.py`.
