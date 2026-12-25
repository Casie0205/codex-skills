#!/usr/bin/env python3
"""Validate a code-physical-flowchart deliverable.

Checks the `.drawio` flowchart and its companion `_模块详情.md` table:
- `.drawio` is valid XML with one diagram page, numbered nodes ①… and edges
  whose endpoints exist;
- numbered nodes stay within the blue/yellow palette, use rhombus for
  judgment labels containing `？`, avoid function/file/variable identifiers in
  node labels, and form one connected graph;
- yellow nodes require a visible blue/yellow legend;
- companion Markdown has `## 模块详情` with the exact three-column header,
  maps ①②③… one-to-one to the draw.io nodes, and every backticked
  `path:start-end` (or shorthand `:start-end`) anchor exists under --repo-root
  with a valid line range;
- an optional exported SVG/PNG path exists and is non-empty.

Usage:
    python check_anchors.py <flowchart.drawio> --repo-root <repo_root> \
        [--details <module-details.md>] [--export <flowchart.svg>]

If --details is omitted, the checker looks for the companion file next to the
flowchart: `<stem without trailing _流程图>_模块详情.md`.
"""

from __future__ import annotations

import argparse
import html
import re
import sys
import xml.etree.ElementTree as ET
from collections import deque
from pathlib import Path

CIRCLED = [chr(0x2460 + i) for i in range(20)]  # ①..⑳
CIRCLED_RE = re.compile(r"^\s*([①-⑳])")
CODE_SPAN_RE = re.compile(r"`([^`\n]+)`")
NAMED_REF_RE = re.compile(
    r"^(?P<path>[^\s`][^`]*?\.[A-Za-z0-9_]+):"
    r"(?P<lines>\d+(?:\s*-\s*\d+)?(?:\s*,\s*\d+(?:\s*-\s*\d+)?)*)$"
)
SHORTHAND_REF_RE = re.compile(
    r"^:(?P<lines>\d+(?:\s*-\s*\d+)?(?:\s*,\s*\d+(?:\s*-\s*\d+)?)*)$"
)
TABLE_HEADER_RE = re.compile(
    r"^\|\s*模块\s*\|\s*物理量\s*/\s*判据\s*\|\s*核心代码位置\s*\|\s*$"
)
TABLE_SEP_RE = re.compile(r"^\|\s*:?-{2,}:?\s*\|\s*:?-{2,}:?\s*\|\s*:?-{2,}:?\s*\|\s*$")
FILL_RE = re.compile(r"fillColor=(#[0-9a-fA-F]{6})")
TAG_RE = re.compile(r"<[^>]+>")
ALLOWED_FILLS = {"#dae8fc", "#ffe599", "#eeeeee"}
YELLOW_FILL = "#ffe599"
GRAY_FILL = "#eeeeee"
CODE_ID_RE = re.compile(
    r"(?:gmb_|gimbal_|eskf_|ulog_|acc_proj|MAX_ACC|MAX_GYRO|D2R\()"
    r"|\.[ch]:\d+"
    r"|->"
    r"|#define"
    r"|[a-z_][a-z0-9_]*\("
)


def strip_html(value: str) -> str:
    value = TAG_RE.sub(" ", value or "")
    return html.unescape(value).strip()


def circled_index(ch: str) -> int:
    return CIRCLED.index(ch) + 1


def parse_ranges(text: str):
    """Return a list of (start, end) pairs; return [] if malformed."""
    result = []
    for part in text.split(","):
        part = part.strip()
        if not part:
            return []
        m = re.fullmatch(r"(\d+)(?:\s*-\s*(\d+))?", part)
        if not m:
            return []
        start = int(m.group(1))
        end = int(m.group(2)) if m.group(2) else start
        result.append((start, end))
    return result


