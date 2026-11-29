"""Refresh the local finale kit and package the current workspace with provenance."""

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
    deck = DELIVERABLES / "GarudaSense_CipherCop2026_Hacksmiths_United.pptx"
    report = DELIVERABLES / "verification" / "visdrone-release"
    dist = ROOT / "frontend" / "dist"
    for required in (deck, report / "README.md", report / "metrics.json", dist / "index.html"):
        if not required.is_file():
            raise FileNotFoundError(required)

    shutil.copy2(deck, KIT / deck.name)
    for doc in (ROOT / "docs").glob("*.md"):
        shutil.copy2(doc, KIT / "docs" / doc.name)

    paths = {ROOT / name for name in git("ls-files", "-z").split("\0") if name}
    paths.update((Path(__file__).resolve(),))
    for folder in (dist, report):
        paths.update(path for path in folder.rglob("*") if path.is_file())
    paths.discard(MANIFEST)
    paths.discard(ARCHIVE)
    digests = {}
    temporary = ARCHIVE.with_suffix(".tmp")
    with ZipFile(temporary, "w", ZIP_DEFLATED, compresslevel=3) as bundle:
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
        corrupt = bundle.testzip()
        if corrupt is not None:
            raise ValueError(f"Corrupt archive entry: {corrupt}")
    temporary.replace(ARCHIVE)
    MANIFEST.write_text(text, encoding="utf-8")
    print(f"Packaged {len(digests)} files in {ARCHIVE}")


if __name__ == "__main__":
    main()
