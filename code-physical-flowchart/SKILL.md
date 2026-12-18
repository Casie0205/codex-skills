---
name: code-physical-flowchart
description: "Create a physics-first flowchart and module-detail table for a code module, algorithm pipeline, or embedded signal-processing flow. Use when the user asks to draw or summarize a code flow as a flowchart, or mentions 物理流程图, 代码流程图, 模块流程图, 梳理物理量流程, 画流程图, 核心代码位置, 物理量解释, Mermaid 流程图, or wants thresholds translated into physical units and time. Outputs a vertical Mermaid flowchart (flowchart TD) plus a three-column module-detail table linking each physical module to exact file:line code anchors. Do not use for taxonomy mind maps, raw function call graphs, or code edits."
metadata:
  short-description: "Physics-first Mermaid flowcharts with module code anchors"
---

# Code Physical Flowchart

## Contents

- [Purpose](#purpose)
- [Default Output Contract](#default-output-contract)
- [Workflow](#workflow)
- [Diagram Rules](#diagram-rules)
- [Module Detail Table Rules](#module-detail-table-rules)
- [Parameter Translation](#parameter-translation)
- [Code Anchors and Baseline](#code-anchors-and-baseline)
- [Presentation and Interaction](#presentation-and-interaction)
- [Validation](#validation)
- [Completion Response](#completion-response)
- [Bundled Resources](#bundled-resources)

## Purpose

Turn one code module, subsystem, or algorithm pipeline into a **physics-first** Markdown document:

1. A vertical Mermaid flowchart (`flowchart TD`) showing the physical mainline, decision gates, degradation paths, and feedback/rebuild loops.
2. A compact module-detail table below the chart that explains each module's physical quantity/criterion and gives exact `file:line` code anchors.

The reader should understand **what happens physically, in what order, and under what condition** at a glance, then use the table for quantities and code evidence.

## Default Output Contract

Write one Markdown file with this structure:

````markdown
# <主题>流程

> 在 VS Code 中用 Markdown 预览打开（`Ctrl+Shift+V`），Mermaid 流程图会直接渲染。
> 基线：`<repo>` @ `<short-or-full-commit>`

```mermaid
flowchart TD
    A["① <物理模块><br/><关键物理量>"] --> B{"② <判据><br/><物理阈值>"}
    B -->|达标| C["③ <下一模块>"]
    B -->|未达标/继续| A
```

## 模块详情

| 模块 | 物理量 / 判据 | 核心代码位置 |
| --- | --- | --- |
| ① <物理模块> | <物理量、单位、判据及时间/物理含义> | `<path>:<start>-<end>` |
````

Keep node numbers (①②③…) aligned one-to-one with the table rows. Save under the project's documentation directory when the project defines one (for example `D:\Doc\<project>\YYMMDD_<topic>_流程图.md`); do not write documentation into a core code repository unless the user explicitly asks.

## Workflow

1. **Establish scope and baseline.**
   Identify the repository root, the module/entry point, the input physical quantity (source/sensor state), and the output physical quantity or usable state. Record the current commit with `git -C <repo> rev-parse --short HEAD` and put it in the document header.

2. **Trace the real data flow from current source.**
   Follow the physical signal/state flow from entry to output, not the call tree. Use cengine code-exploration tools when available (`explore_flow`, `trace_callees`, `read_definition`) or precise grep/read calls. Existing documents are hypotheses only: verify them against the current code; if a document conflicts with code, follow the code and mention the discrepancy in the completion response.

3. **Collapse wrappers into physical modules.**
   Drop interrupt routing, instance getters, logging, data copies, helper wrappers, and buffer plumbing unless they change the physical quantity. Merge functions that implement one physical transformation into one node. Split a stage only when the physical quantity, coordinate frame, unit, domain, or decision outcome changes.
   Aim for **5–9 main modules**. Include branches that change the physical behavior: pass/fail gates, timeout degradation, saturation fallback, and rebuild/reset loops.

4. **Draw the vertical flowchart.**
   Use `flowchart TD`. Give each node two short lines where useful: module name on line 1 and core physical quantity/parameter on line 2. Use diamonds `{}` for judgments, solid arrows for the main path, and dotted arrows for exceptions, degradation, or rebuild. Keep node labels short; move details to the table. Escape `<` and `>` inside Mermaid labels as `&lt;` and `&gt;`.

5. **Write the module-detail table.**
   Use exactly three columns: `模块 | 物理量 / 判据 | 核心代码位置`. For each row, put the physical meaning first, then the threshold/criterion, and finally the repo-relative code ranges. Translate every code parameter into its physical quantity, unit, or duration (see [Parameter Translation](#parameter-translation)).

6. **Verify code anchors and claims.**
   Run the bundled anchor checker against the repository:

   ```bash
   python "<skill-root>/scripts/check_anchors.py" "<output.md>" --repo-root "<repo>"
   ```

   Then inspect the cited ranges to confirm each range covers the intended logic and that constants, signs, units, and thresholds match the current source. Re-check every claim that came from old documentation.

7. **Deliver the document.**
   Report the output path, a one-paragraph flow summary, validation result, and any unresolved discrepancy or open question.

## Diagram Rules

- Use a flowchart for any process with order, gates, branches, timeout fallback, or loops. Do not use a radial mind map for sequential flows; mind maps are for classification trees only.
- Keep only the physical mainline and behavior-changing branches in the diagram.
- Node labels are physical actions or physical modules (`采集加速度`, `低通滤波`, `平稳判据`, `对齐确认`), never function names, file paths, or variable names.
- Number nodes ①②③… and keep the same order and numbering in the table.
- Put thresholds, formulas, and code locations in the table, not in node text.
- When a branch loops back (for example "未收敛，继续采样" or "超时重建"), make the arrow direction explicit and use a dotted edge when it is not the happy path.

## Module Detail Table Rules

The table is the evidence layer. Every row must let a reader answer three questions:

1. **What physical quantity/effect does this module handle?** State the quantity, unit, coordinate frame, and purpose.
2. **Under what physical condition does it proceed/stop/degrade?** Translate code thresholds into physical units and time; state the consequence of failure.
3. **Where is the core code?** Provide repo-relative `path:start-end` ranges and, where useful, the symbol name.

Prefer physical statements over code statements:

- Good: `三轴方差和 ≤0.5 (m/s²)² 且 ‖mean‖ 与 g 偏差 ≤3 m/s²，≥1000 点（1 kHz 下约 1 s）；15 s 超时降级`
- Bad: `INIT_ACC_MIN_SAMPLES=1000, INIT_ACC_TIMEOUT_SAMPLES=15000, var<=0.5`
- Good: `一阶 Butterworth 低通（fc=0.5 Hz，fs=1 kHz），滤掉步行/高频振动，保留慢变重力分量`
- Good: `叉积残差 <5° 并保持 0.1 s → ATTI_ALIGNED；陀螺 >±2000 dps 饱和 → MISALIGNED`
- Bad: `r < D2R(5.0f) && dt > 0.1f`

Keep code identifiers out of the physical column unless they are necessary to connect to the code anchor. Use consistent terminology across the chart and table.

## Parameter Translation

Before writing a number, ask: **what does this number mean physically, and how long/large is it in human units?** Common translations:

| Code-side form | Physical-first form |
| --- | --- |
| `MIN_SAMPLES = 1000` at 1 kHz | `≥1000 点（1 kHz 下约 1 s）` |
| `TIMEOUT_SAMPLES = 15000` at 1 kHz | `约 15 s 超时降级` |
| `LPF_FC = 0.5 Hz`, `FS = 1 kHz` | `0.5 Hz 一阶低通（压掉步行/高频振动，保留慢变重力）` |
| variance threshold in `(m/s²)²` | `三轴方差和 ≤0.5 (m/s²)²（波动能量足够小）` |
| norm deviation threshold `3.0` | `模长与 g 偏差 ≤3 m/s²` |
| angle `D2R(5°f)` + hold `0.1f` | `残差 <5° 并保持 0.1 s` |
| gyro limit `MAX_GYRO` | `陀螺 ±2000 dps 饱和（超量程）` |
| EWMA `alpha = 0.02` at 1 kHz | `EWMA α=0.02（约 50 ms 时间常数）` when the time scale helps |

If a raw code constant has no simple physical equivalent, state what physical gate or state it controls instead of copying the expression.

## Code Anchors and Baseline

- Use repository-relative paths and line ranges: `Driver/Driver_ICM42688.c:373-433`.
- Multiple ranges in one cell are separated by `；` or `;`; a shorthand continuation such as `:532-575` inherits the previous path in the same cell.
- Prefer ranges covering the complete physical action/decision, not just the function declaration line.
- Add a symbol name next to a range only when it helps the reader locate the code (e.g. `（\`gmb_acc_data_init\`）`).
- Record the code baseline commit in the document header. Line numbers drift; treat the symbol and current source as the truth and re-verify before delivery.

## Presentation and Interaction

- Render with VS Code's built-in Markdown preview (`Ctrl+Shift+V`); Mermaid diagram support is provided by modern VS Code / the Mermaid markdown extension.
- Use `flowchart TD` (top-down) by default: in a narrow preview pane, vertical layout keeps node text larger and easier to read.
- Do **not** use raw HTML `<details>/<summary>` for collapsible details in this workflow; the VS Code preview can expose the raw tags and break the page. Use a Markdown table instead — it is stable and scannable.
- Do not use Markmap or another radial mind map for this task. If the user explicitly asks for a mind map, use a different deliverable; this skill is specifically for flowcharts.
- If the user wants click-a-node-to-open-a-panel interaction, treat that as a separate self-contained HTML task; do not mix it into the Markdown flowchart default.

## Validation

Before finishing, verify:

- [ ] The document contains one `flowchart TD` Mermaid block and a `## 模块详情` table with columns `模块`, `物理量 / 判据`, `核心代码位置`.
- [ ] Main modules are 5–9 in practice (split/merge if far outside), numbered consistently between chart and table.
- [ ] Every flowchart node appears in the table and every table row maps to a node.
- [ ] Every table row states physical quantity/effect, condition/threshold with physical units or time, and at least one code anchor.
- [ ] Raw code constants in the physical column are translated into physical quantities/time where possible.
- [ ] Run `python "<skill-root>/scripts/check_anchors.py" "<output.md>" --repo-root "<repo>"` and resolve all failures.
- [ ] Spot-check each cited range against current source and verify the baseline commit is recorded.
- [ ] No raw HTML `<details>`/`<summary>` tags or stale-document claims remain unchecked.
- [ ] Save path follows the project's documentation location and naming convention.

## Completion Response

Reply concisely with:

1. the saved document path;
2. the physical mainline in one or two sentences;
3. validation result (checker output plus manual anchor check);
4. any disagreement between an old document and the current source, or any unresolved question.

## Bundled Resources

- [references/writing-guide.md](references/writing-guide.md) — detailed writing rules, pitfalls, and physical-parameter translation examples.
- [references/example.md](references/example.md) — complete worked example (attitude initialization pipeline).
- [assets/template.md](assets/template.md) — copyable Markdown template.
- [scripts/check_anchors.py](scripts/check_anchors.py) — validates table structure, Mermaid direction, and every `path:start-end` anchor against a repository root.
