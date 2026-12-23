# Codex Skills

## Contents

- [Skills](#skills)
- [Installation](#installation)
- [Validation](#validation)

Custom Codex skills maintained in this repository for company knowledge retrieval,
GNSS workflows, report generation, technical writing, Word equation conversion, and
cloud-computer code delivery.

## Skills

| Skill | Purpose |
| --- | --- |
| [`academic-report`](academic-report/SKILL.md) | Create and revise print-ready academic-style HTML progress reports with figures, tables, and A4 print output. |
| [`bounded-git-push`](bounded-git-push/SKILL.md) | Push to GitHub through a gateway that caps the HTTP request body near 10 KiB: one commit per request, per-file rebuild of oversized commits, and tree-SHA proof that content is unchanged. |
| [`cloud-code-delivery`](cloud-code-delivery/SKILL.md) | Run one bounded code-development task on an offline cloud computer with server-target build parity, shared-source coverage checks, real verification, Git commits, document-discrepancy reporting, and a cloud-side result bundle. |
| [`cloud-dev-result-report`](cloud-dev-result-report/SKILL.md) | Generate a self-contained, screenshot-friendly HTML report from a verified cloud development result bundle. |
| [`code-physical-flowchart`](code-physical-flowchart/SKILL.md) | Turn a code module or algorithm pipeline into a vertical physics-first Mermaid flowchart plus a module-detail table with physical-quantity explanations and verified `file:line` code anchors. |
| [`convert-word-equations-to-mathtype`](convert-word-equations-to-mathtype/SKILL.md) | Convert native Word OMML equations into editable inline MathType objects using a MathML-first workflow and preservation checks. |
| [`cpp-code-navigation`](cpp-code-navigation/SKILL.md) | Trace C and C++ symbols, callers, signatures, and include ownership using semantic evidence before editing. |
| [`create-cloud-computer-instructions`](create-cloud-computer-instructions/SKILL.md) | Write standalone offline instruction documents for an external cloud computer under `D:\DOC`, separate from local Codex skills and commands. |
| [`ctc-postprocess-test`](ctc-postprocess-test/SKILL.md) | Run controlled CTCLib post-processing tests with copied CTCCFG configurations and explicit output validation. |
| [`ctclib`](ctclib/SKILL.md) | Decode CTCLib raw GNSS/INS data, run navigation post-processing, and auto-discover versioned installations under `D:\Code\ctclib_exe`. |
| [`gnss-analysishub`](gnss-analysishub/SKILL.md) | Support GNSS conversion, QC, AnalysisHub processing, plotting, reports, and troubleshooting. |
| [`gnss-ins-baseline-analysis`](gnss-ins-baseline-analysis/SKILL.md) | Analyze split CTCLib IMU data, calibrate observable states, run final navigation, and plot status-colored INS-versus-RTK errors. |
| [`humanizer`](humanizer/SKILL.md) | Rewrite AI-sounding prose while preserving facts, data, and the writer's intended meaning. |
| [`navigation-output-analysis`](navigation-output-analysis/SKILL.md) | Analyze NavPlot `ins_insplot.txt` files, including fixed column definitions, run-status checks, missing-column limits, and concise evidence reporting. |
| [`navplot-coordinate-conversion`](navplot-coordinate-conversion/SKILL.md) | Convert NavPlot latitude, longitude, and height into metric local ENU displacement, cumulative distance, and summary output. |
| [`navplot-studio`](navplot-studio/SKILL.md) | Inspect, plot, save, and difference NavPlot data through the packaged Windows GUI or CLI. |
| [`project-knowledge-sync`](project-knowledge-sync/SKILL.md) | Merge user-returned cloud AI reviews and source evidence into a local, evidence-tracked Markdown project knowledge base. |
| [`report-maintenance`](report-maintenance/SKILL.md) | Modify existing technical reports with Markdown-only output by default, automatic report Git initialization, user-edit preservation, and scoped commits. |
| [`standard-plotting`](standard-plotting/SKILL.md) | Default plotting standard for all charts and figures: fixed Matplotlib layout, external legends, no titles, publication fonts, SVG/PNG output; optional interactive Scilab `.scg` sidecar is disabled by default and enabled only explicitly (`scilab=True` or `STANDARD_PLOTTING_SCILAB=1`, with `visible='on'`). |
| [`study-codebase`](study-codebase/SKILL.md) | Create read-only code-understanding reports with evidence-backed HTML, copy-friendly Markdown, symbol indexes, and open questions. |
| [`technical-principle-explainer`](technical-principle-explainer/SKILL.md) | Explain technical principles in chat through intuition, formula anatomy, dimensions, worked examples, geometry, comparison tables, and limits. |
| [`rtkplot-studio`](rtkplot-studio/SKILL.md) | Inspect and plot 18-column RTKPlot solution text as trajectory, position, sigma, or quality figures through a headless CLI. |
| [`starhub-mcp`](starhub-mcp/SKILL.md) | Operate CHC StarHub through MCP for connection reuse, device commands, raw saves, log inspection, and upgrade-state handling. |
| [`structured-md-docs`](structured-md-docs/SKILL.md) | Create and maintain structure-first Markdown documentation with synchronized tables of contents, deliberate content placement, and document-splitting checks. |
| [`yunxin-wiki`](yunxin-wiki/SKILL.md) | Search and read the authenticated internal Yunxin DokuWiki for company documentation, commands, message definitions, and technical references. |
| [`zotero-library-maintenance`](zotero-library-maintenance/SKILL.md) | Audit Zotero collections and review duplicate merges. Writes require the separate local Codex Zotero Write API client and extension. See [setup and checks](zotero-library-maintenance/references/write-api.md). |

Cloud-only skills, including `windows-cpp-build`, are maintained in
<https://github.com/Casie0205/cloud-skills>. Do not add cloud-specific changes to this
personal skill repository.

## Installation

Copy the required skill directory into the local Codex skills directory:

```powershell
Copy-Item -Recurse .\academic-report "$HOME\.codex\skills\academic-report"
```

Keep the `SKILL.md` file in each skill root. Optional `agents`, `assets`, `references`, and `scripts` directories should remain beside it.

The MathType skill requires Windows, desktop Microsoft Word, and MathType 7. Its main
entrypoint is
`convert-word-equations-to-mathtype/scripts/mathtype_mathml_conversion/Invoke-OmmlMathMlToInlineMathTypeV2.ps1`;
read its `SKILL.md` and `references/` before use. Modular implementation rules are part
of `cloud-code-delivery`; there is no separate feature-development skill.

## Validation

Use the skill-creator validator for each skill:

```powershell
python "$HOME\.codex\skills\.system\skill-creator\scripts\quick_validate.py" .\academic-report
```

The `humanizer` directory includes its own MIT license. Other skills do not declare a separate license.

The `study-codebase` workflow references the evidence-tracking and read-only discovery
ideas from [`github/awesome-copilot`](https://github.com/github/awesome-copilot) and
[`addyosmani/agent-skills`](https://github.com/addyosmani/agent-skills). Both are MIT
licensed; the local HTML, Markdown, CSV, and question-list workflow is original.
