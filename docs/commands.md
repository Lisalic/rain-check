# Command Reference

Full command list for Rain Check. Run from the repository root.

| Command | Description |
|---|---|
| `.venv/bin/python -m pytest` | Runs tests. Tests requiring built data, Docker, or Spark skip when missing |
| `PW=<playwright-core folder> node web/scripts/walk.mjs` | Runs headless Chrome end-to-end checks across all pages, plays a shift, modifies fields, and books a policy. With `API_PID`, also verifies API-down handling. Start the API with `RAINCHECK_DATA` pointing to a copy of `data/` |
| `.venv/bin/python scripts/load-quotes.py http://127.0.0.1:8300 15` | Load-tests quotes and purchases. Books simulated policies, so run against a copy of the project |
| `.venv/bin/python scripts/game-balance.py` | Runs the simulated-player game balance check (~30 s) |
| `PLAN=1 scripts/engine.sh` | Runs the planned tests from [decision 008](decisions/008-planned-tests.md) (~50 min additional runtime) |
| `FRESH_BOOK=1 scripts/engine.sh` | Regenerates the simulated 2025 policy book |
| `scripts/airflow.sh db migrate`, then `scripts/airflow.sh dags test daily 2026-12-22` | Runs one pipeline test locally. Also supports `monthly`, `backfill`, and `monitoring` |
| `.venv/bin/python -m raincheck.registry rollback` | Reverts to the previous approved model version, if available |
| `.venv/bin/python -m raincheck.registry check m-2026-12` | Evaluates a model's probability tables on data after its training cutoff |
| `.venv/bin/python scripts/storm-share.py` | Decomposes independent-policy insurer failures into storm correlation vs. probability bias |
| `scripts/report.sh` | Rebuilds the R exploration report (`report/exploration.html`) |
| `.venv/bin/mlflow ui --backend-store-uri sqlite:///data/mlflow.db` | Starts the MLflow tracking UI |
