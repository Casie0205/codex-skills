---
name: chcnav-slidev-report
description: Create or edit CHCNAV internal presentations as Slidev Markdown using the packaged CHCNAV internal-report template. Use for Slidev reports, technical reviews, and internal briefings. Do not use for PowerPoint-native editing or when the user explicitly requires PPTX, PDF, or HTML deliverables.
metadata:
  short-description: Create CHCNAV Slidev reports in Markdown
---

# CHCNAV Slidev Report

## Contents

- [Default Output Contract](#default-output-contract)
- [New Deck](#new-deck)
- [Authoring](#authoring)
- [Pointer Navigation](#pointer-navigation)
- [Copy Pass](#copy-pass)
- [Theme Changes](#theme-changes)
- [Validation](#validation)

Create and maintain CHCNAV internal presentations as Slidev Markdown.

## Default Output Contract

Unless the user explicitly requests another format:

- Produce or edit `slides.md`.
- Copy the packaged `theme/` directory beside it when starting a new deck.
- Keep referenced figures under the deck's `assets/` directory.
- Do not run `slidev export`, `slidev build`, or any command that writes PPTX, PDF, HTML, PNG, or another deliverable format.
- Do not add npm scripts whose purpose is exporting those formats.
- Validate by inspecting the Markdown and, when useful, starting the Slidev preview server. Do not leave the server running.

Markdown is the deliverable. Exported formats require an explicit user request.

## New Deck

Create a new deck with:

```powershell
powershell -ExecutionPolicy Bypass -File scripts\scaffold_report.ps1 `
  -Destination D:\DOC\Project\26123112_report-name
```

The script copies:

```text
slides.md
theme/
assets/
global-bottom.vue
```

If either `slides.md` or `theme/` already exists, the script refuses to modify the destination. Back up or move the existing deck before scaffolding again.

## Authoring

Start from `assets/slides-template.md`. It contains the approved page patterns:

- cover
- report overview
- contents
- section divider
- default content
- two-column content
- figure-led content
- formula content
- table content
- global error evaluation with paired consistency and RMS tables
- literature research map with timeline and four research clusters
- evidence grading
- closing

Replace the sample copy and placeholder figures with user-provided facts. Keep every number, unit, status, and caveat from the source material.

Prefer native Markdown tables and KaTeX formulas. Use the theme classes already present in the template instead of inline positioning.

Prefer SVG for plots and diagrams. Use PNG only when the source is raster or no SVG exists. Figures should consume the maximum available safe area after their captions. Do not impose arbitrary `max-height` values; move prose or formulas aside before shrinking a figure.

Break long formulas into multiple `aligned` rows before reducing their size. Keep equations outside raw HTML wrappers so Slidev parses KaTeX correctly.

Use `.literature-map` for the literature timeline and four-cluster research map. Keep citation numbers stable and mirror every cited work in the appendix.

Keep body copy at the theme's default `18 pt` size and `1.5` line-height. Dense tables, captions, paths, and footnotes may stay smaller. If a page overflows, cut text or split the page instead of shrinking the body type.

Keep every numeric value and its unit on one line. Use `&nbsp;`, such as `47.33&nbsp;s`, or wrap the full value in `<span class="nowrap">47.33 s</span>`. Never allow a line break between the number and unit.

Keep every bullet and numbered list left aligned. Do not center list text or use centered lists as a layout device.

On global error evaluation pages, highlight the value closest to `1` in each ANEES/NRC column and the minimum value in each RMS column. Never highlight an entire row or column unless every cell independently satisfies that column's rule.

## Pointer Navigation

Keep the copied root `global-bottom.vue` in every new deck. It supplements
Slidev's built-in keyboard and touch navigation:

- wheel down goes to the next slide and wheel up goes to the previous slide;
- clicking the right half goes forward and clicking the left half goes back;
- buttons, tabs, links, form controls, editable content, and scrollable regions
  keep their native behavior;
- wheel navigation is locked for `450 ms` to prevent trackpad over-jumping;
- print mode, drawing mode, modifier-click, and horizontal wheel gestures are ignored.

Do not duplicate this listener inside individual slides or interactive components.
If a custom control must opt out explicitly, add `data-no-slide-navigation`.

## Copy Pass

Run a separate copy pass before validation. Apply `$humanizer:humanizer` to titles, subtitles, body copy, captions, and closing text. Keep every supported fact, number, unit, condition, path, and citation.

For content slides, turn each `subtitle` into a direct conclusion supported by that page. Name the result, comparison, or decision the audience should take away. Cover, contents, and section-divider pages may use their natural purpose instead.

Put limitations and unresolved evidence in the page body. A subtitle such as "仍需进一步验证" or "结论不能外推" does not give the audience a result. Weak subtitle:

```yaml
subtitle: 仍需进一步验证
```

Rewrite it with the page's actual finding:

```yaml
subtitle: 三路位置 ANEES 为 1.0876 至 1.0951
```

Move the single-realization caveat to a body note or evidence page.

## Theme Changes

Read [references/design-contract.md](references/design-contract.md) before changing:

- canvas size
- title or subtitle coordinates
- fonts or colors
- background assets
- page layout geometry

Do not modify individual slides with ad hoc pixel offsets when the change belongs in the theme.

## Validation

1. Complete the copy pass and check every content-slide subtitle against its page evidence.
2. Run the Markdown audit when editing long supporting Markdown:

```powershell
python "$HOME\.codex\skills\structured-md-docs\scripts\audit_markdown.py" <file>
```

3. Check that every referenced image exists.
4. Start the Slidev preview only when visual inspection is needed.
5. Verify left/right click and wheel-up/wheel-down navigation.
6. Verify interactive tabs still switch content without changing slides.
7. Confirm the final deck remains Markdown-first and no export files were created.
