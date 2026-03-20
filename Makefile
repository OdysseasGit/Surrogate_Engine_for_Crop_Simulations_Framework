# SPDX-FileCopyrightText: 2026 Odysseas Vlachopoulos
#
# SPDX-License-Identifier: LicenseRef-Proprietary

MINIFORGE := $(PWD)/miniforge
ENV_PREFIX := $(PWD)/plugin_env
ENV_FILE   := plugin-env.yml
.PHONY: clean clean-build clean-pyc clean-test coverage dist docs help install lint lint/flake8 lint/black all env env-update reuse-annotate clean-license
.DEFAULT_GOAL := help
# ANSI color codes
RED := \033[31m
GREEN := \033[32m
YELLOW := \033[33m
BLUE := \033[34m
BOLD := \033[1m
RESET := \033[0m

define BROWSER_PYSCRIPT
import os, webbrowser, sys

from urllib.request import pathname2url

webbrowser.open("file://" + pathname2url(os.path.abspath(sys.argv[1])))
endef
export BROWSER_PYSCRIPT

define PRINT_HELP_PYSCRIPT
import re, sys

for line in sys.stdin:
	match = re.match(r'^([a-zA-Z_-]+):.*?## (.*)$$', line)
	if match:
		target, help = match.groups()
		print("\033[32m%-20s\033[0m %s" % (target, help))
endef
export PRINT_HELP_PYSCRIPT

BROWSER := python -c "$$BROWSER_PYSCRIPT"
PYTHON := venv/bin/python
PIP := venv/bin/pip
TOX := venv/bin/tox
REUSE := venv/bin/reuse
ISORT := venv/bin/isort
BLACK := venv/bin/black
BLACKDOC := venv/bin/blackdoc
SPHINXBUILD := venv/bin/sphinx-build
R := Rscript
JULIA := julia
RUSTC := rustc


help:
	@echo "${BOLD}Available commands:${RESET}"
	@python -c "$$PRINT_HELP_PYSCRIPT" < $(MAKEFILE_LIST)

clean: clean-build clean-pyc clean-test clean-venv ## remove all build, virtual environments, test, coverage and Python artifacts

clean-build: ## remove build artifacts
	rm -fr build/
	rm -fr dist/
	rm -fr .eggs/
	find . -name '*.egg-info' -exec rm -fr {} +
	find . -name '*.egg' -exec rm -rf {} +

clean-pyc: ## remove Python file artifacts
	find . -name '*.pyc' -exec rm -f {} +
	find . -name '*.pyo' -exec rm -f {} +
	find . -name '*~' -exec rm -f {} +
	find . -name '__pycache__' -exec rm -fr {} +

clean-test: ## remove test and coverage artifacts
	rm -fr .tox/
	rm -f .coverage
	rm -fr htmlcov/
	rm -fr .pytest_cache

clean-venv:  # remove the virtual environment
	rm -rf venv

lint/python: ## Check Python code
	$(PYTHON) -m flake8 secs4m_wrapper.py src/secs4m src/tests
	$(PYTHON) -m black --check secs4m_wrapper.py src/secs4m src/tests
	$(PYTHON) -m isort --check secs4m_wrapper.py src/secs4m src/tests
	$(PYTHON) -m blackdoc --check secs4m_wrapper.py src/secs4m src/tests
	$(PYTHON) -m reuse lint

lint: lint/python

formatting:
	$(ISORT) secs4m_wrapper.py src/secs4m src/tests
	$(BLACK) secs4m_wrapper.py src/secs4m src/tests
	$(BLACKDOC) secs4m_wrapper.py src/secs4m src/tests

quick-test: ## run tests quickly, with local venv
	$(PYTHON) -m pytest

test: ## run tox
	$(TOX)

test-all: test test-docs ## run tests and test the docs

coverage: ## check code coverage quickly, with local venv
	$(PYTHON) -m pytest --cov src/secs4m --cov-report=html
	$(BROWSER) htmlcov/index.html

docs: ## generate Sphinx HTML documentation, including API docs
	$(MAKE) -C docs clean SPHINXBUILD=../$(SPHINXBUILD)
	$(MAKE) -C docs html SPHINXBUILD=../$(SPHINXBUILD)
	$(BROWSER) docs/_build/html/index.html

test-docs: ## generate Sphinx HTML documentation, including API docs
	$(MAKE) -C docs clean SPHINXBUILD=../$(SPHINXBUILD)
	$(MAKE) -C docs html SPHINXBUILD=../$(SPHINXBUILD)
	$(MAKE) -C docs linkcheck SPHINXBUILD=../$(SPHINXBUILD)

reuse-annotate: ## generate REUSE .license sidecars and required license texts
	$(PYTHON) .reuse/generate_license_metadata.py
	$(PYTHON) -m reuse lint

clean-license: ## remove generated REUSE .license sidecar files
	find . -name '*.license' -not -path './venv/*' -delete

servedocs: docs ## compile the docs watching for changes
	watchmedo shell-command -p '*.rst' -c '$(MAKE) -C docs html SPHINXBUILD=../$(SPHINXBUILD)' -R -D .

dist: clean ## builds source and wheel package
	$(PIP) install build
	$(PYTHON) -m build
	ls -l dist

venv-install: clean  ## install the package in a virtual environment, for local dev
	python -m venv venv
	$(PYTHON) -m pip install -r docs/requirements.txt
	$(PYTHON) -m pip install -e .[dev]
	venv/bin/pre-commit install

micromamba-dep-install: clean ## install a conda environment so-called plugin_env, for CI/CD
	bin/micromamba env create --override-channels --channel conda-forge --prefix ./plugin_env -f secs4m-env.yml -y

prepare-freva: clean ## prepare the configuration files for FREVA, for CI/CD
	python -m pytest src/tests/test_config_updates.py::test_prepare_freva -s

clean-env:
	rm -rf $(ENV_PREFIX)

env: clean-env
	curl -L -O "https://github.com/conda-forge/miniforge/releases/latest/download/Miniforge3-$(shell uname)-$(shell uname -m).sh"
	bash Miniforge3-$(shell uname)-$(shell uname -m).sh -b -f -p $(MINIFORGE)
	$(MINIFORGE)/bin/mamba env create -y -p $(ENV_PREFIX) -f $(ENV_FILE)
	rm -rf Miniforge3-$(shell uname)-$(shell uname -m).sh $(MINIFORGE)

env-update:
	curl -L -O "https://github.com/conda-forge/miniforge/releases/latest/download/Miniforge3-$(shell uname)-$(shell uname -m).sh"
	bash Miniforge3-$(shell uname)-$(shell uname -m).sh -b -f -p $(MINIFORGE)
	$(MINIFORGE)/bin/mamba env update --prefix $(ENV_PREFIX) -f $(ENV_FILE) --prune
	rm -rf Miniforge3-$(shell uname)-$(shell uname -m).sh $(MINIFORGE)
