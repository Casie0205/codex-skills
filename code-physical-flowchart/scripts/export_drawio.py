#!/usr/bin/env python3
"""Export a .drawio flowchart to SVG/PNG/PDF with the draw.io desktop CLI.

Finds the draw.io/diagrams.net executable on Windows, macOS, or Linux, then
runs the headless export (`-x`) and verifies the output file exists.

Usage:
    python export_drawio.py <flowchart.drawio> [--format svg] [--output out.svg] [--scale 1]
"""

from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
from pathlib import Path


def find_drawio() -> str | None:
    candidates: list[str] = []
    if sys.platform.startswith("win"):
        program_files = os.environ.get("ProgramFiles", r"C:\Program Files")
        program_files_x86 = os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)")
        local_app_data = os.environ.get("LOCALAPPDATA", "")
        candidates += [
            os.path.join(program_files, "draw.io", "draw.io.exe"),
            os.path.join(program_files_x86, "draw.io", "draw.io.exe"),
            os.path.join(local_app_data, "Programs", "draw.io", "draw.io.exe") if local_app_data else "",
        ]
    elif sys.platform == "darwin":
        candidates += [
            "/Applications/draw.io.app/Contents/MacOS/draw.io",
            os.path.expanduser("~/Applications/draw.io.app/Contents/MacOS/draw.io"),
        ]
    for name in ("drawio", "draw.io", "draw.io-desktop"):
        found = shutil.which(name)
        if found:
            candidates.append(found)
    for cand in candidates:
        if cand and Path(cand).is_file():
            return cand
    return None


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("drawio_file", help="input .drawio flowchart file")
    parser.add_argument("--format", default="svg", choices=["svg", "png", "pdf"], help="export format (default: svg)")
    parser.add_argument("--output", help="output file path (default: input with new suffix)")
    parser.add_argument("--scale", type=float, default=1.0, help="export scale factor (default: 1.0)")
    parser.add_argument("--executable", help="path to draw.io desktop executable")
    args = parser.parse_args()

    src = Path(args.drawio_file).resolve()
    if not src.exists():
        print(f"ERROR: input not found: {src}")
        return 1
    out = Path(args.output).resolve() if args.output else src.with_suffix("." + args.format)

    exe = args.executable or find_drawio()
    if not exe:
        print(
            "ERROR: draw.io desktop CLI not found. Install draw.io desktop or pass --executable "
            "('C:\\Program Files\\draw.io\\draw.io.exe' on Windows)."
        )
        return 2

    cmd = [exe, "-x", "-f", args.format]
    if args.scale and args.scale != 1.0:
        cmd += ["-s", str(args.scale)]
    cmd += ["-o", str(out), str(src)]
    proc = subprocess.run(cmd, capture_output=True, text=True,
                          encoding="utf-8", errors="replace", timeout=180)
    if proc.returncode != 0 or not out.exists() or out.stat().st_size == 0:
        print(f"ERROR: draw.io export failed (exit {proc.returncode}).")
        if proc.stdout.strip():
            print(proc.stdout.strip())
        if proc.stderr.strip():
            print(proc.stderr.strip())
        return 1
    print(f"exported: {out} ({out.stat().st_size} bytes) using {exe}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
