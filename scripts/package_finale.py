"""Refresh the local finale kit and package the current workspace with provenance."""

import argparse
import hashlib
import json
import shutil
import subprocess
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

ROOT = Path(__file__).resolve().parents[1]
DELIVERABLES = ROOT / "deliverables"
KIT = DELIVERABLES / "TGICCC_FINALE_KIT"
ARCHIVE = KIT / "GarudaSense_SourceCode_HacksmithsUnited.zip"
MANIFEST = KIT / "SOURCE_MANIFEST.json"


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT).decode("utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--audit-bundle", action="store_true",
                        help="Create a separate presentation archive and leave the historical kit intact")
    parser.add_argument("--tracked-only", action="store_true",
                        help="Skip automatic discovery of untracked source files")
    args = parser.parse_args()
    audit = args.audit_bundle
    audit_dir = DELIVERABLES / "verification" / "presentation-audit"
    archive = audit_dir / "GarudaSense-Presentation-Source.zip" if audit else ARCHIVE
    manifest_file = audit_dir / "SOURCE_MANIFEST.json" if audit else MANIFEST
    deck = DELIVERABLES / "GarudaSense_CipherCop2026_Hacksmiths_United.pptx"
    if audit:
        deck = audit_dir / "GarudaSense-Presentation.pptx"
    report = DELIVERABLES / "verification" / "visdrone-replay-recovery"
    dist = ROOT / "frontend" / "dist"
    for required in (deck, report / "README.md", report / "metrics.json", dist / "index.html"):
        if not required.is_file():
            raise FileNotFoundError(required)

    if not audit:
        shutil.copy2(deck, KIT / deck.name)
        for doc in (ROOT / "docs").glob("*.md"):
            shutil.copy2(doc, KIT / "docs" / doc.name)

    paths = {ROOT / name for name in git("ls-files", "-z").split("\0") if name}
    # New components can be imported by tracked code before the next commit.
    if not args.tracked_only:
        source_roots = ["frontend/src", "backend", "tests", "benchmarks", "scripts"]
        for name in git("ls-files", "--others", "--exclude-standard", "-z", "--", *source_roots).split("\0"):
            if name and Path(name).suffix in {".tsx", ".ts", ".css", ".py", ".json", ".sh"}:
                paths.add(ROOT / name)
    if audit:
        paths = {p for p in paths if not p.is_relative_to(DELIVERABLES)}
        paths.update(path for path in audit_dir.iterdir()
                     if path.is_file() and path.suffix in {".md", ".png", ".pdf", ".pptx"})
        paths.update(path for path in (audit_dir / "evidence").rglob("*") if path.is_file())
    else:
        paths.discard(MANIFEST)
        field_report = DELIVERABLES / "verification" / "field-flight"
        field_guide = ROOT / "docs" / "DRONE_CONNECTION_CHECKLIST.md"
        if field_guide.is_file():
            paths.update((field_guide, KIT / "docs" / field_guide.name))
        if field_report.is_dir():
            paths.update(path for path in field_report.iterdir()
                         if path.is_file() and path.suffix in {".md", ".json", ".jpg", ".log"})
    for folder in (dist, report):
        paths.update(path for path in folder.rglob("*") if path.is_file())
    paths = {p for p in paths if p.is_file()}
    digests = {}
    temporary = archive.with_suffix(".tmp")
    with ZipFile(temporary, "w", ZIP_DEFLATED, compresslevel=6) as bundle:
        for file in sorted(paths):
            relative = file.relative_to(ROOT).as_posix()
            contents = file.read_bytes()
            digests[relative] = hashlib.sha256(contents).hexdigest()
            bundle.writestr(relative, contents)
        manifest = {"base_commit": git("rev-parse", "HEAD").strip(),
                    "includes_local_workspace_changes": True, "sha256": digests}
        text = json.dumps(manifest, indent=2) + "\n"
        bundle.writestr("SOURCE_MANIFEST.json", text)
    with ZipFile(temporary) as bundle:
        if json.loads(bundle.read("SOURCE_MANIFEST.json")) != manifest:
            raise ValueError("Archive manifest differs from the generated manifest")
        for name, digest in digests.items():
            if hashlib.sha256(bundle.read(name)).hexdigest() != digest:
                raise ValueError(f"Archive entry differs from the workspace: {name}")
    temporary.replace(archive)
    manifest_file.write_text(text, encoding="utf-8")
    print(f"Packaged {len(digests)} files in {archive}")


if __name__ == "__main__":
    main()
