#!/usr/bin/env python3
"""Create portable author-review packages; this does not submit to a journal."""
from __future__ import annotations
import json
from pathlib import Path
import zipfile
from build import ROOT
from check import check


def files_under(folder: Path) -> set[Path]:
    return {p for p in folder.rglob("*") if p.is_file()
            and "__pycache__" not in p.parts and p.suffix not in {".pyc", ".pyo"}}


def write_zip(destination: Path, files: set[Path], extra: dict[str, str] | None = None) -> None:
    with zipfile.ZipFile(destination, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for path in sorted(files):
            if path.is_symlink() or not path.resolve().is_relative_to(ROOT):
                raise ValueError(f"Refusing nonlocal input: {path}")
            archive.write(path, str(path.relative_to(ROOT)))
        for name, content in (extra or {}).items():
            archive.writestr(name, content)
    print(f"Created {destination.relative_to(ROOT)} ({destination.stat().st_size:,} bytes)")


def package() -> None:
    check(artifacts=True)
    destination = ROOT / "output/submission"
    destination.mkdir(parents=True, exist_ok=True)
    manifest = json.loads((ROOT / "output/results/paper_build.json").read_text())
    source = {ROOT / p for p in manifest["source_sha256"]}
    source.update({ROOT / "src/build.py", ROOT / "tex/vendor/interact/README.md"})
    pdf = ROOT / manifest["pdf"]
    source.update({pdf, pdf.with_suffix(".bbl")})
    instructions = """# Portable LaTeX source package

Extract all files together, preserving directories. From this directory run:

    python3 src/build.py paper

Python uses only its standard library. Install pdfLaTeX, BibTeX, Latin Modern,
and the usual LaTeX math/graphics packages. The publisher's Interact class and
Q bibliography style are in tex/vendor/interact. No external data, network
access, shell escape or files from the authors' working repository are needed.
The rebuilt PDF and bibliography are written to output/pdfs; intermediate files
remain in output/build.

This journal source package contains only the main manuscript and its required
files. The additional filtering and numerical supplement remains publicly
available at https://github.com/mnabdelghani/udmd-public and is not part of the
planned journal submission. Check the journal's current upload instructions
before submitting sources. This package is for author review and is not a
record of journal submission.
"""
    write_zip(destination / "stochastics-tex-source.zip", source, {"BUILD.md": instructions})
    complete = {ROOT / p for p in ("README.md", "Makefile", "requirements.txt", ".gitignore", ".gitattributes")}
    for folder in ("src", "data", "tex", "output/pdfs", "output/figures", "output/tables", "output/results", "output/viewer"):
        complete.update(files_under(ROOT / folder))
    write_zip(destination / "udmd-reproducibility.zip", complete)


if __name__ == "__main__":
    package()
