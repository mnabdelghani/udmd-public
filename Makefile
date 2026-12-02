SHELL := /bin/bash
PYTHON ?= python3
export PYTHONDONTWRITEBYTECODE := 1
.DEFAULT_GOAL := help
.NOTPARALLEL:
.PHONY: help test numerics smoke paper supplement all reproduce check validate package

help:
	@printf '%s\n' 'make all        Check, test and compile both documents using recorded outputs' 'make reproduce  Regenerate the complete simulation and both documents' 'make numerics   Run canonical simulations and exact diagnostics' 'make smoke      Run a small independent execution sample' 'make paper      Compile the main paper' 'make supplement Compile the supplement' 'make package    Create a source/PDF ZIP for author review and upload'
test:
	$(PYTHON) -m unittest discover -s src/tests -v
numerics:
	$(PYTHON) src/reproduce.py --check-reference
smoke:
	$(PYTHON) src/reproduce.py --config data/configs/smoke.json --output output/smoke
paper:
	$(PYTHON) src/build.py paper
supplement:
	$(PYTHON) src/build.py supplement
check:
	$(PYTHON) src/check.py
validate:
	$(PYTHON) src/check.py --artifacts
all: check test paper supplement validate
reproduce: numerics all
package: all
	$(PYTHON) src/package.py
