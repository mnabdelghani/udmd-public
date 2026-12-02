#!/usr/bin/env python3
"""Regenerate UDMD figures, tables, results and a reproducibility manifest."""
from __future__ import annotations
import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import platform
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
from udmd.numerics import finite_event, brownian_poisson, projection_schematic
from udmd.reporting import compare_reference, write_latex
from udmd.exact_examples import write_exact
import numpy
import scipy
import matplotlib


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def run(config_path: Path, output: Path, check_reference: bool = False) -> dict:
    started = time.perf_counter()
    config = json.loads(config_path.read_text(encoding='utf-8'))
    if config.get('profile') != 'paper' and output.resolve() == (ROOT/'output').resolve():
        raise ValueError('Non-paper profiles must use a separate output, e.g. output/smoke')
    for name in ['figures', 'tables', 'results']:
        (output/name).mkdir(parents=True, exist_ok=True)
    manifest_path = output/'results/run_manifest.json'
    manifest_path.unlink(missing_ok=True)
    (output/'results/reference_check.json').unlink(missing_ok=True)
    print('Finite-event experiment...', flush=True)
    f = finite_event(config['finite_event'], output/'figures', output/'tables')
    print('Brownian--Poisson experiment...', flush=True)
    b = brownian_poisson(config['brownian_poisson'], output/'figures', output/'tables')
    result = {'finite_event': f, 'brownian_poisson': b}
    projection_schematic(output/'figures', output/'tables')
    write_latex(result, output/'tables')
    write_exact(output)
    result_path = output/'results/numerical_results.json'
    result_path.write_text(json.dumps(result, indent=2, allow_nan=False)+'\n', encoding='utf-8')
    reference_check = None
    if check_reference:
        reference_check = compare_reference(result, ROOT/'data/reference/manuscript_tables.json')
        (output/'results/reference_check.json').write_text(json.dumps(reference_check, indent=2)+'\n')
        if not reference_check['passed']:
            raise AssertionError(f"Manuscript regression failed: {reference_check['differences']}")
    files = sorted([*(ROOT/'src/udmd').glob('*.py'), Path(__file__).resolve()])
    products = sorted(p for folder in ['figures', 'tables', 'results']
                      for p in (output/folder).glob('*') if p.is_file() and p != manifest_path
                      and (folder != 'results' or p.name in {'numerical_results.json', 'reference_check.json', 'exact_examples.json'}))
    manifest = {
        'status': 'complete', 'utc': datetime.now(timezone.utc).isoformat(), 'profile': config['profile'],
        'configuration': config, 'configuration_sha256': sha256(config_path),
        'python': platform.python_version(), 'platform': platform.platform(),
        'packages': {'numpy': numpy.__version__, 'scipy': scipy.__version__, 'matplotlib': matplotlib.__version__},
        'source_sha256': {str(p.relative_to(ROOT)): sha256(p) for p in files},
        'output_sha256': {str(p.relative_to(output)): sha256(p) for p in products},
        'reference_check': reference_check,
        'elapsed_seconds': round(time.perf_counter()-started, 3),
        'schematic': 'Fixed illustrative path; inputs in tables/projection_schematic_inputs.csv',
    }
    tmp = manifest_path.with_suffix('.tmp')
    tmp.write_text(json.dumps(manifest, indent=2)+'\n', encoding='utf-8')
    os.replace(tmp, manifest_path)
    print(f"Complete: {output}. Seven figures, generated tables, exact examples, results and provenance.")
    if reference_check:
        print(f"Matched all {reference_check['checked_cells']} printed manuscript cells.")
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--config', type=Path, default=ROOT/'data/configs/paper.json')
    parser.add_argument('--output', type=Path, default=ROOT/'output')
    parser.add_argument('--check-reference', action='store_true', help='Compare the 71 originally printed cells')
    args = parser.parse_args()
    try:
        run(args.config.resolve(), args.output.resolve(), args.check_reference)
    except (ValueError, AssertionError, ArithmeticError, OSError) as exc:
        parser.exit(1, f'UDMD numerics failed: {exc}\n')
