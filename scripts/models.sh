#!/usr/bin/env bash
# Everything after the raw data: features, evaluation, production model and the walk-forward models for the replay.
set -euo pipefail
cd "$(dirname "$0")/.."
[ -d data/lake/model_bins ] || evidence/run.sh spark-features scripts/spark.sh spark/features.py
[ -s data/lake/stations.parquet ] || .venv/bin/python -m raincheck.stations
# The last file written is the 0.50 one, so its presence means all three thresholds are done.
[ -s data/models/eval_full_0.50.json ] || evidence/run.sh model-evaluation scripts/r.sh Rscript --no-site-file R/evaluate.R full
[ -s data/models/eval_no_season_0.50.json ] || scripts/r.sh Rscript --no-site-file R/evaluate.R no_season
scripts/r.sh Rscript --no-site-file R/train.R m-2026-12 1995 2024
# Finished years and thresholds are skipped, so this can be stopped and run again.
evidence/run.sh walk-forward scripts/r.sh Rscript --no-site-file R/walk_forward.R 1985 2025
echo MODELSDONE
