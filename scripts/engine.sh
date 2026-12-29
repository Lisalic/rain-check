#!/usr/bin/env bash
# Approval, simulations and replay, after scripts/models.sh. An existing policy database is kept; FRESH_BOOK=1 replaces an invented one.
# PLAN=1 also runs the planned tests of docs/decisions/008 (about an hour, can be stopped and resumed).
set -euo pipefail
cd "$(dirname "$0")/.."; PY=.venv/bin/python
[ -s data/models/live.json ] || { $PY -m raincheck.registry propose full m-2026-12; $PY -m raincheck.registry propose no_season; }
mkdir -p data/sim
evidence/run.sh simulate-portfolios scripts/spark.sh spark/simulate.py --portfolios "${PORTFOLIOS:-200}" --years "${YEARS:-20000}" --out data/sim/survival.json
for t in 0.25 0.50; do evidence/run.sh simulate-$t scripts/spark.sh spark/simulate.py --threshold $t --portfolios 50 --years "${YEARS:-20000}" --out data/sim/survival_$t.json; done
[ -z "${PLAN:-}" ] || evidence/run.sh simulate-books scripts/spark.sh spark/simulate.py --plan --years "${YEARS:-20000}"
evidence/run.sh replay nice $PY -m raincheck.replay
$PY -m raincheck.demo 2025 2500 ${FRESH_BOOK:+--fresh}
$PY -m raincheck.checks monitor || true
evidence/run.sh dbt scripts/dbt.sh build
echo ENGINEDONE
