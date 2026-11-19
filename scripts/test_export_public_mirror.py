"""Checks for the explicit whitelist and non-overwriting mirror export."""
import importlib.util
import json
import os
import subprocess
import sys
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

spec = importlib.util.spec_from_file_location("mirror_export", Path(__file__).with_name("export_public_mirror.py"))
mirror = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mirror)


class MirrorExportTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name)
        self.source = self.base / "source"
        self.source.mkdir()
        self.dest = self.base / "public"
        self.manifest = {"version": 1, "layout": "private-examples", "public_gitignore": "*.log\n", "files": []}

    def add(self, path, text, source=None):
        source = source or path
        file = self.source / source
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(text, encoding="utf-8")
        self.manifest["files"].append({"path": path, "source": source, "action": "keep"})

    def test_rejects_traversal_and_git_internals(self):
        for value in ("../private.txt", "/absolute", "C:/absolute", "a/../../b", ".git/config", "a\\b"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                mirror.relative(value)

    def test_exports_only_reviewed_sources_and_restores_names(self):
        self.add("report.tex", "safe", "report.example.tex")
        self.add(".gitignore", "private-source-only-rule\n")
        self.add(mirror.MANIFEST, "{}")
        (self.source / "report.tex").write_text("private", encoding="utf-8")
        (self.source / "unreviewed.txt").write_text("private", encoding="utf-8")
        (self.source / ".git").mkdir()
        (self.source / ".git/config").write_text("private", encoding="utf-8")
        with patch.object(mirror, "ROOT", self.source):
            mirror.export(self.dest, self.manifest)
        self.assertEqual((self.dest / "report.tex").read_text(), "safe")
        self.assertEqual((self.dest / ".gitignore").read_text(), "*.log\n")
        self.assertFalse((self.dest / "report.example.tex").exists())
        self.assertFalse((self.dest / "unreviewed.txt").exists())
        self.assertFalse((self.dest / ".git").exists())
        public = mirror.read_manifest(self.dest)
        self.assertEqual(public["layout"], "public")
        self.assertTrue(all(e["source"] == e["path"] for e in public["files"]))

    def test_existing_destination_is_never_overwritten(self):
        self.dest.mkdir()
        sentinel = self.dest / "keep.txt"
        sentinel.write_text("keep", encoding="utf-8")
        with patch.object(mirror, "ROOT", self.source), self.assertRaises(ValueError):
            mirror.export(self.dest, self.manifest)
        self.assertEqual(sentinel.read_text(), "keep")

    def test_missing_source_does_not_create_destination(self):
        self.manifest["files"].append({"path": "missing", "source": "missing", "action": "keep"})
        with patch.object(mirror, "ROOT", self.source), self.assertRaises(ValueError):
            mirror.export(self.dest, self.manifest)
        self.assertFalse(self.dest.exists())

    def test_nested_destination_is_rejected(self):
        with patch.object(mirror, "ROOT", self.source), self.assertRaises(ValueError):
            mirror.export(self.source / "nested", self.manifest)

    def test_audit_rejects_private_text_and_omitted_originals(self):
        self.add("note.md", "private-marker")
        with self.assertRaisesRegex(ValueError, "Private audit term"):
            mirror.audit(self.source, self.manifest, {"terms": ["private-marker"]})
        self.manifest["files"].append({"path": "note.md", "action": "omit"})
        with self.assertRaisesRegex(ValueError, "Excluded original"):
            mirror.audit(self.source, self.manifest, {})

    def test_audit_also_checks_inline_desk_numbers(self):
        self.add("note.md", "桌号" + " " + "12")
        with self.assertRaisesRegex(ValueError, "Filled desk number"):
            mirror.audit(self.source, self.manifest, {})

    def test_initial_commit_has_fresh_history_and_neutral_identity(self):
        self.add("note.md", "public content")
        self.add(".gitignore", "*.log\n")
        self.add(mirror.MANIFEST, "{}")
        (self.source / mirror.MANIFEST).write_text(json.dumps(self.manifest), encoding="utf-8")
        (self.source / ".git").mkdir()
        (self.source / ".git/private-ref").write_text("private history", encoding="utf-8")
        with patch.object(mirror, "ROOT", self.source), patch.object(sys, "argv", ["export", "--dest", str(self.dest), "--init-git"]), patch.dict(os.environ, {"GIT_AUTHOR_NAME": "private-marker", "GIT_AUTHOR_EMAIL": "private@example.invalid"}):
            mirror.main()
        def git(*args):
            return subprocess.check_output(["git", "-C", str(self.dest), *args]).decode().strip()
        self.assertEqual(git("rev-list", "--all", "--count"), "1")
        self.assertEqual(git("log", "-1", "--format=%an <%ae>"), "Physics Lab Examples <examples@example.invalid>")
        self.assertEqual(git("remote"), "")
        self.assertFalse((self.dest / ".git/private-ref").exists())


if __name__ == "__main__":
    unittest.main()
