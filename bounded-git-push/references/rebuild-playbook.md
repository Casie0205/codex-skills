# Rebuild Playbook

Use this only for commits that exist locally and were never pushed. Rewriting
published history requires explicit user consent.

## Why rebuild instead of squash or split by hand

`git rebase -i` cannot split a commit by file. The plumbing route is
deterministic: construct each commit's tree from blobs that already exist in the
object database, so no file content is ever re-typed and no diff can drift.

## Rebuild one commit into per-file commits

Record the pre-rebuild state before moving anything. The backup ref must point at
the current tip, so create it before the reset:

```bash
git branch bounded-push-backup/main   # points at the current tip
git reset --hard origin/main          # now the base is what the remote has
```

A backup ref costs nothing and is the only recovery path if a later step aborts
halfway.

Then, for each new commit, build the tree from the previous tree plus the files
that belong to that step:

```bash
git read-tree HEAD                       # index := current commit's tree
git update-index --add --cacheinfo 100644,<blob>,<path>
git write-tree                           # -> tree
git commit-tree <tree> -p HEAD -m "<message>"   # -> commit
git reset --soft <commit>                # HEAD moves, index and worktree stay
```

`--add` is required for a path that does not exist in the previous tree,
otherwise `update-index --cacheinfo` refuses it.

Because every blob already exists, this loses nothing: the resulting tree can be
compared byte for byte against the original.

## Verify content identity

```bash
git rev-parse bounded-push-backup/main^{tree}
git rev-parse HEAD^{tree}
```

Equal SHAs mean the final state is identical, including file modes and the
absence or presence of every path. This is a stronger check than reading diffs.

If they differ, stop. Diff the trees to find the missing path:

```bash
git diff bounded-push-backup/main HEAD --stat
```

## Sync the worktree

`read-tree` and `update-index` do not touch the working tree. After the rebuild,
the files on disk still hold their old contents, which makes searches and editors
report stale code even though the commits are correct.

```bash
git reset --hard HEAD
git status --porcelain     # must be empty
```

## Push

Push each commit separately. `git push origin <sha>:refs/heads/<branch>` sends
only the objects that commit needs beyond the remote's current tip.

```bash
for c in $(git rev-list --reverse origin/main..HEAD); do
  git push origin "$c:refs/heads/main" || break
done
```

Pushing a range or the branch name instead of a single SHA lets git combine the
whole range into one request, which defeats the point.

Note that `git reset --hard origin/main` above moves the branch to the base, so
`origin/main..HEAD` is empty until you replay the commits. Read the list of
original SHAs before the reset and drive the replay from that list, not from a
range computed afterwards:

```bash
git rev-list --reverse --topo-order origin/main..bounded-push-backup/main
```

## Recover

- Wrong history, not yet pushed: `git reset --hard bounded-push-backup/main`.
- Probe branch left on the remote: `gh api -X DELETE .../git/refs/heads/<name>`.
- Push partially applied: the remote is at the last successful commit. Re-run
  the loop from `git rev-list --reverse origin/main..HEAD`; already-pushed
  commits produce an empty pack and succeed immediately.
