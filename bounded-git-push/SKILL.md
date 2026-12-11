---
name: bounded-git-push
description: "Push commits to a GitHub remote whose network path rejects large HTTP request bodies, such as a corporate DLP gateway that caps a request at about 10 KiB. Use only when pushing to GitHub and a normal push fails with HTTP 403, connection reset, or a truncated sideband packet while a tiny push succeeds. Splits the push into one request per commit, rebuilds an oversized commit file by file, and proves content equality through tree SHA. Do not use for local commits, ordinary rebases, or remotes that accept a normal push."
metadata:
  short-description: "Push to GitHub under a request-body size cap"
---

# Bounded Git Push

A normal `git push` puts the entire pack into a single HTTP POST. When a gateway
caps the request body at roughly 10 KiB, that POST fails even though every
individual file compresses far below the cap, because the pack adds up. The fix
is not to shrink files but to shrink each request: push one commit at a time.

## Contents

- [When to use](#when-to-use)
- [Diagnose first](#diagnose-first)
- [Workflow](#workflow)
- [Rules](#rules)
- [Pitfalls](#pitfalls)
- [Resources](#resources)

## When to use

Use only when all of these hold:

- the destination is a GitHub remote and an ordinary `git push` fails;
- the failure is an HTTP 403, a connection reset, or
  `send-pack: unexpected disconnect while reading sideband packet`;
- a deliberately tiny push to the same remote still succeeds.

If a tiny push also fails, the cause is authentication, proxy routing, or
permissions, not the body cap. Fix that instead.
Do not use this skill for local commits, normal rebases, or remotes that accept a
full push in one request.

## Diagnose first

1. Confirm the proxy reaches GitHub before blaming the push:
   `HTTPS_PROXY=... git ls-remote <remote>` must list refs.
2. Measure what `git push` would actually send, not the on-disk file sizes. Use
   `scripts/pack_size.py <range>`; compressed size is what matters.
3. Prove a size ceiling exists rather than assuming it. Push a throwaway branch
   carrying incompressible bytes (`os.urandom`) and bisect on the pack size. See
   [references/diagnosis.md](references/diagnosis.md). Compressible test data
   gives a false ceiling because the pack shrinks it.
4. If the ceiling is absent, stop and look for another cause.

## Workflow

1. Make sure the worktree is clean and the remote-tracking ref is current.
2. Run the planner without pushing:
   `python scripts/push_bounded.py --remote origin --branch main`
   It prints each commit, the pack size its own request would carry, and whether
   it fits. Plan mode never rewrites and never pushes.
3. Push, one commit per request:
   `python scripts/push_bounded.py --apply`
4. If a commit exceeds the budget, the planner refuses by default. Only after the
   user agrees that the local history may be rewritten, add `--allow-rewrite`.
   Before changing anything the tool checks every oversized commit up front and
   refuses if one changes a single path, since splitting cannot help there. It
   then writes a `bounded-push-backup/<branch>` ref, rebuilds the pending
   commits with one commit per file, and confirms that every resulting request
   fits the budget.
5. Confirm the result: remote ref equals local ref, the new tree SHA equals the
   tree SHA recorded before any rewrite, and `git status` is clean.
6. Delete any probe branch created during diagnosis, on the remote and locally.
7. Delete the backup ref with `git update-ref -d refs/bounded-push-backup/<branch>`
   once the remote is correct and the user is satisfied.

## Rules

- Push commits individually. A range or `--all` recombines them into one request
  and hits the cap again.
- Never force-push or rewrite history that is already on the remote without
  explicit user consent. Rewriting is only acceptable for local-only commits.
- Two checks must both pass after a rebuild: the final tree SHA equals the
  original, and every resulting commit's own pack fits the budget. Final-tree
  equality alone proves content survived, not that the push will succeed.
- The pack size is a lower bound on the request body, not the body itself. A real
  push sends a thin pack plus protocol overhead, so keep a real margin. The
  default budget is 8192 bytes, deliberately below a measured ~10 KiB cap.
- A single file whose compressed blob exceeds the ceiling cannot be pushed by any
  splitting strategy. Report it and ask for a content decision; do not silently
  truncate or re-encode the file.
- Clean up every temporary branch you create on the remote.

## Pitfalls

- `git read-tree` and `git update-index` change the index only. They never touch
  the worktree, so after rebuilding history the files on disk still look old.
  The tool ends with `git reset --hard HEAD`, but only after both correctness
  checks pass, so a failed rebuild never discards work.
- A rewrite that changes nothing but SHAs still changes every pending commit's
  identity. Say so before rewriting, and never rewrite a commit that is already
  on the remote.
- `git update-index --cacheinfo` refuses to create a new path without `--add`.
- Git configures proxies under `http.proxy`; `gh` reads `HTTPS_PROXY` from the
  environment. One working does not imply the other.
- `git rev-list --objects base..head` is the honest size of the pack, while the
  sum of file sizes is not: the pack also carries trees, commit objects, and
  delta metadata.

## Resources

- [references/diagnosis.md](references/diagnosis.md): how to prove the ceiling,
  how to bisect it safely, and how to read the failure signatures.
- [references/rebuild-playbook.md](references/rebuild-playbook.md): the exact git
  plumbing for splitting a commit, plus the recovery steps when it goes wrong.
- `scripts/pack_size.py`: report the pack bytes git would send for a range.
- `scripts/push_bounded.py`: plan, optionally rebuild, push one commit at a time,
  and verify the outcome.
