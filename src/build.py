#!/usr/bin/env python3
"""Build the paper and supplement locally with pdfLaTeX and BibTeX."""
from __future__ import annotations
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess

ROOT = Path(__file__).resolve().parents[1]
SOURCES = {
    "paper": ROOT / "tex/Abdelghani_Melnikov_2026_UDMD_short.tex",
    "supplement": ROOT / "tex/supplement.tex",
}
SEARCH = [ROOT, ROOT / "tex", ROOT / "tex/vendor/interact",
          ROOT / "output/tables", ROOT / "output/figures"]


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def build(target: str) -> Path:
    source = SOURCES[target]
    directory = ROOT / "output/build" / target
    directory.mkdir(parents=True, exist_ok=True)
    logs = ROOT / "output/logs"
    logs.mkdir(parents=True, exist_ok=True)
    env = os.environ.copy()
    env["TEXINPUTS"] = os.pathsep.join(map(str, SEARCH)) + os.pathsep
    env["BIBINPUTS"] = str(ROOT / "tex") + os.pathsep
    env["BSTINPUTS"] = str(ROOT / "tex/vendor/interact") + os.pathsep
    for executable in ("pdflatex", "bibtex"):
        if not shutil.which(executable):
            raise RuntimeError(f"Missing {executable}; install TeX Live as described in README.md.")
    latex = ["pdflatex", "-no-shell-escape", "-halt-on-error", "-file-line-error",
             "-interaction=nonstopmode", "-recorder", "-output-directory", str(directory), str(source)]
    commands = [latex, ["bibtex", source.stem], latex, latex, latex]
    log_path = logs / f"{target}.log"
    with log_path.open("wb") as handle:
        for command in commands:
            result = subprocess.run(command, cwd=directory, env=env, stdout=handle,
                                    stderr=subprocess.STDOUT)
            if result.returncode:
                raise RuntimeError(log_path.read_text(errors="replace")[-6000:])
    log = (directory / f"{source.stem}.log").read_text(errors="replace")
    errors = ["There were undefined references", "There were undefined citations",
              "multiply defined", "Rerun to get cross-references right", "Author undefined"]
    if any(error in log for error in errors):
        raise RuntimeError(f"Unresolved references/citations; see {log_path}")
    overfull = [float(value) for value in re.findall(r"Overfull \\hbox \(([\d.]+)pt", log)]
    if any(value > 1 for value in overfull):
        raise RuntimeError(f"Overfull boxes {overfull}; inspect {log_path}")
    destination = ROOT / "output/pdfs" / f"{source.stem}.pdf"
    destination.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(directory / destination.name, destination)
    # Retain a compiled bibliography for a publisher's source-only upload.
    shutil.copy2(directory / f"{source.stem}.bbl", destination.with_suffix(".bbl"))
    inputs = {source, ROOT / "tex/udmd.bib", ROOT / "tex/vendor/interact/tfq.bst"}
    for line in (directory / f"{source.stem}.fls").read_text().splitlines():
        if line.startswith("INPUT "):
            path = Path(line[6:])
            path = (directory / path).resolve() if not path.is_absolute() else path.resolve()
            if path.is_file() and path.is_relative_to(ROOT) and (
                    path.is_relative_to(ROOT / "tex") or
                    path.is_relative_to(ROOT / "output/figures") or
                    path.is_relative_to(ROOT / "output/tables")):
                inputs.add(path)
    report = {
        "target": target,
        "pdf": str(destination.relative_to(ROOT)),
        "pdf_sha256": sha256(destination),
        "source_sha256": {str(path.relative_to(ROOT)): sha256(path) for path in sorted(inputs)},
        "warnings": [line for line in log.splitlines() if "Warning:" in line],
        "overfull_hbox_points": overfull,
    }
    result_dir = ROOT / "output/results"
    result_dir.mkdir(parents=True, exist_ok=True)
    (result_dir / f"{target}_build.json").write_text(json.dumps(report, indent=2) + "\n")
    print(f"Built {destination.relative_to(ROOT)}")
    return destination


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("target", choices=["all", *SOURCES], nargs="?", default="all")
    args = parser.parse_args()
    try:
        for target in SOURCES if args.target == "all" else [args.target]:
            build(target)
    except (OSError, RuntimeError) as exc:
        parser.exit(1, f"{exc}\n")
