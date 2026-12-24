---
name: standard-plotting
description: Default skill for all charts and figures unless the user explicitly requests another visual system. Creates stable Matplotlib layouts with fixed width, external legends, no titles, Chinese/English publication fonts, and SVG/PNG output; an optional interactive Scilab `.scg` sidecar is disabled by default and, when explicitly enabled (`scilab=True` or `STANDARD_PLOTTING_SCILAB=1`), writes only `.scg` by default without re-rendering PNG/SVG in Scilab.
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
   label width and writes one SVG plus one PNG. The Scilab sidecar is **off by
   default**: it is generated only when explicitly enabled with
   `save_figure(..., scilab=True)` or `STANDARD_PLOTTING_SCILAB=1` (requires
   Scilab 2024.1.0 or 2027.0.0, `WScilex-cli.exe`; see spec §2/§7). When
   enabled, it writes only the interactive `<base>.scg` by default (Scilab is not
   used to re-render PNG/SVG; Matplotlib already provides them), and the Scilab
   figure window uses `visible='on'` (only the Windows console is hidden); do
   not create a separate popup from your plotting script. Scilab-rendered
   `<base>.scilab.svg` / `<base>.scilab.png` are optional via
   `export_scilab_figure(..., render_images=True)`. Its return value stays
   `[PNG, SVG]`; use `scilab_figure.scilab_output_paths(output_base)` for the
   sidecar paths.
7. Verify before reporting success (spec §8). Run
   `scripts/check_ylabel_alignment.py` after changing `figure_core.py`, and run
   your own script with `-W error::UserWarning`: a missing-glyph or
   font-fallback warning is a failure, not a cosmetic note.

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
- **Color/line-style dual encoding.** Color encodes the scheme/entity (同一方案
  在所有类别、所有图中使用同一颜色), and line style encodes the data category
  (观测实线、融合/估计虚线、增益/权重点划线、误差/差值点线). Use
  `scheme_color()`, `category_linestyle()`, `series_style()` and
  `legend_handle()` from `figure_core.py`; never assign colors by category or
  line styles by scheme. A curve shared by all schemes uses `scheme=None`
  (neutral gray) with its category line style. See spec §4.1.

## Invariants

These never drift, and the detailed form of each lives in
[references/figure-spec.md](references/figure-spec.md):

- Width stays 140 mm; nothing may tighten the bounding box.
- One figure answers one visual question.
- Panels carry only an `(a)`, `(b)`, `(c)` letter; no figure or panel titles.
- Every y-axis label states its unit.
- Legends sit outside the axes, above the plot, in Chinese by default.
- Typography follows spec §4: SimSun for Chinese, Times New Roman for Latin.
- Series styling follows spec §4.1: color by scheme, line style by category
  (never the reverse).
- Output is one SVG plus one PNG per figure; the optional interactive Scilab
  `.scg` sidecar is written by the same `save_figure` call only when explicitly
  enabled (`scilab=True` or `STANDARD_PLOTTING_SCILAB=1`). Scilab re-rendered
  `.scilab.svg` / `.scilab.png` are off by default and only written with
  `render_images=True`.

## Resources

- [references/figure-spec.md](references/figure-spec.md): the numeric contract for
  size, layout, legend, fonts, labels, output, and validation.
- [references/domain-data-prep.md](references/domain-data-prep.md): how project
  data such as NavPlot output must be converted before plotting.
- `scripts/figure_core.py`: the only implementation of style, layout, legends,
  margin fitting, and export, including the §4.1 scheme-color / category-line-style
  registry (`SCHEME_COLORS`, `CATEGORY_LINESTYLES`, `scheme_color`,
  `category_linestyle`, `series_style`, `legend_handle`).
- `scripts/scilab_translate.py` / `scripts/scilab_figure.py`: translate the
  finished Matplotlib layout into a Scilab figure (2024.1.0 / 2027.0.0) and export the
  interactive `.scg` sidecar when explicitly enabled (`.scilab.svg`/`.scilab.png`
  only with `render_images=True`). Scilab output is **off by default**; `save_figure(..., scilab=True)`
  or `STANDARD_PLOTTING_SCILAB=1` enables it, `scilab=False` or `=0` disables it.
  Environment: `SCILAB_BIN` (or `SCILAB_EXE` / `STANDARD_PLOTTING_SCILAB_BIN`)
  overrides the executable. Enabled Scilab figures use `visible='on'` (only the
  Windows console is hidden).
- `scripts/plotting_template.py`: runnable template covering both legend modes.
- `scripts/check_ylabel_alignment.py`: regression check for output width,
  y-label geometry and units, panel letters, legend clearance, margins, and
  missing-glyph warnings across three layouts.
