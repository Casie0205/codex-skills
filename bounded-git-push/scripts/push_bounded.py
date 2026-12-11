#!/usr/bin/env python3
"""Plan, rebuild, and push local commits under an HTTP request-body cap.

Plan mode (default) prints each pending commit, the pack size its own push would
send, and whether it fits the budget. It never rewrites and never pushes.

  python push_bounded.py --remote origin --branch main

Apply mode pushes one commit per request, which keeps every request small.

  python push_bounded.py --apply

When a single commit is still too large, --allow-rewrite rebuilds the local-only
pending history into one commit per file before pushing. Every oversized commit
is checked up front, and a backup ref is written before anything moves. It
refuses when one file alone exceeds the budget, because no splitting strategy
can push that.
"""

from __future__ import annotations

import argparse
import os
import subprocess
import sys

DEFAULT_MAX_BYTES = 8192
EMPTY_TREE = "4b825dc642cb6eb9a060e54bf8d69288fbee4904"


def git(
    *args: str,
    check: bool = True,
    env: dict[str, str] | None = None,
    strip: bool = True,
) -> str:
    result = subprocess.run(
        ["git", *args],
        capture_output=True,
        text=True,
        env={**os.environ, **env} if env else None,
    )
    if check and result.returncode != 0:
        raise SystemExit(f"git {' '.join(args)} failed: {result.stderr.strip()}")
    return result.stdout.strip() if strip else result.stdout


def pack_size(revision_range: str) -> int:
    """Pack bytes git would send for a range, a lower bound on the HTTP body.

    The real request is a thin pack plus protocol overhead, so this number can
    undercount the body. Treat it as an estimate with a margin, not an exact
    measurement.
    """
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


def commits(base: str) -> list[str]:
    out = git("rev-list", "--reverse", f"{base}..HEAD")
    return out.split() if out else []


def parent_of(sha: str) -> str:
    """Parent commit, or the empty tree stand-in for a root commit."""
    result = subprocess.run(
        ["git", "rev-parse", "--verify", f"{sha}^"],
        capture_output=True,
        text=True,
    )
    return result.stdout.strip() if result.returncode == 0 else EMPTY_TREE


def commit_message(sha: str) -> str:
    return git("log", "-1", "--format=%B", sha, strip=False).rstrip("\n")


def commit_author_env(sha: str) -> dict[str, str]:
    """commit-tree reads author and date from the environment only."""
    raw = git("log", "-1", "--format=%an%x00%ae%x00%aI", sha).split("\x00")
    return {
        "GIT_AUTHOR_NAME": raw[0],
        "GIT_AUTHOR_EMAIL": raw[1],
        "GIT_AUTHOR_DATE": raw[2],
        "GIT_COMMITTER_NAME": raw[0],
        "GIT_COMMITTER_EMAIL": raw[1],
        "GIT_COMMITTER_DATE": raw[2],
    }


def changed_paths(parent: str, sha: str) -> list[tuple[str, str]]:
    """(status, path) pairs for one commit."""
    out = git("diff", "--name-status", "--no-renames", parent, sha)
    return [tuple(line.split("\t", 1)) for line in out.splitlines()]  # type: ignore[misc]


def commit_tree(tree: str, parent: str, sha: str, message: str) -> str:
    return git(
        "commit-tree",
        "-p",
        parent,
        "-m",
        message,
        tree,
        env=commit_author_env(sha),
    )


def plan(base: str) -> list[tuple[str, int, str]]:
    """(sha, bytes over previous commit, subject). Each push is one request."""
    rows = []
    cursor = base
    for sha in commits(base):
        size = pack_size(f"{cursor}..{sha}")
        rows.append((sha, size, git("log", "-1", "--format=%s", sha)))
        cursor = sha
    return rows


def preflight(base: str, budget: int) -> None:
    """Refuse before touching anything when splitting cannot help."""
    for sha, size, _ in plan(base):
        if size <= budget:
            continue
        paths = changed_paths(parent_of(sha), sha)
        if len(paths) <= 1:
            raise SystemExit(
                f"{sha[:7]} needs {size} B but changes only "
                f"{len(paths)} path; no per-file split can push it"
            )


def backup_ref(branch: str) -> str:
    name = f"bounded-push-backup/{branch}"
    git("update-ref", f"refs/{name}", "HEAD")
    return name


def apply_path(status: str, path: str, source: str) -> None:
    if status == "D":
        git("update-index", "--force-remove", path)
        return
    listing = git("ls-tree", source, "--", path)
    if not listing:
        raise SystemExit(f"cannot read {path} from {source[:7]}")
    mode = listing.split("\t")[0].split()[0]
    blob = git("rev-parse", f"{source}:{path}")
    git("update-index", "--add", "--cacheinfo", f"{mode},{blob},{path}")


