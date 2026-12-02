# Synthetic inputs and numerical reference

No external dataset, market feed or private input is required.

- `configs/paper.json`: canonical finite-event experiment (100,000 paths,
  20 events, seed 20260927) and Brownian–Poisson experiment (20,000 paths,
  1,000 steps, seed 20260928).
- `configs/smoke.json`: smaller execution-check sample with the same model
  parameters and seeds. Outputs belong in `output/smoke`.
- `reference/manuscript_tables.json`: 71 independently preserved printed
  numerical cells used for the canonical regression check. This is a small
  reference fixture, not simulated raw data.

Finite-state exact examples are specified by formulas in
`src/udmd/exact_examples.py`. Their rational probabilities and complete state
tables are written to `output/results/exact_examples.json` and
`output/tables/exact_examples.csv`. Random arrays for the Monte Carlo examples
are regenerated from the configurations rather than stored.

For custom studies, copy a configuration to a new named file and choose a
separate output directory. The driver rejects non-paper profiles directed at
the canonical `output` directory. Do not replace the reference fixture to make
a changed experiment pass.
