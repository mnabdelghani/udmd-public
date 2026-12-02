# Regression reference

`manuscript_tables.json` retains 71 numerical cells from the four original
numerical tables used in developing this study. The four tables are regenerated
by `src/reproduce.py` under `output/tables/`. Strings retain the original
display precision. The fixture was copied unchanged, independently of the
new public-repository run; it is not computed from the implementation under test.

The canonical experiment preserves the original seeds, random draw order and
formulas. This reference checks reproduction of those outputs. It is not an
independent proof of the probabilistic claims or a statistical goodness-of-fit
test. The exact formulas and small analytic unit tests supply separate checks.
