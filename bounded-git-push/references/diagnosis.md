# Diagnosing a Request-Body Cap

The goal is to distinguish three failures that look alike from the terminal:

| Signature | Usual cause | Test |
| --- | --- | --- |
| `HTTP 403` on push, but `ls-remote` works | gateway body cap | tiny push succeeds |
| `403` on `ls-remote` too | token scope or proxy policy | `gh auth status`, proxy check |
| `Could not resolve host` / `wsarecv: forcibly closed` | proxy not applied to this tool | set `HTTPS_PROXY` |

## Step 1: confirm the proxy reaches GitHub

```bash
export HTTPS_PROXY=http://proxy.example:80
export HTTP_PROXY=http://proxy.example:80
git ls-remote --heads origin
```

If this lists refs, the network and credentials are fine and the failure is in
the push body itself.

## Step 2: measure what push would send

```bash
python scripts/pack_size.py origin/main..HEAD
```

`git rev-list --objects` expands the range into every blob, tree, and commit the
remote does not already have. Piping those object IDs into `git pack-objects
--stdout` compresses them the way a push would and reports the pack size.

This is a lower bound, not the exact request body. A real push sends a thin pack
(deltas against objects the remote already has) wrapped in the git protocol,
which adds framing and ref updates. Use the number to compare commits against
each other and against your measured ceiling, and leave a margin rather than
treating it as exact.

A range that looks small by file count can still be large: rewrites of a few
medium text files produce several tree objects and delta candidates. Conversely,
files sharing similar content delta against each other and pack far smaller than
their total size, so never estimate from `ls -l`.

## Step 3: prove the ceiling

Push incompressible data to a throwaway branch and bisect. Incompressible
matters: zeros or a repeated byte pattern compress to almost nothing, so the
pack undershoots the true request size and the experiment reports a ceiling that
does not exist.

```python
import os
open("probe.bin", "wb").write(os.urandom(n))
```

Measure monotonically until one push fails, then bisect between the last success
and the first failure. Record the boundary in bytes. On a typical DLP gateway the
raw body limit and the observed pack boundary differ, because the cap counts the
request body rather than the pack alone; trust the measured boundary.

## Step 4: interpret the failure

- Body capped: small pushes succeed, large ones fail at a stable threshold.
- Content filtering: failures depend on content, not size, and mention a policy
  block. A size-based split will not help.
- Token scope: every push fails, including tiny ones. Check `gh auth status`.

## Step 5: clean up

Delete the probe branch on the remote and locally before doing real work. A
leftover probe ref is not harmless: it makes later size measurements wrong
because those objects are already present.

```bash
gh api -X DELETE repos/<owner>/<repo>/git/refs/heads/<probe>
git branch -D <probe>
```