def validate_drawio(path: Path, min_modules: int, max_modules: int):
    errors: list[str] = []
    warnings: list[str] = []
    modules: dict[int, dict] = {}
    numbered_ids: list[str] = []
    reused_count = 0
    all_ids: set[str] = set()
    edges: list[ET.Element] = []
    texts: list[str] = []

    try:
        tree = ET.parse(path)
        root = tree.getroot()
    except ET.ParseError as exc:
        return [f"Invalid XML in {path.name}: {exc}"], [], {}, 0, 0

    diagrams = root.findall(".//diagram")
    if not diagrams:
        errors.append("No <diagram> page found in the .drawio file.")
    elif len(diagrams) > 1:
        warnings.append(f"Expected one diagram page, found {len(diagrams)}; the first page is treated as the flowchart.")

    cells = root.findall(".//mxCell")
    for cell in cells:
        cid = cell.get("id")
        if not cid:
            continue
        all_ids.add(cid)
        if cell.get("edge") == "1":
            edges.append(cell)
        if cell.get("vertex") == "1":
            texts.append(cell.get("value", "") or "")
            # raw (not stripped) for legend detection
    all_text = "\n".join(html.unescape(t) for t in texts)

    for cell in cells:
        if cell.get("vertex") != "1":
            continue
        value = cell.get("value", "") or ""
        text = strip_html(value)
        m = CIRCLED_RE.match(text)
        if not m:
            style = cell.get("style", "") or ""
            fill_m = FILL_RE.search(style)
            fill = fill_m.group(1).lower() if fill_m else None
            is_legend_swatch = "arcSize=12" in style
            if fill in ALLOWED_FILLS and not is_legend_swatch:
                errors.append(
                    f"Unnumbered flow box (cell {cell.get('id')!r}, label {text[:24]!r}): "
                    f"every process/decision box must start with a circled number ①…; "
                    f"reused code is redrawn as a numbered box with the same number."
                )
            continue
        idx = circled_index(m.group(1))
        style = cell.get("style", "") or ""
        fill_m = FILL_RE.search(style)
        fill = fill_m.group(1).lower() if fill_m else None
        if fill not in ALLOWED_FILLS:
            errors.append(
                f"Node {m.group(1)} (cell {cell.get('id')!r}) uses fillColor={fill or 'missing'}; "
                f"allowed palette is #dae8fc (blue), #ffe599 (yellow) or #eeeeee (gray dashed)."
            )
        if fill == GRAY_FILL and "dashed=1" not in style:
            warnings.append(
                f"Node {m.group(1)} (cell {cell.get('id')!r}) uses gray #eeeeee without dashed=1; "
                f"gray nodes should distinguish 'existing but newly wired into this flow'."
            )
        if ("？" in text or "?" in text) and "rhombus" not in style:
            warnings.append(f"Node {m.group(1)} (cell {cell.get('id')!r}) asks a question but is not a rhombus.")
        label_body = text[m.end():].strip()
        if CODE_ID_RE.search(label_body):
            errors.append(
                f"Node {m.group(1)} label looks like code identifiers/paths/variables: {label_body!r}; "
                f"keep node labels physics-first and move code details to the detail table."
            )
        line_count = 1 + len(re.findall(r"<br\s*/?>", value, flags=re.I))
        if line_count > 4 or len(label_body) > 120:
            warnings.append(
                f"Node {m.group(1)} label is long ({line_count} lines, {len(label_body)} chars); "
                f"keep diagram nodes short and move details to the table."
            )
        if idx in modules:
            # Reused module redrawn in a later phase/rebuild branch: keep the same
            # number and role color; the label may be adapted to the later phase
            # (for example "初始姿态建姿" -> "观测值重新起种").
            if modules[idx]["fill"] != fill:
                errors.append(
                    f"Reused node {m.group(1)} (cell {cell.get('id')!r}) uses a different color from "
                    f"cell {modules[idx]['id']!r}; reused modules must keep the same role color."
                )
            else:
                if modules[idx]["label_body"] != label_body:
                    warnings.append(
                        f"Reused node {m.group(1)} (cell {cell.get('id')!r}) has an adapted label "
                        f"for the later phase: {label_body[:24]!r}..."
                    )
                reused_count += 1
                numbered_ids.append(cell.get("id"))
            continue
        numbered_ids.append(cell.get("id"))
        modules[idx] = dict(id=cell.get("id"), fill=fill, text=text, style=style,
                            label_body=label_body)

    if modules:
        nums = sorted(modules)
        if nums != list(range(1, len(nums) + 1)):
            errors.append(f"Node numbering is not consecutive ①…: found {nums}.")
        if not (min_modules <= len(modules) <= max_modules):
            errors.append(
                f"Found {len(modules)} numbered main modules; expected {min_modules}-{max_modules}. "
                f"Merge/split physical modules or adjust the range."
            )
    else:
        errors.append("No numbered nodes (①, ②, …) found in the .drawio flowchart.")

    yellow_nodes = [i for i, m in modules.items() if m["fill"] == YELLOW_FILL]
    if yellow_nodes and not ("蓝框" in all_text and "黄框" in all_text):
        errors.append(
            "Yellow nodes are used but no visible legend explains both 蓝框 and 黄框 semantics."
        )
    gray_nodes = [i for i, m in modules.items() if m["fill"] == GRAY_FILL]
    if gray_nodes and "灰" not in all_text:
        errors.append(
            "Gray nodes are used but no visible legend explains the gray dashed 'existing but newly wired' semantics."
        )

    # Edge endpoint integrity
    edge_count = 0
    adj: dict[str, set[str]] = {cid: set() for cid in all_ids}
    for cell in edges:
        eid = cell.get("id")
        src, dst = cell.get("source"), cell.get("target")
        if not src or not dst:
            errors.append(f"Edge {eid!r} is missing source/target.")
            continue
        if src not in all_ids or dst not in all_ids:
            errors.append(f"Edge {eid!r} references missing endpoint(s): {src!r} -> {dst!r}.")
            continue
        edge_count += 1
        if src == dst:
            warnings.append(f"Edge {eid!r} is a self-loop.")
        adj[src].add(dst)
        adj[dst].add(src)

    # Connectivity across all vertices (ignoring legend/notes vertices is hard; check numbered modules)
    if modules:
        start = modules[min(modules)]["id"]
        seen = {start}
        queue = deque([start])
        while queue:
            cur = queue.popleft()
            for nxt in adj.get(cur, ()):
                if nxt not in seen:
                    seen.add(nxt)
                    queue.append(nxt)
        unreachable = [nid for nid in numbered_ids if nid not in seen]
        if unreachable:
            errors.append(f"Numbered nodes not connected to the flow graph: {unreachable}.")

    return errors, warnings, modules, edge_count, reused_count


