---
name: code-physical-flowchart
description: "Create a physics-first flowchart in draw.io (.drawio) plus a module-detail table for a code module, algorithm pipeline, or embedded signal-processing flow. Use when the user asks to draw or summarize a code flow as a flowchart, or mentions 物理流程图, 代码流程图, 模块流程图, 梳理物理量流程, 画流程图, 核心代码位置, 物理量解释, draw.io, .drawio, 版本对比流程图, 蓝框黄框, or wants thresholds translated into physical units and time. Outputs an editable draw.io XML flowchart (with SVG/PNG export) and a three-column module-detail Markdown table linking each physical module to exact file:line code anchors. Do not use for taxonomy mind maps, raw function call graphs, or code edits."
metadata:
  short-description: "Physics-first draw.io flowcharts with module code anchors"
---

# Code Physical Flowchart

## Contents

- [Purpose](#purpose)
- [Default Output Contract](#default-output-contract)
- [Workflow](#workflow)
- [Draw.io Format and Rendering](#drawio-format-and-rendering)
- [Diagram Rules](#diagram-rules)
- [Color Semantics and Version Diff](#color-semantics-and-version-diff)
- [Module Detail Table Rules](#module-detail-table-rules)
- [Parameter Translation](#parameter-translation)
- [Code Anchors and Baseline](#code-anchors-and-baseline)
- [Presentation and Interaction](#presentation-and-interaction)
- [Validation](#validation)
- [Completion Response](#completion-response)
- [Bundled Resources](#bundled-resources)

## Purpose

Turn one code module, subsystem, or algorithm pipeline into a **physics-first** draw.io pair:

1. An editable draw.io flowchart (`.drawio` plain XML) showing the physical mainline, decision gates, degradation paths, and feedback/rebuild loops.
2. A companion module-detail table (`_模块详情.md`) explaining each module's physical quantity/criterion with exact `file:line` code anchors.

The diagram answers **what happens physically, in what order, under what condition**; the table carries quantities, thresholds, formulas, and code evidence.

## Default Output Contract

Save under the project's documentation directory (for example `D:\Doc\<project>\YYMMDD_<topic>_流程图.drawio`); never write documentation into a core code repository unless explicitly asked.

```text
<stem>_流程图.drawio       ← editable draw.io XML (single diagram page, source of truth)
<stem>_流程图.svg          ← exported review/share image (preferred; PNG optional)
<stem>_模块详情.md         ← companion module-detail table (three columns)
```

`<stem>_模块详情.md` means replacing a trailing `_流程图` in the drawio stem with `_模块详情` (or appending it when no suffix). Companion structure:

```markdown
# <主题>模块详情

> 流程图：`<..._流程图.drawio>`；代码基线：`<repo>` @ `<commit>`；对比基线：`<baseline-commit>`（仅版本对比）

## 模块详情

| 模块 | 物理量 / 判据 | 核心代码位置 |
| --- | --- | --- |
| ① <物理模块> | <物理量、单位、判据及时间/物理含义> | `<path>:<start>-<end>` |
```

Keep numbered nodes (`①②③…`) aligned one-to-one with table rows. Do not fall back to Mermaid/Markdown flowcharts unless the user explicitly asks for Mermaid.

## Workflow

1. **Scope and baseline.** Identify repo root, entry point, input/output physical quantities or usable state; record `git -C <repo> rev-parse --short HEAD`; for a version-diff flowchart also record the baseline commit and which color means which version.
2. **Trace real data flow from current source.** Follow the physical signal/state flow, not the call tree; use cengine (`explore_flow`, `trace_callees`, `read_definition`) or precise grep/read. Old documents are hypotheses only — if they conflict with code, follow code and report the discrepancy.
3. **Collapse wrappers into physical modules.** Drop interrupt routing, getters, logging, copies, buffer plumbing unless they change the physical quantity; merge functions doing one physical transformation. Aim for **5–9 numbered main modules**; include only behavior-changing gates, timeout degradation, saturation fallback, and rebuild/reset loops.
4. **Build the `.drawio` flowchart.** Give each numbered node a short two-line label: module name + key physical quantity/criterion. Use rhombus for judgments, solid edges for the main path, `dashed=1` for exceptions/degradation/rebuild. Keep function names, paths, variables, detailed thresholds, formulas, and code locations out of node labels (move to the table).
5. **Write the companion table.** Exactly three columns `模块 | 物理量 / 判据 | 核心代码位置`; state physical meaning first, then criterion/consequence, then repo-relative anchors. Translate code constants into physical quantities, units, or durations.
6. **Verify and export.** Run `python "<skill-root>/scripts/check_anchors.py" "<flowchart.drawio>" --repo-root "<repo>" --export "<flowchart.svg>"` (`--details` if the companion name differs). Export via `python "<skill-root>/scripts/export_drawio.py" "<flowchart.drawio>" --format svg` or draw.io CLI `-x -f svg -s 1 -o out.svg in.drawio`. Inspect the exported SVG/PNG: no overlapping boxes, clipped labels, or ambiguous crossings. Check cited ranges against current source.
7. **Deliver.** Report `.drawio`, `.svg`/`.png`, and `_模块详情.md` paths; a one-paragraph physical flow summary; validation result; unresolved discrepancies.

## Draw.io Format and Rendering

`.drawio` is plain UTF-8 XML, editable by script and in draw.io desktop:

```xml
<mxfile host="app.diagrams.net" type="device" compressed="false">
  <diagram id="page-1" name="流程图">
    <mxGraphModel dx="1200" dy="800" grid="1" gridSize="10" pageWidth="1200" pageHeight="800" background="#ffffff">
      <root>
        <mxCell id="0"/><mxCell id="1" parent="0"/>
        <mxCell id="m1" value="① 物理模块&lt;br&gt;关键物理量" style="..." vertex="1" parent="1">
          <mxGeometry x="80" y="140" width="240" height="64" as="geometry"/>
        </mxCell>
        <mxCell id="e1" value="条件" style="..." edge="1" parent="1" source="m1" target="m2">
          <mxGeometry relative="1" as="geometry"/>
        </mxCell>
      </root>
    </mxGraphModel>
  </diagram>
</mxfile>
```

- Use `html=1;whiteSpace=wrap;`, `<br>` for line breaks, and XML-escape `&`, `<`, `>` in attributes.
- Styles:
  - process: `rounded=1;arcSize=8;whiteSpace=wrap;html=1;fillColor=#dae8fc;strokeColor=#6c8ebf;strokeWidth=1.5;fontFamily=Microsoft YaHei;fontSize=12;fontColor=#222222;`
  - decision: `rhombus;whiteSpace=wrap;html=1;fillColor=#dae8fc;strokeColor=#6c8ebf;strokeWidth=1.5;fontFamily=Microsoft YaHei;fontSize=11;fontColor=#222222;`
  - edge: `edgeStyle=orthogonalEdgeStyle;rounded=1;orthogonalLoop=1;jettySize=auto;html=1;strokeWidth=1.5;strokeColor=#4d4d4d;labelBackgroundColor=#ffffff;fontFamily=Microsoft YaHei;fontSize=11;fontColor=#555555;endArrow=block;endFill=1;`
  - add `dashed=1` for exception/degradation/rebuild; use `exitX/exitY/entryX/entryY` (0–1 fractions) and `<Array as="points">` waypoints for deterministic routing.
- Lay out top-down in bands; use explicit coordinates and side corridors for loops/rebuild arrows (typical DAG auto-layout cannot place cycles). Use neutral containers (`fillColor=#fbfbfb;strokeColor=#9a9a9a;`) for layer framing.
- Use `Microsoft YaHei` for Chinese. Keep text readable at fit-page zoom.
- Export with draw.io desktop CLI (`C:\Program Files\draw.io\draw.io.exe` on Windows, `/Applications/draw.io.app/Contents/MacOS/draw.io` on macOS, `drawio` on Linux); `scripts/export_drawio.py` locates it and checks output existence.

## Diagram Rules

- Use a flowchart for any process with order, gates, branches, timeout fallback, or loops; do not use radial mind maps for sequential flows.
- Keep only the physical mainline and behavior-changing branches.
- Numbered node labels are physical actions/modules (`采集加速度`, `低通滤波`, `平稳判据`, `对齐确认`), never function names, file paths, or variable names. Physical symbols such as `γ` or `λ` are allowed when defined in the table.
- Number nodes ①②③… and keep the same order/numbering in the companion table.
- Keep node text short (module name + one key physical quantity/criterion). Detailed thresholds, formulas, constants, and code locations go in the table.
- Rhombus for judgments; solid arrows for main path; `dashed=1` for exceptions, degradation, timeout, or rebuild; label edge conditions concisely.
- Never put a physical transformation and its judgment gate in the same rhombus: draw the processing step as a process box, then a separate rhombus for the criterion/decision (for example, "低通投影重力提取" box followed by "初始化门限判定" diamond).
- Every numbered node must be connected and appear in the table; avoid orphan nodes.

## Color Semantics and Version Diff

| Role | Fill | Stroke | Meaning |
| --- | --- | --- | --- |
| Blue | `#dae8fc` | `#6c8ebf` | Default physical module; in version-diff charts, **unchanged** baseline logic |
| Yellow | `#ffe599` | `#d6b656` | In version-diff charts, **modified/new** logic; use selectively |
| Gray dashed | `#eeeeee` | `#666666` | Existing baseline logic that previously was **outside this flow** and is newly wired into it by the current version (entry/trigger/context; `dashed=1`) |
| Neutral container | `#fbfbfb` | `#9a9a9a` | Layer/band framing only |
| Edge | — | `#4d4d4d` | Main path solid; exceptions/rebuild dashed |

- Single-version chart: use blue for normal process/decision nodes; do not use yellow or gray dashed unless highlighting.
- Version-diff chart (current vs official/baseline): unchanged = blue, modified/new = yellow; most nodes stay blue when most logic is unchanged. Color whole nodes with one role; split a mixed module instead of partially coloring.
- If a module existed in the baseline but the baseline flow never used it (for example a mode-chain event that now triggers initialization), do **not** draw it as plain blue: use gray dashed and label it in the legend as "原有逻辑，首次接入本流程".
- Whenever yellow or gray dashed appears, add a visible legend near the title with swatches and wording plus compared commits/versions (for example `蓝框：正式版本原有逻辑（未改动）；黄框：当前版本修改 / 新增；灰虚框：原有逻辑，此前不在本流程（新接入）`).
- Shape (box vs rhombus) and line style (solid vs dashed) must carry the logic independently of color.

## Module Detail Table Rules

The table is the evidence layer. Each row answers:

1. **What physical quantity/effect?** Quantity, unit, coordinate frame, purpose.
2. **Under what physical condition proceed/stop/degrade?** Translate thresholds into physical units/time; state failure consequence.
3. **Where is the core code?** Repo-relative `path:start-end` ranges and symbol names where useful.

Prefer physical statements: `三轴方差和 ≤0.5 (m/s²)² 且 ‖mean‖ 与 g 偏差 ≤3 m/s²，≥1000 点（1 kHz 下约 1 s）；15 s 超时降级`; avoid `INIT_ACC_MIN_SAMPLES=1000, INIT_ACC_TIMEOUT_SAMPLES=15000, var<=0.5`. Keep code identifiers out of the physical column except to connect to anchors.

## Parameter Translation

Ask what each number means physically and in human units:

| Code-side form | Physical-first form |
| --- | --- |
| `MIN_SAMPLES = 1000` at 1 kHz | `≥1000 点（1 kHz 下约 1 s）` |
| `TIMEOUT_SAMPLES = 15000` at 1 kHz | `约 15 s 超时降级` |
| `LPF_FC = 0.5 Hz`, `FS = 1 kHz` | `0.5 Hz 一阶低通（压掉步行/高频振动，保留慢变重力）` |
| variance threshold in `(m/s²)²` | `三轴方差和 ≤0.5 (m/s²)²（波动能量足够小）` |
| norm deviation threshold `3.0` | `模长与 g 偏差 ≤3 m/s²` |
| angle `D2R(5°f)` + hold `0.1f` | `残差 <5° 并保持 0.1 s` |
| gyro limit `MAX_GYRO` | `陀螺 ±2000 dps 饱和（超量程）` |
| EWMA `alpha = 0.02` at 1 kHz | `EWMA α=0.02（约 50 ms 时间常数）` |
| `tau = 0.72 s` first-order LPF at 200 Hz | `0.72 s 一阶低通（约 0.22 Hz 截止，5 ms 包间隔时 α ≈ 0.0069）` |

If a raw constant has no simple physical equivalent, state the physical gate/state it controls instead.

## Code Anchors and Baseline

- Repo-relative `path:start-end`; multiple ranges per cell separated by `；` or `;`; shorthand `:532-575` inherits the previous path in the same cell.
- Cite ranges covering the complete physical action/decision, not just the declaration line; add symbol name when it helps (`（\`gmb_acc_data_init\`）`).
- Record baseline commit(s) in the companion header; line numbers drift — current source is truth; re-verify before delivery.

## Presentation and Interaction

- Open `.drawio` in draw.io desktop for adjustment; share exported `.svg` for review.
- Default top-down layout; group layers with containers without covering edges/titles.
- Do not use Mermaid/Markdown flowcharts or Markmap for this workflow; `.drawio` is the source of truth.
- Interactive click-to-panel needs are a separate self-contained HTML task; do not mix into `.drawio`.

## Validation

- [ ] Valid `.drawio` XML with one diagram page; connected numbered nodes; no dangling edge endpoints.
- [ ] 5–9 numbered main modules, consecutive ①②③…, one-to-one with companion table rows.
- [ ] Node labels physics-first: no function names/paths/variables; decisions are rhombus; exception/degradation/rebuild edges dashed.
- [ ] Palette respected; when yellow appears, legend explains blue/yellow and compared commits are recorded.
- [ ] Every table row states physical quantity/effect, criterion with physical units/time, and at least one code anchor; raw constants translated.
- [ ] `python "<skill-root>/scripts/check_anchors.py" "<flowchart.drawio>" --repo-root "<repo>" --export "<flowchart.svg>"` passes.
- [ ] Exported SVG/PNG inspected for overlaps, clipping, readable routing; baseline commit(s) recorded; stale claims re-checked.

## Completion Response

Reply concisely with: (1) saved paths (`.drawio`, `.svg`, `_模块详情.md`); (2) physical mainline in one or two sentences; (3) validation result (checker + manual anchor range + visual export check); (4) any old-document/current-source discrepancy or open question.

## Bundled Resources

- [references/writing-guide.md](references/writing-guide.md) — draw.io writing/layout/color rules and physical translation examples.
- [references/example.drawio](references/example.drawio) + [references/example.md](references/example.md) — worked attitude-initialization example and table.
- [assets/template.drawio](assets/template.drawio) — copyable draw.io template.
- [assets/template.md](assets/template.md) — copyable companion module-detail table template.
- [scripts/check_anchors.py](scripts/check_anchors.py) — validates `.drawio` structure/colors/numbering, companion table, and `path:start-end` anchors.
- [scripts/export_drawio.py](scripts/export_drawio.py) — finds draw.io desktop CLI and exports SVG/PNG/PDF.
