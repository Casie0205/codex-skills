# Local Zotero maintenance reference

## Paths

- Workspace: Set the session variable `$env:ZOTERO_MAINTENANCE_HOME` to the local Codex Zotero Write API project root. This separate project supplies the client, extension and tools.
- Official Zotero helper: Locate `scripts/zotero.py` in the active Zotero plugin skill and set `$env:ZOTERO_HELPER` to its absolute path.
- Maintenance client: `client/zotero_write_api.py` relative to the workspace
- Plan examples: `examples/`
- Protocol documentation: `docs/API.md`
- Build output: `%LOCALAPPDATA%\CodexZoteroWriteAPI\build`
- Run artifacts: `%LOCALAPPDATA%\CodexZoteroWriteAPI\reorganization` and `%LOCALAPPDATA%\CodexZoteroWriteAPI\duplicates`
- Audit log: `codex-zotero-write-api-audit.jsonl` in the configured Zotero data directory

## Readiness commands

Check both paths before running the maintenance client.

```powershell
if (-not (Test-Path -LiteralPath "$env:ZOTERO_HELPER" -PathType Leaf)) { throw "Set ZOTERO_HELPER" }
if (-not (Test-Path -LiteralPath "$env:ZOTERO_MAINTENANCE_HOME" -PathType Container)) { throw "Set ZOTERO_MAINTENANCE_HOME" }
Set-Location -LiteralPath $env:ZOTERO_MAINTENANCE_HOME
python "$env:ZOTERO_HELPER" status --json
python .\client\zotero_write_api.py status
```

Expected maintenance status includes:

```text
deletionEnabled: false
mergeUsesRecoverableTrash: true
capabilities: ... merge_duplicate_items
```

## Plan and apply

```powershell
python .\client\zotero_write_api.py plan --file '<absolute-plan.json>'
python .\client\zotero_write_api.py apply --plan-id '<reviewed-plan-id>' --yes
```

Supported plan operations:

- `create_collection`
- `update_collection`
- `add_items`
- `remove_items`
- `merge_items`

`merge_items` must be the only operation in its plan. Required fields are `masterItemKey` and `otherItemKeys`; optional `fieldOverrides` accepts only the documented bibliographic fields. Never add deletion or trash-emptying semantics.

## Reorganization workflow

```powershell
python .\tools\plan_library_reorganization.py prepare ...
python .\tools\plan_library_reorganization.py supplement ...
python .\tools\plan_library_reorganization.py cleanup ...
python .\tools\plan_library_reorganization.py verify ...
```

Read each subcommand's `--help` and existing run metadata before supplying paths. Preserve the same timestamped run directory across related stages. `cleanup` must refuse to generate a plan until target membership is fully verified.

## Duplicate evidence checklist

For each group, record:

- candidate and master Zotero item keys;
- item types, titles, creators, dates, DOI/ISBN;
- publication, report, or standard identifiers;
- collection keys and child keys;
- file hashes for file attachments;
- primary-source URL and selection rationale;
- exact field overrides, if any.

Preview must expose `before` and `after` for overrides, `trashedTopLevelItemKeys`, `recoverableTrash: true`, and `childResolution: native_at_apply`. Treat `possibleTrashedAttachmentItemKeys` as candidates, not a deterministic result.

## Failure gates

- `ITEMS_NOT_ZOTERO_DUPLICATES`: stop; do not force a merge.
- `ATTACHMENT_STATE_UNAVAILABLE`: stop; repair or re-read the attachment state before a new plan.
- `PLAN_STALE`: the plan is consumed; create a fresh preview.
- Wrong master type or unsupported override: correct the evidence/plan rather than bypassing validation.
- Missing write capability after restart: reinstall the built XPI manually and verify status again.

## Extension update

```powershell
.\tools\test.ps1
.\tools\build.ps1
.\tools\install.ps1 -PrepareManualInstall
```

Tell the user to use `工具 -> 附加组件 -> 齿轮 -> 从文件安装附加组件`, select the returned XPI, and restart Zotero. Do not automate Zotero's Windows UI when the user prefers manual steps.

## Post-write audit

Re-read live data and verify:

- active top-level count split into bibliographic items, standalone attachments, and standalone notes;
- every active top-level object has exactly one collection;
- remaining active duplicate group count is zero when full cleanup was requested;
- each master has expected `dc:replaces` relations;
- replaced records are `deleted: true` in recoverable Trash;
- active child attachments/notes have the intended `parentItem`;
- collection count and hierarchy remain expected;
- audit-log entries exist for every applied plan.
