#!/usr/bin/env python3
"""Check source structure, references, and optionally generated artifact hashes."""
from __future__ import annotations
import argparse
import ast
import collections
import json
from pathlib import Path
import re
from build import ROOT, SOURCES, SEARCH, sha256


def expanded(path: Path, seen: set[Path] | None = None) -> str:
    seen = set() if seen is None else seen
    if path in seen:
        return ""
    seen.add(path)
    text = re.sub(r"(?<!\\)%[^\n]*", "", path.read_text())
    for name in re.findall(r"\\input\{([^{}]+)\}", text):
        filename = name if Path(name).suffix else name + ".tex"
        child = next((folder / filename for folder in SEARCH if (folder / filename).is_file()), None)
        if child is None:
            raise AssertionError(f"Missing TeX input: {name}")
        text += "\n" + expanded(child, seen)
    return text


def check(artifacts: bool = False) -> dict:
    keys = re.findall(r"@\w+\s*\{\s*([^,\s]+)", (ROOT / "tex/udmd.bib").read_text())
    assert len(keys) == len(set(keys)), "Duplicate bibliography keys"
    report = {"bibliography_entries": len(keys), "documents": {}}
    for name, source in SOURCES.items():
        text = expanded(source)
        labels = re.findall(r"\\label\{([^{}]+)\}", text)
        refs = set(re.findall(r"\\(?:ref|eqref|pageref)\{([^{}]+)\}", text))
        assert not refs - set(labels), f"{name}: missing labels {refs-set(labels)}"
        duplicates = [k for k, count in collections.Counter(labels).items() if count > 1]
        assert not duplicates, f"{name}: duplicate labels {duplicates}"
        cited = {k.strip() for block in re.findall(
            r"\\cite(?:p|t|alt|alp|author|year|yearpar)?(?:\[[^\]]*\])*\{([^{}]+)\}", text)
            for k in block.split(",")}
        assert not cited - set(keys), f"{name}: missing bibliography entries {cited-set(keys)}"
        report["documents"][name] = {"labels": len(labels), "citations": len(cited)}
        if artifacts:
            manifest = json.loads((ROOT / "output/results" / f"{name}_build.json").read_text())
            assert sha256(ROOT / manifest["pdf"]) == manifest["pdf_sha256"], f"{name}: changed PDF"
            for filename, digest in manifest["source_sha256"].items():
                assert sha256(ROOT / filename) == digest, f"{name}: stale input {filename}"
    for source in (ROOT / "src").rglob("*.py"):
        ast.parse(source.read_text(), filename=str(source))
    if artifacts:
        numerical = json.loads((ROOT / "output/results/run_manifest.json").read_text())
        assert numerical["status"] == "complete", "Incomplete numerical run"
        assert numerical["profile"] == "paper", "Canonical output is not the paper profile"
        config = ROOT / "data/configs/paper.json"
        assert sha256(config) == numerical["configuration_sha256"], "Stale numerical configuration"
        assert json.loads(config.read_text()) == numerical["configuration"], "Configuration mismatch"
        for filename, digest in numerical["source_sha256"].items():
            assert sha256(ROOT / filename) == digest, f"Stale numerical source: {filename}"
        for filename, digest in numerical["output_sha256"].items():
            assert sha256(ROOT / "output" / filename) == digest, f"Changed numerical output: {filename}"
        reference = numerical["reference_check"]
        assert reference and reference["passed"] and reference["checked_cells"] == 71, "Reference comparison missing or failed"
        assert reference == json.loads((ROOT / "output/results/reference_check.json").read_text()), "Reference report mismatch"
        report["numerics"] = {"checked_reference_cells": reference["checked_cells"],
                              "hashed_outputs": len(numerical["output_sha256"])}
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--artifacts", action="store_true")
    args = parser.parse_args()
    try:
        print(json.dumps(check(args.artifacts), indent=2))
    except (AssertionError, OSError, ValueError) as exc:
        parser.exit(1, f"Check failed: {exc}\n")