def rebuild(base: str, budget: int) -> str:
    """Rewrite base..HEAD, splitting oversized commits per file. Returns old tree."""
    original_tree = git("rev-parse", "HEAD^{tree}")
    originals = [(sha, parent_of(sha)) for sha in commits(base)]

    git("reset", "--hard", "-q", base)
    for sha, original_parent in originals:
        parent = git("rev-parse", "HEAD")
        size = pack_size(f"{parent}..{sha}") if parent != sha else 0
        subject = git("log", "-1", "--format=%s", sha)
        message = commit_message(sha)
        rows = changed_paths(original_parent, sha)

        if size <= budget:
            git("read-tree", "HEAD")
            for status, path in rows:
                apply_path(status, path, sha)
            tree = git("write-tree")
            git("reset", "--soft", commit_tree(tree, parent, sha, message))
            print(f"  kept {sha[:7]} as one commit ({size} B)")
            continue

        for index, (status, path) in enumerate(rows, 1):
            sub_parent = git("rev-parse", "HEAD")
            git("read-tree", "HEAD")
            apply_path(status, path, sha)
            tree = git("write-tree")
            if tree == git("rev-parse", f"{sub_parent}^{{tree}}"):
                continue
            sub_message = f"{subject}\n\n({index}/{len(rows)}) {path}"
            sub_commit = commit_tree(tree, sub_parent, sha, sub_message)
            size_one = pack_size(f"{sub_parent}..{sub_commit}")
            if size_one > budget:
                raise SystemExit(
                    f"{path} alone needs {size_one} B, over the {budget} B budget; "
                    "no per-file split can push it"
                )
            git("reset", "--soft", sub_commit)
            print(f"  split {sha[:7]} -> {index}/{len(rows)} {path} ({size_one} B)")

    return original_tree


def confirm_rewrite(base: str, budget: int, original_tree: str) -> None:
    """Prove the rebuild is content-identical and that every request now fits."""
    current = git("rev-parse", "HEAD^{tree}")
    if current != original_tree:
        raise SystemExit(
            f"tree mismatch: rebuilt {current[:7]} vs original {original_tree[:7]}; "
            "worktree left at the rebuilt state, backup ref retained"
        )
    over = [(sha, size) for sha, size, _ in plan(base) if size > budget]
    if over:
        details = ", ".join(f"{sha[:7]}={size} B" for sha, size in over)
        raise SystemExit(f"rebuild still leaves commits over budget: {details}")
    print(f"tree identical: {current}")
    print(f"every pending commit now under {budget} B")
    git("reset", "--hard", "-q", "HEAD")


def verify(remote: str, branch: str) -> None:
    local = git("rev-parse", "HEAD")
    listed = git("ls-remote", remote, f"refs/heads/{branch}")
    if not listed:
        raise SystemExit(f"{remote} has no branch {branch}")
    remote_head = listed.split()[0]
    if remote_head != local:
        raise SystemExit(f"remote {branch} is {remote_head[:7]}, local is {local[:7]}")
    if git("status", "--porcelain"):
        raise SystemExit("worktree is dirty after push")
    print(f"remote {branch} at {local[:7]}")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--remote", default="origin")
    parser.add_argument("--branch", default="main")
    parser.add_argument("--max-bytes", type=int, default=DEFAULT_MAX_BYTES)
    parser.add_argument("--apply", action="store_true", help="push after planning")
    parser.add_argument(
        "--allow-rewrite",
        action="store_true",
        help="permit rebuilding local-only history when a commit exceeds the budget",
    )
    args = parser.parse_args()

    if git("status", "--porcelain"):
        raise SystemExit("commit or stash changes before pushing")
    git("fetch", "-q", args.remote)

    base = f"{args.remote}/{args.branch}"
    rows = plan(base)
    if not rows:
        print("nothing to push")
        return 0

    for sha, size, subject in rows:
        verdict = "ok" if size <= args.max_bytes else "OVER"
        print(f"{sha[:7]} {size:6d} B  {verdict:4}  {subject}")

    oversized = [sha for sha, size, _ in rows if size > args.max_bytes]
    if oversized and not args.allow_rewrite:
        print(
            f"\n{len(oversized)} commit(s) exceed {args.max_bytes} B. "
            "Re-run with --allow-rewrite only if these commits are local-only "
            "and the user agreed to rewrite them."
        )
        return 2

    if not args.apply:
        print("\nplan only; add --apply to push one commit per request")
        return 0

    if oversized:
        preflight(base, args.max_bytes)
        original_tree = git("rev-parse", "HEAD^{tree}")
        ref = backup_ref(args.branch)
        print(f"\nbackup ref {ref} -> {git('rev-parse', '--short', 'HEAD')}")
        print("rebuilding oversized commits, one file per commit")
        rebuild(base, args.max_bytes)
        confirm_rewrite(base, args.max_bytes, original_tree)

    for sha in commits(base):
        git("push", "-q", args.remote, f"{sha}:refs/heads/{args.branch}")
        print(f"pushed {sha[:7]}")

    verify(args.remote, args.branch)
    return 0


if __name__ == "__main__":
    sys.exit(main())
