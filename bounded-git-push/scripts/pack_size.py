#!/usr/bin/env python3
"""Report the pack bytes git would send for a commit range."""

from __future__ import annotations

import argparse
import subprocess
import sys


def git(*args: str, check: bool = True) -> str:
    result = subprocess.run(["git", *args], capture_output=True, text=True)
    if check and result.returncode != 0:
        raise SystemExit(f"git {' '.join(args)} failed: {result.stderr.strip()}")
    return result.stdout.strip()


def pack_size(revision_range: str) -> int:
    """Bytes of the pack git would POST for `revision_range`."""
    objects = git("rev-list", "--objects", revision_range)
    if not objects:
        return 0
    ids = "\n".join(line.split()[0] for line in objects.splitlines())
    packed = subprocess.run(
        ["git", "pack-objects", "--stdout", "--quiet"],
        input=ids.encode(),
        capture_output=True,
    )
    if packed.returncode != 0:
        raise SystemExit(f"git pack-objects failed: {packed.stderr.decode().strip()}")
    return len(packed.stdout)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("range", help="revision range, for example origin/main..HEAD")
    args = parser.parse_args()
    print(pack_size(args.range))
    return 0


if __name__ == "__main__":
    sys.exit(main())
