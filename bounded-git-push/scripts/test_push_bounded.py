#!/usr/bin/env python3
"""End-to-end checks for push_bounded.py against a sandbox repository."""

from __future__ import annotations

import os
import subprocess
import sys
import tempfile
from pathlib import Path

SCRIPT = Path(__file__).with_name("push_bounded.py")


def run(args, cwd, check=True):
    result = subprocess.run(args, cwd=cwd, capture_output=True, text=True)
    if check and result.returncode != 0:
        raise SystemExit(f"{' '.join(args)} failed:\n{result.stdout}{result.stderr}")
    return result


def git(cwd, *args, check=True):
    return run(["git", *args], cwd, check)


def commit(cwd, message):
    git(cwd, "add", "-A")
    git(cwd, "commit", "-q", "-m", message)
    return git(cwd, "rev-parse", "HEAD").stdout.strip()


def pack_bytes(cwd, revision_range):
    objects = git(cwd, "rev-list", "--objects", revision_range).stdout.strip()
    if not objects:
        return 0
    ids = "\n".join(line.split()[0] for line in objects.splitlines())
    packed = subprocess.run(
        ["git", "pack-objects", "--stdout", "--quiet"],
        input=ids.encode(),
        capture_output=True,
        cwd=cwd,
    )
    return len(packed.stdout)


def make_repo(root: Path, blobs: list[bytes], extra: list[bytes] | None = None):
    remote = root / "remote.git"
    work = root / "work"
    git(root, "init", "-q", "--bare", "-b", "main", str(remote))
    git(root, "init", "-q", "-b", "main", str(work))
    work.joinpath("init.txt").write_text("seed\n")
    commit(work, "seed")
    git(work, "remote", "add", "origin", str(remote))
    git(work, "push", "-q", "origin", "main")

    work.joinpath("a.txt").write_text("alpha\n")
    commit(work, "add a")

    for index, data in enumerate(blobs):
        work.joinpath(f"big{index}.bin").write_bytes(data)
    commit(work, "add large files")

    work.joinpath("keep.txt").write_text("keep\n")
    commit(work, "add keep then delete it")
    work.joinpath("keep.txt").unlink()
    commit(work, "delete keep")

    for index, data in enumerate(extra or []):
        work.joinpath(f"tail{index}.bin").write_bytes(data)
    if extra:
        commit(work, "add tail files")

    return remote, work


def check_plan_refuses(work, budget):
    result = run(
        [sys.executable, str(SCRIPT), "--max-bytes", str(budget)],
        work,
        check=False,
    )
    if result.returncode != 2:
        raise SystemExit(f"expected refusal without --allow-rewrite, got {result.returncode}")
    if "exceed" not in result.stdout:
        raise SystemExit(f"expected an oversize report:\n{result.stdout}")
    print("  plan refuses oversize commit: ok")


def check_dry_run_is_read_only(work, budget):
    before = git(work, "rev-parse", "HEAD").stdout.strip()
    result = run(
        [sys.executable, str(SCRIPT), "--max-bytes", str(budget), "--allow-rewrite"],
        work,
        check=False,
    )
    if result.returncode != 0:
        raise SystemExit(f"dry run failed:\n{result.stdout}{result.stderr}")
    after = git(work, "rev-parse", "HEAD").stdout.strip()
    if before != after:
        raise SystemExit("dry run rewrote history without --apply")
    if git(work, "status", "--porcelain").stdout.strip():
        raise SystemExit("dry run dirtied the worktree")
    print("  dry run changes nothing: ok")


def check_single_file_refused(work):
    result = run(
        [
            sys.executable,
            str(SCRIPT),
            "--max-bytes",
            "500",
            "--allow-rewrite",
            "--apply",
        ],
        work,
        check=False,
    )
    if result.returncode == 0 or "no per-file split" not in result.stdout + result.stderr:
        raise SystemExit(
            f"expected a refusal for an unsplittable file:\n{result.stdout}{result.stderr}"
        )
    print("  unsplittable file refused before rewriting: ok")


