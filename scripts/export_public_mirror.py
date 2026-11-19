#!/usr/bin/env python3
"""Export the reviewed file manifest into a new repository, without old history.

python scripts/export_public_mirror.py --dest ../physics-public --dry-run
python scripts/export_public_mirror.py --dest ../physics-public --init-git
python scripts/export_public_mirror.py --dest ../physics-public --audit-only

PDF checks require pypdf and Pillow (requirements-public.txt). A private audit
file may supply additional `terms` and `image_hashes`; it is never exported.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
from collections import Counter
from pathlib import Path, PurePosixPath

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = "docs/public-mirror-manifest.json"
TEXT = {".md", ".tex", ".py", ".cjs", ".json", ".csv", ".yaml", ".yml",
        ".txt", ".svg", ".css", ".ipynb"}
IDENTITY = re.compile(r"\\newcommand\{\\(?:teacher|studentName|studentID|className|tableID|tableNo)\}\{([^{}]*)\}")
HOME = re.compile(r"[A-Za-z]:[\\/]+Users[\\/]+[^\s/\\)\"']+", re.I)


def relative(value: str) -> Path:
    path = PurePosixPath(value)
    if not value or path.is_absolute() or ".." in path.parts or "\\" in value or ":" in value:
        raise ValueError(f"Unsafe manifest path: {value!r}")
    if any(part.lower() == ".git" for part in path.parts):
        raise ValueError("Git internals are never exported")
    return Path(*path.parts)


def file_at(root: Path, value: str) -> Path:
    path = root / relative(value)
    if not path.resolve().is_relative_to(root.resolve()):
        raise ValueError(f"Path leaves source directory: {value}")
    if any(p.is_symlink() for p in (path, *path.parents) if p != root.parent):
        raise ValueError(f"Symlinks are not exported: {value}")
    return path


def read_manifest(root: Path) -> dict:
    manifest = json.loads((root / MANIFEST).read_text(encoding="utf-8"))
    if manifest["version"] != 1 or manifest["layout"] not in {"private-examples", "public"}:
        raise ValueError("Unsupported manifest version or layout")
    targets = set()
    for entry in manifest["files"]:
        relative(entry["path"])
        if entry["path"] in targets:
            raise ValueError(f"Duplicate export target: {entry['path']}")
        targets.add(entry["path"])
        if entry["action"] not in {"keep", "example", "omit", "add"}:
            raise ValueError("Unknown export action")
        if entry["action"] != "omit":
            relative(entry["source"])
    return manifest


def audit(root: Path, manifest: dict, private: dict) -> dict:
    from pypdf import PdfReader

    terms = private.get("terms", [])
    image_hashes = set(private.get("image_hashes", []))
    counts = Counter()
    failures = []
    for entry in manifest["files"]:
        path = file_at(root, entry["path"])
        if entry["action"] == "omit":
            if path.exists():
                failures.append(f"Excluded original present: {entry['path']}")
            continue
        if not path.is_file():
            failures.append(f"Missing file: {entry['path']}")
            continue
        counts["files"] += 1
        if entry.get("category") == "teaching_material":
            counts["unchanged_teaching_materials"] += 1
            continue  # User explicitly keeps these course materials unchanged.
        text = ""
        if path.suffix.lower() in TEXT or path.name == ".gitignore":
            text = path.read_text(encoding="utf-8-sig")
        elif path.suffix.lower() == ".pdf":
            reader = PdfReader(path)
            text = "\n".join(page.extract_text() or "" for page in reader.pages)
            text += str(reader.metadata or {})
            if reader.xmp_metadata:
                text += str(reader.xmp_metadata.stream.get_data())
            if reader.attachments:
                failures.append(f"Unexpected PDF attachments: {entry['path']}")
            for page in reader.pages:
                if image_hashes:
                    for embedded in page.images:
                        pixels = embedded.image.convert("RGB")
                        digest = hashlib.sha256(pixels.tobytes()).hexdigest()
                        if digest in image_hashes:
                            failures.append(f"Private image embedded in PDF: {entry['path']}")
            counts["pdfs"] += 1
        if HOME.search(text):
            failures.append(f"Personal home directory: {entry['path']}")
        if "templates" not in path.parts and re.search(r"桌号\s*[:：]?\s*\d+", text):
            failures.append(f"Filled desk number: {entry['path']}")
        if any(term.casefold() in text.casefold() for term in terms if term):
            # Never print the actual private search term.
            failures.append(f"Private audit term: {entry['path']}")
        if path.suffix == ".tex" and "templates" not in path.parts:
            if any(match.group(1).strip() for match in IDENTITY.finditer(text)):
                failures.append(f"Filled identity field: {entry['path']}")
        if path.suffix.lower() in {".jpg", ".jpeg"} or path.name == "signature.png":
            failures.append(f"Original photo/signature: {entry['path']}")
    if failures:
        raise ValueError("Audit failed:\n" + "\n".join(failures))
    return dict(counts)


def export(dest: Path, manifest: dict) -> None:
    if dest.exists() and any(dest.iterdir()):
        raise ValueError("Destination must be absent or empty; nothing was overwritten")
    if dest == ROOT or dest.is_relative_to(ROOT) or ROOT.is_relative_to(dest):
        raise ValueError("Destination must be separate from the source repository")
    # Validate all sources before creating the destination.
    for entry in manifest["files"]:
        if entry["action"] != "omit":
            source = file_at(ROOT, entry["source"])
            if not source.is_file():
                raise ValueError(f"Missing reviewed source: {entry['source']}")
    dest.mkdir(parents=True, exist_ok=True)
    public_manifest = json.loads(json.dumps(manifest))
    public_manifest["layout"] = "public"
    for entry, public_entry in zip(manifest["files"], public_manifest["files"]):
        if entry["action"] == "omit":
            continue
        target = file_at(dest, entry["path"])
        target.parent.mkdir(parents=True, exist_ok=True)
        if entry["path"] == ".gitignore":
            target.write_text(manifest["public_gitignore"], encoding="utf-8")
        else:
            shutil.copy2(file_at(ROOT, entry["source"]), target)
        public_entry["source"] = entry["path"]
    (dest / MANIFEST).write_text(json.dumps(public_manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--dest", type=Path, required=True)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--dry-run", action="store_true")
    mode.add_argument("--audit-only", action="store_true")
    parser.add_argument("--init-git", action="store_true")
    parser.add_argument("--private-audit", type=Path)
    args = parser.parse_args()
    dest = args.dest.resolve()
    manifest = read_manifest(ROOT)
    private = json.loads(args.private_audit.read_text(encoding="utf-8")) if args.private_audit else {}
    if args.dry_run:
        for entry in manifest["files"]:
            if entry["action"] != "omit" and not file_at(ROOT, entry["source"]).is_file():
                raise ValueError(f"Missing reviewed source: {entry['source']}")
        print(json.dumps(dict(Counter(entry["action"] for entry in manifest["files"])), ensure_ascii=False))
        return
    if args.audit_only:
        manifest = read_manifest(dest)
    else:
        export(dest, manifest)
        manifest = read_manifest(dest)
    print(json.dumps(audit(dest, manifest, private), ensure_ascii=False))
    if args.init_git:
        if args.audit_only or (dest / ".git").exists():
            raise ValueError("Git initialization requires a fresh, audited export")
        git_env = os.environ.copy()
        for key in ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_OBJECT_DIRECTORY",
                    "GIT_ALTERNATE_OBJECT_DIRECTORIES"):
            git_env.pop(key, None)
        for role in ("AUTHOR", "COMMITTER"):
            git_env[f"GIT_{role}_NAME"] = "Physics Lab Examples"
            git_env[f"GIT_{role}_EMAIL"] = "examples@example.invalid"
        subprocess.run(["git", "-c", "init.templateDir=", "init", "-b", "main", str(dest)], check=True, env=git_env)
        def git(*arguments: str, input_data: bytes | None = None) -> None:
            subprocess.run(["git", "-C", str(dest), *arguments], check=True, env=git_env, input=input_data)
        git("config", "--local", "user.name", "Physics Lab Examples")
        git("config", "--local", "user.email", "examples@example.invalid")
        git("config", "--local", "core.hooksPath", ".git/disabled-hooks")
        paths = [e["path"] for e in manifest["files"] if e["action"] != "omit"]
        git("add", "--pathspec-from-file=-", "--pathspec-file-nul",
            input_data=("\0".join(paths) + "\0").encode("utf-8"))
        git("-c", "commit.gpgsign=false", "commit", "-m", "Initial sanitized physics lab snapshot")


if __name__ == "__main__":
    main()
