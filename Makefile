# Sales Performance Dashboard Makefile
# Usage:
#   make setup   - Create .venv and install dependencies
#   make profile - Run Phase 2 raw data profiling
#   make clean   - Run Phase 3 pandas cleaning pipeline
#   make ddl     - Run Phase 5 Oracle DDL scripts
#   make load    - Run Phase 6 Oracle staging & star schema load
#   make recon   - Run Phase 8 CSV <-> Oracle <-> Power BI reconciliation
#   make test    - Run unit tests (excluding Oracle integration tests)
#   make lint    - Run ruff linter
#   make all     - Run clean -> load -> recon -> test

PYTHON ?= python
VENV_DIR ?= .venv

ifeq ($(OS),Windows_NT)
	VENV_PYTHON := $(VENV_DIR)/Scripts/python.exe
else
	VENV_PYTHON := $(VENV_DIR)/bin/python
endif

.PHONY: setup profile clean ddl load recon dashboard test lint all

setup:
	$(PYTHON) -m venv $(VENV_DIR)
	$(VENV_PYTHON) -m pip install --upgrade pip
	$(VENV_PYTHON) -m pip install -r requirements.txt -r dashboard/requirements.txt

profile:
	$(VENV_PYTHON) -m src.pipeline --stage profile

clean:
	$(VENV_PYTHON) -m src.pipeline --stage clean

ddl:
	$(VENV_PYTHON) -m src.pipeline --stage ddl

load:
	$(VENV_PYTHON) -m src.pipeline --stage load

recon:
	$(VENV_PYTHON) -m src.pipeline --stage recon

dashboard:
	$(VENV_PYTHON) -m streamlit run dashboard/app.py

test:
	$(VENV_PYTHON) -m pytest -m "not integration"

lint:
	$(VENV_PYTHON) -m ruff check .

all: clean load recon test
