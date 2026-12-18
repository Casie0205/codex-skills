#!/usr/bin/env python3
"""Validate a code-physical-flowchart Markdown document.

Checks:
- at least one Mermaid block using a vertical flowchart (flowchart TD/TB)
- a `## 模块详情` section with the expected three-column table header
- every backticked `path:start-end` (or shorthand `:start-end`) anchor exists
  under --repo-root and its line range is within the file

Usage:
    python check_anchors.py <document.md> --repo-root <repo_root>
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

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


def validate(document: Path, repo_root: Path) -> tuple[list[str], list[str], int]:
    text = document.read_text(encoding="utf-8")
    lines = text.splitlines()
    errors: list[str] = []
    warnings: list[str] = []
    checked = 0
    file_cache: dict[Path, int] = {}

    # 1. Mermaid vertical flowchart
    mermaid_blocks = re.findall(r"```mermaid\s*\n(.*?)```", text, flags=re.S)
    if not mermaid_blocks:
        errors.append("No ```mermaid``` block found.")
    elif not any(re.search(r"^\s*flowchart\s+(TD|TB)\b", b, re.M) for b in mermaid_blocks):
        errors.append("Mermaid block must use vertical `flowchart TD` (or TB).")

    # 2. Detail table
    if "## 模块详情" not in text:
        errors.append("Missing `## 模块详情` section.")
    if not any(TABLE_HEADER_RE.match(line.strip()) for line in lines):
        errors.append(
            "Missing expected table header: `| 模块 | 物理量 / 判据 | 核心代码位置 |`."
        )

    # 3. Raw HTML details should not be used in this workflow
    if re.search(r"<\s*/?\s*(details|summary)\b", text, flags=re.I):
        warnings.append("Raw <details>/<summary> HTML found; prefer a Markdown table.")

    # 4. Code anchors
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
                    errors.append(
                        f"line {lineno}: shorthand anchor `{span}` has no preceding path."
                    )
                    continue
                ref_path = last_path
                ranges = parse_ranges(s.group("lines"))

            if not ranges:
                errors.append(f"line {lineno}: malformed line range in `{span}`.")
                continue

            target = (repo_root / ref_path).resolve()
            if not target.exists() or not target.is_file():
                errors.append(
                    f"line {lineno}: file not found: {ref_path} (from `{span}`)."
                )
                continue

            if target not in file_cache:
                try:
                    file_cache[target] = len(target.read_text(encoding="utf-8", errors="replace").splitlines())
                except OSError as exc:
                    errors.append(f"line {lineno}: cannot read {ref_path}: {exc}")
                    continue
            total = file_cache[target]
            for start, end in ranges:
                checked += 1
                if start < 1 or end < start or end > total:
                    errors.append(
                        f"line {lineno}: range {ref_path}:{start}-{end} is outside 1..{total}."
                    )

    return errors, warnings, checked


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("document", help="Markdown flowchart document to validate")
    parser.add_argument("--repo-root", required=True, help="Code repository root for anchors")
    args = parser.parse_args()

    document = Path(args.document).resolve()
    repo_root = Path(args.repo_root).resolve()
    if not document.exists():
        print(f"ERROR: document not found: {document}")
        return 1
    if not repo_root.is_dir():
        print(f"ERROR: repo root is not a directory: {repo_root}")
        return 1

    errors, warnings, checked = validate(document, repo_root)
    for warning in warnings:
        print(f"WARNING: {warning}")
    for error in errors:
        print(f"ERROR: {error}")

    if errors:
        print(f"FAILED: {len(errors)} error(s); {checked} anchor range(s) checked.")
        return 1
    print(f"OK: {checked} anchor range(s) verified in {document.name}.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