def check_apply(work, remote, budget, blobs):
    original_tree = git(work, "rev-parse", "HEAD^{tree}").stdout.strip()
    # Capture the base now: origin/main moves once the push succeeds.
    base = git(work, "rev-parse", "origin/main").stdout.strip()
    before_count = int(git(work, "rev-list", "--count", f"{base}..HEAD").stdout.strip())

    result = run(
        [
            sys.executable,
            str(SCRIPT),
            "--max-bytes",
            str(budget),
            "--allow-rewrite",
            "--apply",
        ],
        work,
        check=False,
    )
    if result.returncode != 0:
        raise SystemExit(f"apply failed:\n{result.stdout}{result.stderr}")

    rebuilt_tree = git(work, "rev-parse", "HEAD^{tree}").stdout.strip()
    if rebuilt_tree != original_tree:
        raise SystemExit(
            f"tree mismatch:\noriginal {original_tree}\nrebuilt  {rebuilt_tree}"
        )
    print("  tree identical after rebuild: ok")

    after_count = int(git(work, "rev-list", "--count", f"{base}..HEAD").stdout.strip())
    seed = git(work, "rev-list", "--max-parents=0", "HEAD").stdout.strip()
    if after_count <= before_count:
        raise SystemExit(
            f"expected splitting to add commits: {before_count} -> {after_count}"
        )
    print(f"  split grew history {before_count} -> {after_count}: ok")

    # Walk every pending commit and confirm its own request fits the budget.
    shas = git(work, "rev-list", "--reverse", f"{base}..HEAD").stdout.split()
    cursor = base
    worst = 0
    for sha in shas:
        size = pack_bytes(work, f"{cursor}..{sha}")
        worst = max(worst, size)
        if size > budget:
            raise SystemExit(f"{sha[:7]} still needs {size} B, over {budget} B")
        cursor = sha
    print(f"  every commit under {budget} B (worst {worst} B): ok")

    remote_head = git(remote, "rev-parse", "main").stdout.strip()
    local_head = git(work, "rev-parse", "HEAD").stdout.strip()
    if remote_head != local_head:
        raise SystemExit(f"remote {remote_head[:7]} != local {local_head[:7]}")
    print("  remote reached local head: ok")

    if git(work, "status", "--porcelain").stdout.strip():
        raise SystemExit("worktree dirty after push")
    print("  worktree clean: ok")

    if work.joinpath("keep.txt").exists():
        raise SystemExit("deleted file came back")
    for index, data in enumerate(blobs):
        if work.joinpath(f"big{index}.bin").read_bytes() != data:
            raise SystemExit(f"big{index}.bin content changed")
    print("  deletions and file contents intact: ok")

    if seed == local_head:
        raise SystemExit("seed commit unexpectedly rewritten")
    return True


def main() -> int:
    budget = 2500
    blobs = [os.urandom(1300) for _ in range(3)]
    extra = [os.urandom(1300)]

    with tempfile.TemporaryDirectory() as tmp_a:
        print("case 1: oversized commit over budget")
        remote, work = make_repo(Path(tmp_a), blobs, extra)
        check_plan_refuses(work, budget)
        check_dry_run_is_read_only(work, budget)
        check_single_file_refused(work)
        check_apply(work, remote, budget, blobs)

    with tempfile.TemporaryDirectory() as tmp_b:
        print("case 2: everything already fits")
        remote, work = make_repo(Path(tmp_b), [os.urandom(200)])
        result = run(
            [sys.executable, str(SCRIPT), "--max-bytes", str(budget), "--apply"],
            work,
            check=False,
        )
        if result.returncode != 0:
            raise SystemExit(f"apply failed:\n{result.stdout}{result.stderr}")
        if git(work, "rev-parse", "HEAD").stdout.strip() != git(
            remote, "rev-parse", "main"
        ).stdout.strip():
            raise SystemExit("remote did not reach local head")
        print("  pushed without rewriting: ok")

    print("\nALL CHECKS PASSED")
    return 0


if __name__ == "__main__":
    sys.exit(main())
