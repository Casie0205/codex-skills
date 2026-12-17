#!/usr/bin/env python3
"""Copy referenced Markdown images into a document-local assets folder.

The document keeps relative image paths that render in any preview environment. Each
copy is recorded in a JSON manifest together with the original source path and
SHA-256, so the image can be verified, refreshed, or replaced later.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

FENCE_RE = re.compile(r"^ {0,3}(`{3,}|~{3,})(.*)$")
IMAGE_INLINE_RE = re.compile(
    r"!\[([^\]]*)\]\(\s*(<[^>]+>|[^)\s]+)((?:\s+(?:\"[^\"]*\"|'[^']*'))?)\s*\)"
)
IMAGE_REFERENCE_RE = re.compile(r"!\[([^\]]*)\]\[([^\]]*)\]")
PLAIN_REFERENCE_RE = re.compile(r"(?<!!)\[([^\]]+)\]\[([^\]]*)\]")
REFERENCE_DEFINITION_RE = re.compile(
    r"^ {0,3}\[([^\]]+)\]:[ \t]*(<[^>]+>|\S+)(.*)$"
)
REMOTE_TARGET_RE = re.compile(r"^(?:https?|mailto|tel|ftp|data):", re.I)
WINDOWS_ABSOLUTE_RE = re.compile(r"^(?:[A-Za-z]:[\\/]|\\\\)")
UNSAFE_NAME_RE = re.compile(r"[\\/:*?\"<>|\s]+")
MARKDOWN_SUFFIXES = {".md", ".markdown"}
MANIFEST_VERSION = 1
DEFAULT_ASSETS_SUFFIX = ".assets"


class SyncError(Exception):
    """Condition that prevents writing a consistent result."""


@dataclass(frozen=True)
class ImageReference:
    """One image syntax occurrence in the document."""

    line: int
    kind: str  # "inline" or "definition"
    alt: str
    target: str
    title: str
    label: str = ""
    start: int = 0
    end: int = 0


@dataclass(frozen=True)
class ImageEntry:
    markdown_path: str
    source_path: str
    source_reference: str
    sha256: str
    size: int


def build_code_mask(lines: list[str]) -> list[bool]:
    """Mark fenced code lines so image syntax inside them is ignored."""
    mask = [False] * len(lines)
    active: tuple[str, int] | None = None

    for index, raw in enumerate(lines):
        if active is None:
            match = FENCE_RE.match(raw)
            if not match:
                continue
            marker = match.group(1)
            active = (marker[0], len(marker))
            mask[index] = True
            continue

        mask[index] = True
        marker_char, marker_length = active
        if re.match(
            rf"^ {{0,3}}{re.escape(marker_char)}{{{marker_length},}}[ \t]*$", raw
        ):
            active = None
    return mask


def normalize_label(label: str) -> str:
    return re.sub(r"\s+", " ", label).strip().casefold()


def reference_definitions(
    lines: list[str], code_mask: list[bool]
) -> dict[str, tuple[int, str, str]]:
    """Map a normalized label to (line index, target, trailing title text)."""
    definitions: dict[str, tuple[int, str, str]] = {}
    for index, raw in enumerate(lines):
        if code_mask[index]:
            continue
        match = REFERENCE_DEFINITION_RE.match(raw)
        if not match:
            continue
        definitions.setdefault(
            normalize_label(match.group(1)),
            (index, match.group(2), match.group(3)),
        )
    return definitions


def scan_images(
    lines: list[str], code_mask: list[bool]
) -> tuple[list[ImageReference], list[str]]:
    """Collect image targets plus warnings about syntax that is left untouched."""
    references: list[ImageReference] = []
    warnings: list[str] = []

    for index, raw in enumerate(lines):
        if code_mask[index]:
            continue
        for match in IMAGE_INLINE_RE.finditer(raw):
            references.append(
                ImageReference(
                    line=index,
                    kind="inline",
                    alt=match.group(1),
                    target=match.group(2),
                    title=match.group(3) or "",
                    start=match.start(),
                    end=match.end(),
                )
            )

    definitions = reference_definitions(lines, code_mask)
    text_link_labels: set[str] = set()
    image_labels: dict[str, str] = {}
    for index, raw in enumerate(lines):
        if code_mask[index]:
            continue
        text_link_labels.update(
            normalize_label(match.group(2) or match.group(1))
            for match in PLAIN_REFERENCE_RE.finditer(raw)
        )
        for match in IMAGE_REFERENCE_RE.finditer(raw):
            label = normalize_label(match.group(2) or match.group(1))
            image_labels.setdefault(label, match.group(1))

    for label, alt in image_labels.items():
        if label not in definitions:
            warnings.append(
                f"image reference has no definition and is ignored: {label}"
            )
            continue
        if label in text_link_labels:
            warnings.append(
                "reference definition is shared by a text link and an image; "
                f"left untouched: {label}"
            )
            continue
        line_index, target, trailing = definitions[label]
        references.append(
            ImageReference(
                line=line_index,
                kind="definition",
                alt=alt,
                target=target,
                title=trailing,
                label=label,
                start=0,
                end=len(lines[line_index].rstrip()),
            )
        )
    return references, warnings


def is_remote(target: str) -> bool:
    return bool(REMOTE_TARGET_RE.match(target.strip("<>")))


def resolve_target(document: Path, target: str) -> Path:
    decoded = target.strip("<>")
    if WINDOWS_ABSOLUTE_RE.match(decoded):
        return Path(decoded)
    candidate = Path(decoded)
    if candidate.is_absolute():
        return candidate
    return document.parent / candidate


def hash_file(path: Path) -> tuple[str, int]:
    digest = hashlib.sha256()
    size = 0
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
            size += len(chunk)
    return digest.hexdigest(), size


def safe_stem(name: str) -> str:
    return UNSAFE_NAME_RE.sub("-", name).strip("-._") or "image"


def posix_relative(path: Path, start: Path) -> str:
    return path.relative_to(start).as_posix()


def read_document(path: Path) -> tuple[str, bool, str]:
    """Return text, BOM flag, and the dominant newline sequence."""
    raw = path.read_bytes()
    bom = raw.startswith(b"\xef\xbb\xbf")
    text = raw.decode("utf-8-sig")
    newline = "\r\n" if "\r\n" in text else "\n"
    return text, bom, newline


def load_manifest(path: Path) -> dict[str, ImageEntry]:
    """Read the manifest keyed by managed relative path; empty when absent."""
    if not path.is_file():
        return {}
    try:
        payload = json.loads(path.read_text(encoding="utf-8-sig"))
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        raise SyncError(f"cannot read manifest {path}: {error}") from error

    entries: dict[str, ImageEntry] = {}
    for item in payload.get("images", []):
        try:
            entry = ImageEntry(
                markdown_path=str(item["markdownPath"]),
                source_path=str(item.get("sourcePath", "")),
                source_reference=str(item.get("sourceReference", "")),
                sha256=str(item["sha256"]),
                size=int(item.get("size", 0)),
            )
        except (KeyError, TypeError, ValueError) as error:
            raise SyncError(f"malformed manifest entry in {path}: {error}") from error
        entries[entry.markdown_path] = entry
    return entries


def write_manifest(path: Path, document: Path, entries: Iterable[ImageEntry]) -> None:
    payload = {
        "schemaVersion": MANIFEST_VERSION,
        "document": document.name,
        "images": [
            {
                "markdownPath": entry.markdown_path,
                "sourcePath": entry.source_path,
                "sourceReference": entry.source_reference,
                "sha256": entry.sha256,
                "size": entry.size,
            }
            for entry in sorted(entries, key=lambda item: item.markdown_path)
        ],
    }
    path.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )


def render_reference(reference: ImageReference, target: str) -> str:
    rendered = f"<{target}>" if re.search(r"[\s()]", target) else target
    if reference.kind == "inline":
        return f"![{reference.alt}]({rendered}{reference.title})"
    return f"[{reference.label}]: {rendered}{reference.title}"


class ImageSync:
    """Synchronize the images of one Markdown document."""

    def __init__(self, document: Path, check_only: bool) -> None:
        self.document = document
        self.check_only = check_only
        self.directory = document.parent
        self.assets_dir = self.directory / f"{document.stem}{DEFAULT_ASSETS_SUFFIX}"
        self.manifest_path = self.directory / f"{document.stem}.images.json"
        self.errors: list[str] = []
        self.warnings: list[str] = []
        self._claimed: dict[str, str] = {}
        # Pending copies are written only after every reference has been validated.
        self._pending: dict[Path, Path] = {}

    def run(self) -> int:
        try:
            text, bom, newline = read_document(self.document)
        except (UnicodeDecodeError, OSError) as error:
            print(f"ERROR  cannot read {self.document}: {error}")
            return 1

        lines = text.splitlines()
        code_mask = build_code_mask(lines)
        references, warnings = scan_images(lines, code_mask)
        self.warnings.extend(warnings)

        try:
            manifest = load_manifest(self.manifest_path)
        except SyncError as error:
            print(f"ERROR  {error}")
            return 1

        replacements: dict[tuple[int, int], str] = {}
        entries: list[ImageEntry] = []
        seen: set[str] = set()

        for reference in references:
            target = reference.target.strip("<>")
            if not target or is_remote(target):
                continue
            entry = self.sync_one(reference, target, manifest, seen)
            if entry is None:
                continue
            if entry.markdown_path not in seen:
                entries.append(entry)
                seen.add(entry.markdown_path)
            new_target = entry.markdown_path
            if new_target != target:
                replacements[(reference.line, reference.start)] = new_target

        self.report_orphans(entries, manifest)
        self.report_dropped(entries, manifest)

        if self.check_only:
            self.print_findings()
            return 1 if self.errors else 0

        if self.errors:
            self.print_findings()
            print("Aborted: no files were written.")
            return 1

        self.flush_copies()
        self.apply_replacements(lines, references, replacements, bom, newline)
        if entries or self.manifest_path.is_file():
            write_manifest(self.manifest_path, self.document, entries)

        self.print_findings()
        print(
            f"Synchronized {self.document.name}: {len(entries)} image(s) recorded, "
            f"{len(replacements)} reference(s) rewritten"
        )
        return 0

    def sync_one(
        self,
        reference: ImageReference,
        target: str,
        manifest: dict[str, ImageEntry],
        seen: set[str],
    ) -> ImageEntry | None:
        position = f"{self.document.name}:{reference.line + 1}"
        resolved = resolve_target(self.document, target)
        try:
            inside = resolved.relative_to(self.assets_dir)
        except ValueError:
            inside = None

        if inside is not None:
            return self.adopt_existing(reference, target, resolved, position, manifest)
        return self.copy_source(reference, target, resolved, position)

    def adopt_existing(
        self,
        reference: ImageReference,
        target: str,
        copy_path: Path,
        position: str,
        manifest: dict[str, ImageEntry],
    ) -> ImageEntry | None:
        """Handle a reference that already points inside the assets folder."""
        markdown_path = posix_relative(copy_path, self.directory)
        previous = manifest.get(markdown_path)

        if not copy_path.is_file():
            if previous is None or not previous.source_path:
                self.errors.append(
                    f"{position} managed image is missing and no source is recorded: "
                    f"{markdown_path}"
                )
                return None
            return self.copy_source(
                reference, previous.source_path, Path(previous.source_path), position
            )

        sha256, size = hash_file(copy_path)
        if previous is not None and previous.sha256 != sha256:
            self.errors.append(
                f"{position} copied image no longer matches the manifest: "
                f"{markdown_path}"
            )
            return ImageEntry(
                markdown_path=markdown_path,
                source_path=previous.source_path,
                source_reference=previous.source_reference,
                sha256=sha256,
                size=size,
            )

        if previous is not None and previous.source_path:
            source = Path(previous.source_path)
            if source.is_file():
                source_sha256, _ = hash_file(source)
                if source_sha256 != sha256:
                    if self.check_only:
                        self.warnings.append(
                            f"{position} source changed since the copy; rerun "
                            f"without --check to refresh: {source}"
                        )
                        return ImageEntry(
                            markdown_path=markdown_path,
                            source_path=previous.source_path,
                            source_reference=previous.source_reference,
                            sha256=sha256,
                            size=size,
                        )
                    return self.copy_source(
                        reference,
                        previous.source_reference or previous.source_path,
                        source,
                        position,
                    )
            elif self.check_only:
                self.warnings.append(
                    f"{position} recorded source is missing, keeping the copy: "
                    f"{previous.source_path}"
                )

        return ImageEntry(
            markdown_path=markdown_path,
            source_path=previous.source_path if previous else "",
            source_reference=(
                previous.source_reference if previous else reference.target
            ),
            sha256=sha256,
            size=size,
        )

    def copy_source(
        self,
        reference: ImageReference,
        source_reference: str,
        source: Path,
        position: str,
    ) -> ImageEntry | None:
        if not source.is_file():
            self.errors.append(
                f"{position} image source does not exist: {source_reference}"
            )
            return None

        sha256, size = hash_file(source)
        markdown_path = self.destination_name(source, sha256, position)
        if markdown_path is None:
            return None
        copy_path = self.directory / markdown_path

        if copy_path.is_file():
            copied_sha256, copied_size = hash_file(copy_path)
            if copied_sha256 != sha256:
                self.errors.append(
                    f"{position} an unrelated file already uses this name: "
                    f"{markdown_path}"
                )
                return None
            if self.check_only and markdown_path != reference.target.strip("<>"):
                self.warnings.append(
                    f"{position} reference not yet updated to the managed copy: "
                    f"{markdown_path}"
                )
            return ImageEntry(
                markdown_path=markdown_path,
                source_path=source.as_posix(),
                source_reference=source_reference,
                sha256=copied_sha256,
                size=copied_size,
            )

        if self.check_only:
            self.errors.append(
                f"{position} image is not copied yet; run the script without --check "
                f"to create {markdown_path}"
            )
            return None

        self._pending[copy_path] = source
        return ImageEntry(
            markdown_path=markdown_path,
            source_path=source.as_posix(),
            source_reference=source_reference,
            sha256=sha256,
            size=size,
        )

    def flush_copies(self) -> None:
        """Write staged copies once validation is complete."""
        if not self._pending:
            return
        self.assets_dir.mkdir(parents=True, exist_ok=True)
        for copy_path, source in self._pending.items():
            copy_path.write_bytes(source.read_bytes())

    def destination_name(
        self, source: Path, sha256: str, position: str
    ) -> str | None:
        """Content-addressed name: stable for identical bytes, new for new content."""
        suffix = source.suffix.lower() or ".png"
        stem = safe_stem(source.stem)
        for width in (8, 16, 32):
            name = f"{stem}-{sha256[:width]}{suffix}"
            owner = self._claimed.get(name)
            if owner is None or owner == sha256:
                self._claimed[name] = sha256
                return f"{self.assets_dir.name}/{name}"
        self.errors.append(
            f"{position} cannot assign a unique copy name for: {source.name}"
        )
        return None

    def apply_replacements(
        self,
        lines: list[str],
        references: list[ImageReference],
        replacements: dict[tuple[int, int], str],
        bom: bool,
        newline: str,
    ) -> None:
        if not replacements:
            return
        by_line: dict[int, list[ImageReference]] = {}
        for reference in references:
            if (reference.line, reference.start) in replacements:
                by_line.setdefault(reference.line, []).append(reference)

        for line_index, items in by_line.items():
            raw = lines[line_index]
            for reference in sorted(items, key=lambda item: item.start, reverse=True):
                target = replacements[(reference.line, reference.start)]
                rendered = render_reference(reference, target)
                lines[line_index] = (
                    raw[: reference.start] + rendered + raw[reference.end :]
                )
                raw = lines[line_index]

        body = newline.join(lines) + newline
        self.document.write_bytes(
            (b"\xef\xbb\xbf" if bom else b"") + body.encode("utf-8")
        )

    def report_orphans(
        self, entries: list[ImageEntry], manifest: dict[str, ImageEntry]
    ) -> None:
        if not self.assets_dir.is_dir():
            return
        referenced = {entry.markdown_path for entry in entries}
        for path in sorted(self.assets_dir.iterdir()):
            if not path.is_file():
                continue
            relative = posix_relative(path, self.directory)
            if relative in referenced or relative in manifest:
                continue
            self.warnings.append(f"unreferenced image in assets folder: {relative}")

    def report_dropped(
        self, entries: list[ImageEntry], manifest: dict[str, ImageEntry]
    ) -> None:
        current = {entry.markdown_path for entry in entries}
        for markdown_path in sorted(set(manifest) - current):
            self.warnings.append(
                f"manifest entry no longer referenced and will be removed: "
                f"{markdown_path}"
            )

    def print_findings(self) -> None:
        for message in self.errors:
            print(f"ERROR   {message}")
        for message in self.warnings:
            print(f"WARNING {message}")


def parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Copy referenced images into <document>.assets/ and record their source "
            "path and SHA-256 in <document>.images.json."
        )
    )
    parser.add_argument("documents", nargs="+", help="Markdown file(s) to process")
    parser.add_argument(
        "--check",
        action="store_true",
        help="Verify copies and manifest hashes without writing files",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(sys.argv[1:] if argv is None else argv)
    exit_code = 0
    for raw_document in args.documents:
        document = Path(raw_document).expanduser().resolve()
        if not document.is_file():
            print(f"ERROR   document does not exist: {document}")
            exit_code = 1
            continue
        if document.suffix.lower() not in MARKDOWN_SUFFIXES:
            print(f"ERROR   not a Markdown file: {document}")
            exit_code = 1
            continue
        exit_code = max(exit_code, ImageSync(document, args.check).run())
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
