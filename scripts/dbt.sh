#!/usr/bin/env bash
set -e
cd "$(dirname "$0")/.."; .venv/bin/python -m raincheck.jobs export
export RAINCHECK_LAKE="${RAINCHECK_LAKE:-$PWD/data/lake}" RAINCHECK_MODELS="$PWD/data/models" RAINCHECK_DUCKDB="${RAINCHECK_DUCKDB:-$PWD/data/warehouse.duckdb}"
cd dbt && exec nice ../.venv/bin/dbt "$@" --profiles-dir .
