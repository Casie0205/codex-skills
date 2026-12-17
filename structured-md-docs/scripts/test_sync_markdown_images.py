#!/usr/bin/env python3
"""Tests for sync_markdown_images.py."""

from __future__ import annotations

import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).with_name("sync_markdown_images.py")


def sha256_of(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


class ImageSyncTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.root = Path(self.temp_dir.name)
        self.source_dir = self.root / "src"
        self.doc_dir = self.root / "doc"
        self.source_dir.mkdir()
        self.doc_dir.mkdir()

    def tearDown(self) -> None:
        self.temp_dir.cleanup()

    def make_image(self, name: str, payload: bytes) -> Path:
        path = self.source_dir / name
        path.write_bytes(payload)
        return path

    def write_doc(self, name: str, body: str) -> Path:
        path = self.doc_dir / name
        path.write_text(body, encoding="utf-8")
        return path

    def run_sync(self, document: Path, *extra: str) -> tuple[int, str]:
        process = subprocess.run(
            [sys.executable, str(SCRIPT), str(document), *extra],
            capture_output=True,
            check=False,
            encoding="utf-8",
            text=True,
        )
        return process.returncode, process.stdout + process.stderr

    def manifest(self, document: Path) -> dict:
        path = document.with_name(f"{document.stem}.images.json")
        return json.loads(path.read_text(encoding="utf-8"))

    def test_copies_image_and_records_source_and_hash(self) -> None:
        image = self.make_image("plot.png", b"PNG-BYTES")
        document = self.write_doc(
            "report.md",
            f"# Report\n\n![Trend]({image.as_posix()})\n",
        )
        code, output = self.run_sync(document)
        self.assertEqual(0, code, output)

        assets = self.doc_dir / "report.assets"
        self.assertTrue(assets.is_dir())
        copied = list(assets.iterdir())
        self.assertEqual(1, len(copied))
        self.assertEqual(b"PNG-BYTES", copied[0].read_bytes())

        body = document.read_text(encoding="utf-8")
        self.assertIn(f"![Trend](report.assets/{copied[0].name})", body)
        self.assertNotIn(str(image), body)

        entry = self.manifest(document)["images"][0]
        self.assertEqual(image.as_posix(), entry["sourcePath"])
        self.assertEqual(sha256_of(image), entry["sha256"])
        self.assertEqual(f"report.assets/{copied[0].name}", entry["markdownPath"])

    def test_assets_folder_name_with_space_is_wrapped_in_angle_brackets(self) -> None:
        image = self.make_image("my plot.png", b"PNG")
        document = self.write_doc(
            "my report.md", f"# D\n\n![P](<{image.as_posix()}>)\n"
        )
        code, output = self.run_sync(document)
        self.assertEqual(0, code, output)
        body = document.read_text(encoding="utf-8")
        self.assertIn("](<my report.assets/", body)
        self.assertTrue((self.doc_dir / "my report.assets").is_dir())

    def test_second_run_is_idempotent(self) -> None:
        self.make_image("a.png", b"AAA")
        document = self.write_doc(
            "idem.md",
            f"# D\n\n![A]({(self.source_dir / 'a.png').as_posix()})\n",
        )
        self.assertEqual(0, self.run_sync(document)[0])
        first = document.read_text(encoding="utf-8")
        first_manifest = self.manifest(document)

        code, output = self.run_sync(document)
        self.assertEqual(0, code, output)
        self.assertEqual(first, document.read_text(encoding="utf-8"))
        self.assertEqual(first_manifest, self.manifest(document))

    def test_changed_source_produces_new_copy_and_updated_reference(self) -> None:
        image = self.make_image("plot.png", b"OLD")
        document = self.write_doc("v.md", f"# D\n\n![P]({image.as_posix()})\n")
        self.assertEqual(0, self.run_sync(document)[0])
        first_line = document.read_text(encoding="utf-8").split("![P](")[1]
        first_name = first_line.split(")")[0]

        image.write_bytes(b"NEW")
        self.assertEqual(0, self.run_sync(document)[0])
        body = document.read_text(encoding="utf-8")
        self.assertNotIn(first_name, body)
        self.assertIn(sha256_of(image)[:8], body)
        entry = self.manifest(document)["images"][0]
        self.assertEqual(sha256_of(image), entry["sha256"])

    def test_check_mode_detects_missing_copy_without_writing(self) -> None:
        image = self.make_image("plot.png", b"PNG")
        document = self.write_doc("chk.md", f"# D\n\n![P]({image.as_posix()})\n")
        code, output = self.run_sync(document, "--check")
        self.assertEqual(1, code)
        self.assertIn("not copied yet", output)
        self.assertFalse((self.doc_dir / "chk.assets").exists())
        self.assertFalse(document.with_name("chk.images.json").exists())

    def test_check_mode_passes_after_sync(self) -> None:
        image = self.make_image("plot.png", b"PNG")
        document = self.write_doc("ok.md", f"# D\n\n![P]({image.as_posix()})\n")
        self.assertEqual(0, self.run_sync(document)[0])
        code, output = self.run_sync(document, "--check")
        self.assertEqual(0, code, output)

    def test_check_mode_warns_about_source_drift(self) -> None:
        image = self.make_image("plot.png", b"OLD")
        document = self.write_doc("drift.md", f"# D\n\n![P]({image.as_posix()})\n")
        self.assertEqual(0, self.run_sync(document)[0])
        image.write_bytes(b"NEW")
        code, output = self.run_sync(document, "--check")
        self.assertEqual(0, code, output)
        self.assertIn("source changed since the copy", output)

        code, output = self.run_sync(document)
        self.assertEqual(0, code, output)
        self.assertIn(sha256_of(image)[:8], document.read_text(encoding="utf-8"))

    def test_missing_source_is_reported_and_not_written(self) -> None:
        document = self.write_doc(
            "missing.md", "# D\n\n![P](src/nope.png)\n"
        )
        code, output = self.run_sync(document)
        self.assertEqual(1, code)
        self.assertIn("image source does not exist", output)
        self.assertIn("src/nope.png", document.read_text(encoding="utf-8"))
        self.assertFalse((self.doc_dir / "missing.assets").exists())

    def test_remote_and_code_fence_images_are_ignored(self) -> None:
        document = self.write_doc(
            "ignore.md",
            "# D\n\n"
            "![Remote](https://example.com/a.png)\n\n"
            "```markdown\n![InCode](./nowhere.png)\n```\n",
        )
        code, output = self.run_sync(document)
        self.assertEqual(0, code, output)
        self.assertFalse((self.doc_dir / "ignore.assets").exists())
        self.assertEqual(
            "# D\n\n![Remote](https://example.com/a.png)\n\n"
            "```markdown\n![InCode](./nowhere.png)\n```\n",
            document.read_text(encoding="utf-8"),
        )

    def test_reference_style_image_is_copied(self) -> None:
        image = self.make_image("ref.png", b"REF")
        document = self.write_doc(
            "refdoc.md",
            f"# D\n\n![Diagram][fig]\n\n[fig]: {image.as_posix()}\n",
        )
        code, output = self.run_sync(document)
        self.assertEqual(0, code, output)
        body = document.read_text(encoding="utf-8")
        self.assertIn("[fig]: refdoc.assets/ref-", body)
        self.assertNotIn(str(self.source_dir), body)

    def test_shared_text_and_image_definition_is_left_alone(self) -> None:
        image = self.make_image("shared.png", b"S")
        document = self.write_doc(
            "shared.md",
            f"# D\n\n![I][x]\n\n[text][x]\n\n[x]: {image.as_posix()}\n",
        )
        code, output = self.run_sync(document)
        self.assertEqual(0, code, output)
        self.assertIn("left untouched", output)
        self.assertIn(image.as_posix(), document.read_text(encoding="utf-8"))

    def test_orphan_copy_is_reported_but_kept(self) -> None:
        image = self.make_image("keep.png", b"K")
        document = self.write_doc("orphan.md", f"# D\n\n![P]({image.as_posix()})\n")
        self.assertEqual(0, self.run_sync(document)[0])
        document.write_text("# D\n\nNo images now.\n", encoding="utf-8")

        code, output = self.run_sync(document)
        self.assertEqual(0, code)
        self.assertIn("no longer referenced", output)
        self.assertEqual([], self.manifest(document)["images"])
        self.assertEqual(1, len(list((self.doc_dir / "orphan.assets").iterdir())))

        code, output = self.run_sync(document)
        self.assertEqual(0, code)
        self.assertIn("unreferenced image", output)

    def test_crlf_and_bom_are_preserved(self) -> None:
        image = self.make_image("crlf.png", b"C")
        path = self.doc_dir / "crlf.md"
        body = f"# D\r\n\r\n![P]({image.as_posix()})\r\n"
        path.write_bytes(b"\xef\xbb\xbf" + body.encode("utf-8"))

        code, output = self.run_sync(path)
        self.assertEqual(0, code, output)
        raw = path.read_bytes()
        self.assertTrue(raw.startswith(b"\xef\xbb\xbf"))
        self.assertIn(b"\r\n", raw)
        self.assertNotIn(b"\n\n", raw.replace(b"\r\n", b""))

    def test_unrelated_file_with_same_name_is_not_overwritten(self) -> None:
        image = self.make_image("clash.png", b"NEW")
        assets = self.doc_dir / "clash.assets"
        assets.mkdir()
        name = f"clash-{sha256_of(image)[:8]}.png"
        (assets / name).write_bytes(b"DIFFERENT")

        document = self.write_doc("clash.md", f"# D\n\n![P]({image.as_posix()})\n")
        code, output = self.run_sync(document)
        self.assertEqual(1, code)
        self.assertIn("already uses this name", output)
        self.assertEqual(b"DIFFERENT", (assets / name).read_bytes())


if __name__ == "__main__":
    unittest.main()
