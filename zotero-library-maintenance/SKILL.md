---
name: zotero-library-maintenance
description: Safely audit and maintain the user's local Zotero 9 library with the official read-only API and the token-protected Codex Zotero Write API. Use when Codex needs to create, rename, or move collections; classify literature by content instead of dissertation chapters; enforce a maximum two-level collection hierarchy and exactly one leaf collection per active top-level object; identify and verify duplicates; merge duplicates while preserving citations, notes, attachments, tags, collections, and relations; inspect recoverable Trash; or audit the library after writes on this Windows machine.
---

# Zotero Library Maintenance

Use this skill for structural or duplicate-related writes. Use `zotero:Zotero` alongside it for ordinary search, inventory, BibTeX, citations, indexed full text, and connector imports.

Read [references/write-api.md](references/write-api.md) before performing a write, installing/updating the local extension, or auditing duplicates.

## Safety boundaries

- Start with live API evidence. Do not infer the current library from an old report.
- Never modify Zotero's built-in `/api/`, `zotero.sqlite`, or profile files to write library data.
- Treat writes as authorized only when the user explicitly asks to reorganize, merge, import, or otherwise change the library.
- Never permanently delete items or empty Trash. Use Zotero's native duplicate merge so replaced records remain recoverable and citation links remain resolvable.
- Do not delete collections unless the user explicitly requests it. Removing an item from a collection must not delete the item.
- Do not retrieve attachment files or full text unless the user asks for them. File hashes and attachment metadata may be used for duplicate safety checks.
- Keep tokens and personal metadata out of Git and OneDrive. Put snapshots and run artifacts under `%LOCALAPPDATA%\CodexZoteroWriteAPI`.

## Readiness

1. Read the maintenance workspace's `AGENTS.md` and relevant root documentation.
2. Run the official Zotero helper `status --json`; require the local API and connector to be online.
3. Run the maintenance client's `status`; require the expected plugin version and capability before writing.
4. Confirm `deletionEnabled: false`. For duplicate work, also require `merge_duplicate_items` and `mergeUsesRecoverableTrash: true`.
5. If the extension must be updated, test and build it, commit code changes, then ask the user to install the returned XPI through Zotero's Add-ons UI and restart. Verify `/status` after restart.

## Two-stage write rule

For every write:

1. Capture current objects and relevant collection membership.
2. Create a preview plan without writing.
3. Check every `changedItemKey`, before/after field value, target collection, recoverable-trash target, and child-item warning.
4. Apply only the reviewed `planID` with the fixed confirmation word.
5. Re-read the affected objects immediately. Stop on `PLAN_STALE`, missing objects, unexpected collection unions, or attachment-state errors.
6. Confirm the JSONL audit event was appended.

Plans expire and are one-use. Regenerate rather than retrying stale or partially understood plans.

## Content-based hierarchy

- Classify from title, abstract, tags, item type, and verified subject characteristics.
- Do not use old containers such as “博士论文第 n 章” as semantic evidence.
- Prefer a small content-oriented root taxonomy with descriptive leaf collections.
- Limit the collection hierarchy to two levels: count top-level collections as level 1 and their direct children as level 2.
- Never create or move a collection to level 3 or deeper. Resolve the live parent chain before previewing a plan and reject any after-state that exceeds two levels.
- Assign every active top-level bibliographic item, standalone attachment, and standalone note to exactly one target leaf collection.
- Use the sequence `prepare -> review/add -> verify -> cleanup old memberships -> verify`.
- Generate old-membership cleanup only after every target assignment has been verified live.
- After cleanup, report every zero-membership or multi-membership violation. Resolve ambiguous items by their defining technical contribution, not merely broad domain overlap.

## Duplicate workflow

1. Read active top-level items and Trash. Recognize prior native merges by `dc:replaces`; do not treat recoverable replaced items as active duplicates.
2. Detect candidates using Zotero's DOI, book ISBN, and normalized-title logic with creator and year checks.
3. For each active group, compare item type, full title, creators, date, DOI/ISBN, publication/report/standard fields, collections, tags, notes, and child attachments.
4. Verify the correct master against a primary publisher, standards body, or institutional source. Do not choose solely by the newest Zotero record.
5. Merge one group per plan. Keep the semantically correct item type and use explicitly previewed field overrides only when the source supports them.
6. Accept that Zotero may move, merge, or trash equivalent attachments. The preview lists candidates, not guaranteed surviving child keys.
7. After each merge, verify:
   - the master is active and has the intended item type and fields;
   - the replaced top-level keys are in recoverable Trash;
   - `dc:replaces` points to replaced records;
   - notes and non-equivalent attachments remain under the master;
   - the master belongs to exactly one content leaf collection.
8. Re-run the whole-library duplicate and unique-membership audit. A successful result has zero active duplicate groups and zero membership violations.

## Citation integrity

- Preserve live Zotero citation fields in Word documents (`ZOTERO_ITEM` and `ZOTERO_BIBL`).
- Prefer native Zotero merge over deleting a duplicate record, because documents may reference either item key.
- When matching a cited item, title search can be more reliable than DOI search; confirm title, author, and year because duplicates and incomplete DOI fields occur.

## Report

Return exact counts for active top-level objects, bibliographic items, standalone attachments, standalone notes, collections, remaining duplicate groups, membership violations, and Trash. Name each retained master and replaced key for duplicate work, state whether attachments or notes were merged/moved/trashed, and provide the audit-log and run-artifact paths. Distinguish total Trash size from the number newly added by the current run.
