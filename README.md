# Uniform Doob–Meyer decomposition: projection note and supplement

**Mohamed Abdelghani and Alexander Melnikov**

Author preprint prepared for *Stochastics: An International Journal of
Probability and Stochastic Processes*. This repository contains the
revised paper, its expanded public supplement, and reproducible code. Only
the main paper is intended for journal submission; the supplement remains
public additional reading. This is not a journal acceptance or a record of
submission. At the author's request on 4 December 2026, the supplied
11-page manuscript and its matching 19-page supplement were restored.
The later expanded proof revision is preserved separately for possible use
after reviewer comments.

- [Read the main paper](output/pdfs/Abdelghani_Melnikov_2026_UDMD_short.pdf)
- [Read the supplement](output/pdfs/supplement.pdf)
- [Main LaTeX source](tex/Abdelghani_Melnikov_2026_UDMD_short.tex)
- [Supplement LaTeX source](tex/supplement.tex)
- [Preparation notes for Stochastics](tex/SUBMISSION.md)

The note identifies the cost produced by optional projection of a lifted
decomposition and states when that cost is increasing. It justifies projection
of the limiting gain under explicit closed-martingale and approximation assumptions.
The main paper contains the cost theorem, gain-projection proposition,
terminal-convergence transfer lemma and common-representation corollary. Its
conclusion links to the public supplement. The supplement collects the seven analytical
examples, further discussion of pathwise descent, approximation, probability
laws and localization, filtering applications, and numerical experiments. Its
examples identify the main result or hypothesis they illustrate. The main
proofs state their own hypotheses; the supplement distinguishes the limiting
projected gain from the additional component-integral identification and explains
the limits of extending it to general optional semimartingales.

## Layout

```text
udmd-public/
  src/       simulation, exact examples, tests, and build/package tools
  data/      synthetic-model configurations and numerical reference fixture
  output/    generated figures, tables, results, and compiled PDFs
  tex/       paper, supplement, bibliography, and publisher template files
```

No external market data are needed. Random paths are generated from recorded
seeds. The small `data/reference` fixture preserves 71 numerical table entries
for comparison; it is not a raw dataset. No reference-paper PDFs or historical
development archives are needed to build this project.

## Reproduce

Python 3.12.3 with the pinned packages in `requirements.txt` was used for the
recorded numerical run. Create an environment in this repository:

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
make PYTHON=.venv/bin/python reproduce
```

For the PDFs, install `pdflatex`, `bibtex`, Latin Modern, and the usual LaTeX
math/graphics packages. On Debian/Ubuntu these are supplied by
`texlive-latex-base`, `texlive-latex-recommended`, `texlive-latex-extra`,
`texlive-fonts-recommended`, and `lmodern`. The official Taylor & Francis
Interact class and Q bibliography style are included in `tex/vendor/interact`.

Useful separate commands:

```sh
make PYTHON=.venv/bin/python test       # analytic and exact-state tests
make PYTHON=.venv/bin/python smoke      # smaller run in output/smoke
make PYTHON=.venv/bin/python numerics   # canonical run and 71-cell comparison
make paper supplement                 # PDFs using committed numerical outputs
make validate                         # source, output and PDF hash checks
make PYTHON=.venv/bin/python package   # local source/reproducibility ZIP files
```

The canonical run uses 100,000 finite-event paths and 20,000 Brownian–Poisson
paths on 1,000 intervals. Allow at least 1 GB of free memory. See
[the code guide](src/README.md) for draw ordering and output details. Compilation
does not require rerunning the simulations. `make all` checks the sources, runs
the tests, compiles both PDFs, and verifies the recorded artifacts.

## What the experiments establish

- Exact rational examples check negative left and right cost jumps, the value
  correction, a common strategy and cost under several equivalent laws, and
  delayed-observation compensation.
- Repeated information updates illustrate an increasing lifted cost whose
  projection has downward right jumps, together with explicit compensation.
- The Brownian–Poisson experiment estimates from a **single scalar observation**
  with a positive reporting delay. It does not calculate the full-history
  optional filter or an adapted replication strategy.

The 21 software tests and 71-cell comparison support the numerical implementation
and reproducibility. They do not prove the general mathematical theorems.
Canonical provenance and SHA-256 input/output hashes are in
[`output/results`](output/results). PDF timestamps and platform-dependent
floating-point details need not be byte-identical on another machine.

## Visual source previews

For visual editors that cannot read definitions through `\input`, open the
generated [main preview](output/viewer/main_preview.tex) or
[supplement preview](output/viewer/supplement_preview.tex). They contain the
shared definitions and compiled bibliography in one file. **Edit the canonical
files in `tex/`, not these generated copies.** After rebuilding both PDFs, run
`python3 src/preview.py --validate` to refresh the previews and check that ordinary
pdfLaTeX compilation preserves each canonical PDF page's text (ignoring spacing).
`python3 src/preview.py --check` verifies their recorded input and output hashes.

## Citation and permissions

Please cite the authors, manuscript title, repository URL and the commit used.
This is an author manuscript; publication information will be added if available.
The authors have not selected a general reuse license for the manuscript or
code. Publisher-supplied files retain their original notices; see
[`tex/vendor/interact/README.md`](tex/vendor/interact/README.md).