def validate_details(details: Path, modules: dict[int, dict], repo_root: Path):
    errors: list[str] = []
    warnings: list[str] = []
    checked = 0
    if not details.exists():
        return [f"Companion module-detail file not found: {details}"], [], 0
    text = details.read_text(encoding="utf-8")
    lines = text.splitlines()

    if "## 模块详情" not in text:
        errors.append("Missing `## 模块详情` section in the companion Markdown file.")
    if not any(TABLE_HEADER_RE.match(line.strip()) for line in lines):
        errors.append("Missing expected table header: `| 模块 | 物理量 / 判据 | 核心代码位置 |`.")

    row_nums: dict[int, int] = {}
    for lineno, line in enumerate(lines, 1):
        stripped = line.strip()
        if not stripped.startswith("|") or not stripped.endswith("|"):
            continue
        if TABLE_HEADER_RE.match(stripped) or TABLE_SEP_RE.match(stripped):
            continue
        cells = [c.strip() for c in stripped.strip("|").split("|")]
        if len(cells) != 3:
            errors.append(f"detail line {lineno}: expected 3 table columns, found {len(cells)}.")
            continue
        mod_cell, phys_cell, code_cell = cells
        m = re.search(r"[①-⑳]", mod_cell)
        if m:
            idx = circled_index(m.group(0))
            if idx in row_nums:
                errors.append(f"detail line {lineno}: duplicate table row for {m.group(0)}.")
            row_nums[idx] = lineno
            if not phys_cell:
                errors.append(f"detail line {lineno}: empty 物理量 / 判据 cell for {m.group(0)}.")
            if re.search(r"D2R\(|#define|->|==|&&", phys_cell):
                warnings.append(
                    f"detail line {lineno}: raw code-like expression in physical column ({phys_cell!r}); "
                    f"prefer physical wording."
                )
            if not CODE_SPAN_RE.search(code_cell):
                errors.append(f"detail line {lineno}: row {m.group(0)} has no backticked `path:start-end` anchor.")
        else:
            warnings.append(f"detail line {lineno}: table row does not start with a circled number.")

    for idx in sorted(modules):
        sym = CIRCLED[idx - 1]
        if idx not in row_nums:
            errors.append(f"Module {sym} appears in the flowchart but has no row in the detail table.")
    for idx in sorted(row_nums):
        if idx not in modules:
            errors.append(f"Detail row {CIRCLED[idx - 1]} (line {row_nums[idx]}) has no matching flowchart node.")

    # Anchor validation (same scope rules as the previous checker)
    file_cache: dict[Path, int] = {}
    for lineno, line in enumerate(lines, 1):
        last_path: str | None = None
        for span in CODE_SPAN_RE.findall(line):
            span = span.strip()
            m = NAMED_REF_RE.match(span)
            if m:
                last_path = m.group("path")
                ref_path = last_path
                ranges = parse_ranges(m.group("lines"))
            else:
                s = SHORTHAND_REF_RE.match(span)
                if not s:
                    continue
                if last_path is None:
                    errors.append(f"detail line {lineno}: shorthand anchor `{span}` has no preceding path.")
                    continue
                ref_path = last_path
                ranges = parse_ranges(s.group("lines"))

            if not ranges:
                errors.append(f"detail line {lineno}: malformed line range in `{span}`.")
                continue
            target = (repo_root / ref_path).resolve()
            if not target.exists() or not target.is_file():
                errors.append(f"detail line {lineno}: file not found: {ref_path} (from `{span}`).")
                continue
            if target not in file_cache:
                try:
                    file_cache[target] = len(target.read_text(encoding="utf-8", errors="replace").splitlines())
                except OSError as exc:
                    errors.append(f"detail line {lineno}: cannot read {ref_path}: {exc}")
                    continue
            total = file_cache[target]
            for start, end in ranges:
                checked += 1
                if start < 1 or end < start or end > total:
                    errors.append(
                        f"detail line {lineno}: range {ref_path}:{start}-{end} is outside 1..{total}."
                    )
    return errors, warnings, checked


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("flowchart", help=".drawio flowchart file to validate")
    parser.add_argument("--details", help="companion module-detail Markdown file")
    parser.add_argument("--repo-root", required=True, help="code repository root for anchors")
    parser.add_argument("--export", help="exported SVG/PNG file to verify")
    parser.add_argument("--min-modules", type=int, default=5)
    parser.add_argument("--max-modules", type=int, default=12)
    args = parser.parse_args()

    flowchart = Path(args.flowchart).resolve()
    repo_root = Path(args.repo_root).resolve()
    if not flowchart.exists():
        print(f"ERROR: flowchart not found: {flowchart}")
        return 1
    if not repo_root.is_dir():
        print(f"ERROR: repo root is not a directory: {repo_root}")
        return 1
    if flowchart.suffix.lower() != ".drawio":
        print(f"ERROR: expected a .drawio flowchart file, got: {flowchart.name}")
        return 1

    if args.details:
        details = Path(args.details).resolve()
    else:
        stem = flowchart.stem
        base = stem[:-4] if stem.endswith("_流程图") else stem
        details = flowchart.with_name(base + "_模块详情.md")

    errors, warnings, modules, edge_count, reused_count = validate_drawio(flowchart, args.min_modules, args.max_modules)
    d_errors, d_warnings, checked = validate_details(details, modules, repo_root)
    errors += d_errors
    warnings += d_warnings

    if args.export:
        export_path = Path(args.export).resolve()
        if not export_path.exists() or export_path.stat().st_size == 0:
            errors.append(f"Exported image not found or empty: {export_path}")
        elif export_path.suffix.lower() == ".svg":
            head = export_path.read_text(encoding="utf-8", errors="replace")[:2048]
            if "<svg" not in head:
                errors.append(f"Exported SVG does not look like SVG: {export_path}")

    for warning in warnings:
        print(f"WARNING: {warning}")
    for error in errors:
        print(f"ERROR: {error}")

    if errors:
        print(f"FAILED: {len(errors)} error(s); {checked} anchor range(s) checked.")
        return 1
    blue = sum(1 for m in modules.values() if m["fill"] == "#dae8fc")
    yellow = sum(1 for m in modules.values() if m["fill"] == YELLOW_FILL)
    gray = sum(1 for m in modules.values() if m["fill"] == GRAY_FILL)
    print(
        f"OK: {len(modules)} numbered module(s) (blue={blue}, yellow={yellow}, gray={gray}), "
        f"reused={reused_count}, {edge_count} edge(s), {checked} anchor range(s) verified; "
        f"drawio={flowchart.name}, details={details.name}."
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
