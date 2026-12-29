# Rain Check

Rain Check is a simulated weather-insurance pricing and risk engine built on 40+ years of NOAA GHCN-Daily observations across the contiguous US using Spark, R (`mgcv`), dbt/DuckDB, Airflow, MLflow, and Next.js. It exposes the pricing engine and simulation outputs through a browser pricing game, coverage calculator map, and stress-test dashboard.

Live demo: [lisalic.github.io/rain-check](https://lisalic.github.io/rain-check/) (static browser build with precomputed model outputs).

![Rain Check pricing desk interface](docs/images/game.png)

## Quick Start

### Local Demo (Prebuilt)

When `data/` is already built, run `Open Demo.command` or `scripts/dev.sh` and open `http://127.0.0.1:3300` (`Ctrl+C` stops both services). The app-only Python environment lives at `~/.venvs/rain-check` (`requirements-app.txt`, excluding Spark, dbt, and Airflow). Policies added on `/map` and every price lookup rendered by `/map` are written to `data/app.db`.

### Build From Scratch

Prerequisites: Docker, Java 17+, Node 24, and [uv](https://docs.astral.sh/uv/).

```bash
uv venv -p 3.12 .venv && uv pip install -p .venv -r requirements.txt -e .
docker build -t raincheck-r:dev -f docker/r.Dockerfile docker
uv venv -p 3.12 airflow/.venv && uv pip install -p airflow/.venv -r airflow/requirements.txt   # pipelines only
scripts/fetch_raw.sh 1970 2025          # downloads 9 GB, retains 1.4 GB (US rain only); resumable
evidence/run.sh spark-to-parquet scripts/spark.sh spark/to_parquet.py
scripts/models.sh                       # features, eval, production model, 41 yearly models (~40 min, 2 cores)
scripts/engine.sh                       # approval, simulations, replay, 2025 book, dbt (~20 min)
.venv/bin/python scripts/build-game.py  # game contract dataset (<1 min)
scripts/dev.sh                          # http://127.0.0.1:3300
```

## Architecture

```mermaid
flowchart LR
    noaa["NOAA GHCN-Daily files"] --> spark["Spark ingestion"]
    spark --> parquet["Parquet lake"]
    parquet --> dbt["dbt (DuckDB, Athena)"]
    parquet --> r["R (mgcv) rain model"]
    parquet --> sim["Spark storm simulations & capital"]
    r --> mlflow["MLflow approval"]
    mlflow --> tables["Probability tables"]
    tables --> api["Quote API (FastAPI)"]
    sim --> api
    sim --> dbt
    dbt --> web["Next.js app"]
    api --> web
    airflow["Airflow DAGs"] -. orchestrates .-> spark
    airflow -. orchestrates .-> r
    airflow -. orchestrates .-> dbt
```

| Component | Path |
|---|---|
| Rain probability model, evaluation, yearly models, report | `R/`, `report/` |
| Ingestion of 246M records and distributed simulations | `spark/` |
| Pricing, policy ledger, settlement, reserves, model registry | `raincheck/` |
| Pipeline DAGs and analytics models | `airflow/dags/`, `dbt/` |
| Next.js frontend | `web/` |
| Assumptions and archived versions | `config/` |
| Raw benchmark logs | `evidence/` |

## Interfaces

- **Play (`/`):** Clerk pricing game over 1 to 12 clients. You price weather contracts across 10 real historical years (2015–2024) against the rain model. Under the original 10-contract, 4-minimum rules, simulated-player tests showed fixed heuristics beat the model in ~25% of shifts, careful players in 58%, and experts in ~67% ([balance evaluation](docs/decisions/012-pricing-game.md)).
- **Map (`/map`):** Coverage calculator. Click or drag the pin, pick a date and rainfall threshold, and retrieve a live table-lookup quote settled against the nearest station.
- **Data (`/data`):** Four views: **Stress test** (20M-year held-out survival and decade breakdown), **1985–2025 replay** (year-end cash on hand and 41-year totals), **Example model run** (2,315 simulated 2025 policies settled on real rainfall), and **Model accuracy** (calibration curve and Brier score comparison).

## Benchmarks

Measured on 2 cores of a shared laptop-class machine; raw outputs live in `evidence/`. Customers, policies, and prices are simulated; weather observations are real.

| Metric | Result | Evidence |
|---|---|---|
| Raw weather ingestion | 245.7M rows (1970–2025) in 12.4 min | `spark-to-parquet` |
| Brier score improvement vs. historical baseline (0.10 in, 2015–2024) | 0.21% known stations (95% CI: 0.14–0.28); 1.07% across 153 unseen stations (0.83–1.35) | `model-evaluation` |
| Brier score improvement (0.25 and 0.50 in) | Known: 0.25% and 0.31%; unseen: 0.95% and 0.79% (all CIs above zero) | `model-evaluation` |
| Model calibration error | 0.4–0.75 percentage points; actual rain occurred 5–7% more often than predicted | `model-evaluation` |
| Correlated-event (storm) reserve model survival (20M simulated years, held-out periods) | Reserves sized on storms since 1995: 98.90%; since 1970: 99.46% (misses 99.5% target; 1970s–1980s storms are heavier, [details](docs/decisions/011-reserves-on-all-storms.md)). Apple M4, 27 Dec 2026 | `left-out-years` |
| Incremental reserve requirement (all storms since 1970 vs. since 1995) | +$91,392 per average book (+16%) | `left-out-years` |
| Independent-policy reserve model survival (4M simulated years) | 91.1% survived | `simulate-portfolios-all-storms` |
| Failure decomposition (independent-policy model, reserves since 1995) | ~6 of 8 failure points from storm correlation; ~2 from underestimated rain probability | `storm-share` |
| Daily exposure limits (simulated) | No effect on default book; 18% less capital per premium dollar when concentrated in one stormy region | `simulate-books` |
| Historical replay (1985–2025, 0.10 in) | Independent-policy model insolvent in 5/41 years; correlated-event model in 0/41 | `replay` |
| Settlement verification | 90 random policies matched independent checks against raw NOAA rows | `settlement-check` |
| Airflow pipelines (local copy) | `daily` 75 s (idempotent rerun); `backfill` 2024 deterministic; `monthly` approved valid model and rejected invalid; `monitoring` succeeded | `airflow-*` |
| Quote API latency under load | 1 caller: 2.3 ms median, 4.0 ms p95; 10 callers: 31 / 60 ms; 50 callers: 165 / 222 ms; 0 errors | `load-quotes` |
| Concurrent purchase race (10 buyers, 1 remaining slot) | 1 sale, 9 refusals | `load-quotes` |

**Spark vs. single-process Python** (identical simulation function, 20,000 simulated years × 4 insurers per portfolio; excludes Spark startup and loading):

| Portfolios | Single Python | Spark (2 cores) | Speedup |
|---|---|---|---|
| 4 | 13.3 s | 9.7 s | 1.4x |
| 16 | 44.1 s | 28.3 s | 1.6x |
| 64 | 175.6 s | 95.3 s | 1.8x |

Cluster-scale speedup has not been measured. AWS deployment has never been executed.

## Common Commands

| Command | Description |
|---|---|
| `.venv/bin/python -m pytest` | Runs test suite (skips tests requiring missing data, Docker, or Spark) |
| `PW=<playwright-core folder> node web/scripts/walk.mjs` | Runs headless Chrome end-to-end checks; point `RAINCHECK_DATA` at a copy of `data/` |
| `.venv/bin/python scripts/load-quotes.py http://127.0.0.1:8300 15` | Load-tests quote and buy endpoints (run on a copy; writes simulated policies) |
| `.venv/bin/python scripts/game-balance.py` | Evaluates game balance with simulated players (~30 s) |
| `.venv/bin/python -m raincheck.registry check m-2026-12` | Scores a model's tables on post-training data |

Full command reference (Airflow, dbt/engine flags, MLflow UI, R report, rollback, storm share): [docs/commands.md](docs/commands.md).

## Screenshots & Links

<details><summary>Additional screenshots</summary>

![End-of-shift profit comparison](docs/images/game-end.png)
![Rain coverage calculator map](docs/images/map.png)
![1985–2025 historical replay](docs/images/years.png)
![1,000-year simulated failure comparison](docs/images/storms.png)
<img src="docs/images/phone.png" alt="Mobile pricing contract view" width="300">
</details>

[R report](report/exploration.html) · [Data rules](docs/data-quality.md) · [Decisions](docs/decisions) · [Planned tests](docs/decisions/008-planned-tests.md) · [Command reference](docs/commands.md) · [Q&A](docs/interview.md) · [AWS runbook](docs/aws-runbook.md) · [Status](STATUS.md)

Data: NOAA GHCN-Daily (Menne et al., 2012). Font and map shapes: [licences](web/licenses/README.md).
