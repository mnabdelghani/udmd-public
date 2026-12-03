#!/usr/bin/env python3
"""Export generated single-file sources for viewers that cannot follow inputs.

This is a literal-input exporter for this repository, not a TeX interpreter.
It never changes the canonical sources or their compiled PDFs. Bibliographies
come from the already compiled documents, so build those documents first.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
DOCUMENTS = {
    "main_preview.tex": "Abdelghani_Melnikov_2026_UDMD_short",
    "supplement_preview.tex": "supplement",
}
COMMAND = re.compile(r"\\([A-Za-z@]+)\*?")
LITERAL_PATH = re.compile(r"[A-Za-z0-9_./-]+\Z")
# Only these existing declarations are adapted for the second viewer. Their
# names are otherwise undefined in the canonical documents at these locations.
PROVIDED = {
    r"\providecommand{\func}[1]{\operatorname{#1}}",
    r"\providecommand{\Hobs}{\mathbb H}",
}


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def comment_mask(source: str) -> str:
    """Blank comments, preserving indices and escaped percent signs."""
    chars = list(source)
    index = 0
    while index < len(chars):
        if chars[index] == "\\":
            index += 2
        elif chars[index] == "%":
            end = source.find("\n", index)
            end = len(source) if end < 0 else end
            chars[index:end] = " " * (end - index)
            index = end
        else:
            index += 1
    return "".join(chars)


def group_end(source: str, start: int, opening: str = "{", closing: str = "}") -> int:
    """Index after a balanced group in comment-masked source."""
    if start >= len(source) or source[start] != opening:
        raise ValueError(f"Expected {opening!r} at character {start}")
    depth, index = 0, start
    while index < len(source):
        char = source[index]
        if char == "\\":
            index += 2
            continue
        if opening == "[" and char == "{":
            index = group_end(source, index)
            continue
        if char == opening:
            depth += 1
        elif char == closing:
            depth -= 1
            if depth == 0:
                return index + 1
        index += 1
    raise ValueError(f"Unclosed {opening!r} group at character {start}")


class Exporter:
    def __init__(self, root: Path = ROOT):
        self.root = root.resolve()
        self.output = self.root / "output/viewer"
        self.inputs: set[Path] = {self.root / "src/preview.py"}

    def resolve(self, name: str, parent: Path, suffix: str = "") -> Path:
        if not LITERAL_PATH.fullmatch(name) or Path(name).is_absolute():
            raise ValueError(f"Only literal repository-relative paths are supported: {name!r}")
        names = [name, name + suffix] if suffix and not Path(name).suffix else [name]
        for directory in (parent.parent, self.root, self.root / "tex"):
            for candidate in names:
                path = (directory / candidate).resolve()
                if path.is_relative_to(self.root) and path.is_file():
                    self.inputs.add(path)
                    return path
        raise FileNotFoundError(f"Cannot resolve {name!r} from {parent.relative_to(self.root)}")

    def expand(self, path: Path, bibliography: Path, stack: tuple[Path, ...] = ()) -> str:
        path = path.resolve()
        if path in stack or len(stack) >= 40:
            raise ValueError(f"Cyclic or excessive input nesting at {path.relative_to(self.root)}")
        self.inputs.add(path)
        source = path.read_text(encoding="utf-8")
        masked = comment_mask(source)
        pieces: list[str] = []
        position = copied = 0
        while position < len(masked):
            if masked[position] != "\\":
                position += 1
                continue
            match = COMMAND.match(masked, position)
            if match is None:
                position += 2  # Includes escaped percent, braces and backslash.
                continue
            command = match[1]
            start = position
            position = match.end()
            if command == "providecommand":
                declaration = next((item for item in PROVIDED if source.startswith(item, start)), None)
                if declaration is None:
                    raise ValueError(f"Unsupported providecommand in {path.relative_to(self.root)}")
                position = start + len(declaration)
                replacement = declaration.replace(r"\providecommand", r"\newcommand", 1)
            elif command in {"input", "includegraphics", "bibliographystyle", "bibliography"}:
                while position < len(masked) and masked[position].isspace():
                    position += 1
                if command == "includegraphics" and masked[position:position+1] == "[":
                    position = group_end(masked, position, "[", "]")
                    while position < len(masked) and masked[position].isspace():
                        position += 1
                argument_start = position
                if masked[position:position+1] == "{":
                    position = group_end(masked, position)
                    name = masked[argument_start+1:position-1].strip()
                elif command == "input":
                    bare = re.match(r"[A-Za-z0-9_./-]+", masked[position:])
                    if bare is None:
                        raise ValueError(f"Unsupported input in {path.relative_to(self.root)}")
                    position += len(bare[0])
                    name = bare[0]
                else:
                    raise ValueError(f"Expected literal argument for {command} in {path.relative_to(self.root)}")
                if command == "input":
                    included = self.resolve(name, path, ".tex")
                    replacement = self.expand(included, bibliography, (*stack, path))
                    # A standalone input's file-end newline must not become an
                    # extra empty paragraph when pasted before the caller's
                    # line ending (notably after an inline tabular).
                    if replacement.endswith("\n") and source[position:position+1] == "\n":
                        position += 1
                elif command == "bibliographystyle":
                    replacement = ""
                elif command == "bibliography":
                    if name != "udmd":
                        raise ValueError(f"Unexpected bibliography {name!r}")
                    self.inputs.add(bibliography)
                    replacement = bibliography.read_text(encoding="utf-8")
                else:
                    figure = self.resolve(name, path)
                    if not figure.is_relative_to(self.root / "output/figures"):
                        raise ValueError(f"Preview graphics must be in output/figures: {name}")
                    relative = Path(os.path.relpath(figure, self.output)).as_posix()
                    replacement = source[start:argument_start] + "{" + relative + "}"
            else:
                continue
            pieces.extend((source[copied:start], replacement))
            copied = position
        pieces.append(source[copied:])
        return "".join(pieces)

    def export(self) -> dict:
        contents = {}
        for filename, stem in DOCUMENTS.items():
            source = self.root / "tex" / f"{stem}.tex"
            bibliography = self.root / "output/pdfs" / f"{stem}.bbl"
            pdf = bibliography.with_suffix(".pdf")
            if not bibliography.is_file() or not pdf.is_file():
                raise FileNotFoundError("Build the main paper and supplement before exporting viewer sources.")
            self.inputs.add(pdf)
            header = ("% GENERATED by src/preview.py; DO NOT EDIT this preview copy.\n"
                      f"% Edit tex/{stem}.tex and its inputs, then regenerate.\n"
                      "% Included definitions and bibliography are expanded only for viewing.\n")
            expanded = self.expand(source, bibliography)
            if stem == "supplement":
                # VeTeX reads display macros from the preamble. Hobs is defined
                # in the first included section, before its first use; moving
                # this one known definition earlier has the same TeX meaning.
                declaration = r"\newcommand{\Hobs}{\mathbb H}"
                if expanded.count(declaration) != 1:
                    raise ValueError("Expected exactly one supplement Hobs definition")
                expanded = expanded.replace(declaration + "\n", "", 1)
                expanded = expanded.replace(r"\begin{document}", declaration + "\n" + r"\begin{document}", 1)
            contents[filename] = header + expanded
        cls = self.root / "tex/vendor/interact/interact.cls"
        self.inputs.add(cls)
        self.output.mkdir(parents=True, exist_ok=True)
        for filename, text in contents.items():
            (self.output / filename).write_text(text, encoding="utf-8")
        shutil.copyfile(cls, self.output / "interact.cls")
        report = {
            "format": 1,
            "description": "Generated single-file viewer sources; canonical TeX and PDFs remain authoritative.",
            "documents": {name: f"tex/{stem}.tex" for name, stem in DOCUMENTS.items()},
            "source_sha256": {str(path.relative_to(self.root)): digest(path) for path in sorted(self.inputs)},
            "output_sha256": {str((self.output / name).relative_to(self.root)): digest(self.output / name)
                              for name in [*DOCUMENTS, "interact.cls"]},
        }
        self.save_manifest(report)
        return report

    def save_manifest(self, report: dict) -> None:
        (self.output / "manifest.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")

    def check(self) -> None:
        report = json.loads((self.output / "manifest.json").read_text(encoding="utf-8"))
        for field in ("source_sha256", "output_sha256"):
            for name, expected in report[field].items():
                path = self.root / name
                if not path.is_file() or digest(path) != expected:
                    raise ValueError(f"Stale viewer export: {name}; regenerate with python3 src/preview.py")

    def validate(self, report: dict) -> None:
        """Compile disposable copies with ordinary TeX search paths; compare text."""
        temporary = Path(tempfile.mkdtemp(prefix="udmd-viewer-"))
        viewer = temporary / "viewer"
        viewer.mkdir()
        try:
            for filename in [*DOCUMENTS, "interact.cls"]:
                shutil.copyfile(self.output / filename, viewer / filename)
            for path in self.inputs:
                if path.is_relative_to(self.root / "output/figures"):
                    target = temporary / path.relative_to(self.root / "output")
                    target.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copyfile(path, target)
            env = {key: value for key, value in os.environ.items()
                   if not key.startswith("TEX") and key not in {"BIBINPUTS", "BSTINPUTS"}}
            checks = {}
            for filename, stem in DOCUMENTS.items():
                with (viewer / f"{stem}.compile.log").open("wb") as log:
                    for _ in range(3):
                        subprocess.run(["pdflatex", "-no-shell-escape", "-halt-on-error",
                                        "-interaction=nonstopmode", filename], cwd=viewer, env=env,
                                       stdout=log, stderr=subprocess.STDOUT, check=True)
                preview_pdf = viewer / Path(filename).with_suffix(".pdf")
                canonical_pdf = self.root / "output/pdfs" / f"{stem}.pdf"
                extract = lambda pdf: subprocess.check_output(["pdftotext", "-layout", str(pdf), "-"])
                preview_text, canonical_text = extract(preview_pdf), extract(canonical_pdf)
                # pdftotext may insert different column whitespace after
                # flattening a table input. Retain page boundaries and compare
                # every non-whitespace character; report exact layout too.
                pages = lambda text: [b"".join(page.split()) for page in text.split(b"\f")]
                if pages(preview_text) != pages(canonical_text):
                    raise ValueError(f"Extracted preview page content differs from canonical {stem}.pdf")
                checks[filename] = {"pdflatex_passes": 3, "ordinary_tex_search": True,
                                    "canonical_page_content_identical_ignoring_whitespace": True,
                                    "canonical_pdf_layout_text_identical": preview_text == canonical_text,
                                    "pages": preview_text.count(b"\f")}
            report["validation"] = checks
            self.save_manifest(report)
        except Exception as exc:
            raise RuntimeError(f"Viewer validation failed; diagnostic copies/logs are in {temporary}: {exc}") from exc
        else:
            shutil.rmtree(temporary)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--check", action="store_true", help="verify existing source and output hashes")
    group.add_argument("--validate", action="store_true", help="also compile temporary copies and compare PDF text")
    args = parser.parse_args()
    exporter = Exporter()
    try:
        if args.check:
            exporter.check()
            print("Viewer source/output hashes match.")
        else:
            report = exporter.export()
            if args.validate:
                exporter.validate(report)
            print("Generated output/viewer/main_preview.tex and supplement_preview.tex.")
            if args.validate:
                print("Both previews compile with ordinary pdflatex and match canonical page content (ignoring whitespace).")
    except (OSError, ValueError, RuntimeError) as exc:
        parser.exit(1, f"{exc}\n")


if __name__ == "__main__":
    main()
