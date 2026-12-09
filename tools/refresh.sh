#!/bin/bash
# Refresh data only: pull feeds, rebuild data/*.json, validate. Layout files are not touched.
set -e
cd "$(dirname "$0")/.."
python3 tools/fetch_raw.py
python3 tools/build_data.py
python3 tools/validate.py
