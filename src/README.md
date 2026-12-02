# Reproducing the numerical supplement

All commands are run from the repository root. Python 3.12.3 with the versions
in `requirements.txt` reproduced all 71 historical printed numerical cells.

```sh
python -m pip install -r requirements.txt
python -m unittest discover -s src/tests -v
python src/reproduce.py --check-reference
python src/reproduce.py --config data/configs/smoke.json --output output/smoke
```

The top-level `Makefile` provides `test`, `numerics` and `smoke` shortcuts.
The canonical run took about 14 seconds in the preparation environment; runtime
and memory use depend on the machine. It allocates arrays for 20,000 paths by
1,001 Brownian/Poisson observation times, so allow at least 1 GB of free memory.
The smoke profile uses 1,000 finite-event and 200 Brownian–Poisson paths and
must not replace canonical results or refresh the reference fixture.

## Sources and outputs

- `reproduce.py` is the workflow entry point. It writes seven figures (each as
  PDF and PNG), CSV and LaTeX tables, JSON summaries and a hash manifest.
- `udmd/numerics.py` contains the finite-event and Brownian–Poisson experiments,
  the scalar-state conditional-value formula and the fixed projection schematic.
- `udmd/reporting.py` formats the numerical tables and compares the 71 stored
  reference cells at their original printed precision.
- `udmd/exact_examples.py` checks the small finite-state projection examples with
  exact fractions, including negative left and right cost jumps, cancellation
  across three pricing probabilities, and delayed-observation compensation.
- `tests/` contains 21 analytic and exact finite-state tests, including a
  deterministic counterexample showing that nonnegative total jumps alone do
  not imply a submartingale property.
- `../data/configs/paper.json` and `smoke.json` specify all random seeds,
  sample sizes and model parameters. No external data are read.

Generated canonical artifacts are under `output/figures`, `output/tables` and
`output/results`. The manifest records the actual configuration, package
versions, elapsed time, source and output hashes, and reference comparison.
Full random arrays are not distributed: the recorded seeds regenerate them.

## Preserved statistical baseline

The finite-event code draws all signals, then all uniform innovations. Every
amplitude reuses those draws. The Brownian–Poisson code draws the full Brownian
array, then Poisson increments, then the independent terminal Brownian variable.
Keep that ordering when comparing against the stored reference. Changes to a
statistical design require a new named profile and an explained baseline.

The finite-event canonical martingale contains signal and right-information
noise; the right-information martingale contains only the latter. Increasing
projection does not imply that the canonical martingale vanishes.

The Brownian–Poisson experiment conditions on one scalar state. Its outputs are
not filters for the complete observation history. A positive reporting delay
is not the exact left limit of the counting process. Ensemble regression
coefficients are diagnostics, not adapted trading strategies. The supplementary
text gives the precise interpretation of each experiment.

The simulation code and reference fixture were adapted from the authors'
earlier numerical study. The mathematical formulas, canonical seeds, draw order
and 71 reference cells are preserved; the exact finite-state diagnostics and
public-repository layout were added for this supplement. No archived documents
or unpublished reference PDFs are needed to execute it.
