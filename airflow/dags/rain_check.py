"""Rain Check pipelines. Every task calls a command that can also be run by hand, and running any of them twice is safe."""
import os, pathlib
from datetime import datetime, timedelta

from airflow.sdk import Param, dag, task
from airflow.providers.standard.operators.bash import BashOperator

ROOT = pathlib.Path(os.environ.get("RAINCHECK_ROOT", pathlib.Path(__file__).resolve().parents[2]))
PY = f"{ROOT}/.venv/bin/python"
DEFAULTS = {"retries": 3, "retry_delay": timedelta(minutes=5), "retry_exponential_backoff": True, "execution_timeout": timedelta(hours=3)}


def sh(name, command, **kw):
    return BashOperator(task_id=name, bash_command=command, cwd=str(ROOT), append_env=True, **kw)


@dag(schedule="0 14 * * *", start_date=datetime(2026, 12, 1), catchup=False, default_args=DEFAULTS, max_active_runs=1, tags=["raincheck"])
def daily():
    """Fetch what NOAA changed, check it, rebuild this year's partition, settle due policies, refresh the dashboard tables."""
    # Readings of late December still arrive in January and February, so the year of 60 days ago is refreshed as well.
    day = "(logical_date or macros.datetime.now())"
    y, first = f"{{{{ {day}.year }}}}", f"{{{{ ({day} - macros.timedelta(days=60)).year }}}}"
    fetch = sh("fetch", f"REFRESH=1 MIN_ROWS=1000 scripts/fetch_raw.sh {first} {y}")
    check = sh("validate", f"{PY} -m raincheck.checks raw {first} {y}")
    lake = sh("to_parquet", f"scripts/spark.sh spark/to_parquet.py --years {first}-{y} --stats data/lake/daily_stats.json")
    feats = sh("features", f"scripts/spark.sh spark/features.py --years {first}-{y}")
    settle = sh("settle", f"{PY} -m raincheck.jobs settle")
    tables = sh("dbt_build", "scripts/dbt.sh build")
    fetch >> check >> lake >> feats >> settle >> tables


@dag(schedule="0 6 3 * *", start_date=datetime(2026, 12, 1), catchup=False, default_args=DEFAULTS, max_active_runs=1, tags=["raincheck"],
     params={"kind": Param("full", enum=["full", "no_season"])})
def monthly():
    """Evaluate, train and propose a new model. The registry keeps the old one if any check fails.

    The evaluation judges the recipe: trained to 2014, tested on 2015 to 2024. The proposal then also scores the candidate's own
    tables on the time after its training. The training years move once a year, so within a year only the readings after them are new.

    The run id and the evaluation folder come from the logical date, so a retry continues the same run and never
    touches the live model or what the app shows. To see a candidate refused, use the deliberately bad kind, with a
    date that has not been run before: dags test monthly 2027-01-03 -c '{"kind":"no_season"}'
    """
    day = "(logical_date or macros.datetime.now())"
    run = f"m-{{{{ {day}.strftime('%Y-%m-%d') }}}}"
    out = f"EVAL_OUT=data/models/{run}-eval"
    kind = "{{ params.kind }}"
    evaluate = sh("evaluate", f"{out} scripts/r.sh Rscript --no-site-file R/evaluate.R {kind}")
    train = sh("train", f"scripts/r.sh Rscript --no-site-file R/train.R {run} {{{{ {day}.year - 31 }}}} {{{{ {day}.year - 2 }}}} {kind}")
    propose = sh("propose", f"{out} {PY} -m raincheck.registry propose {kind} {run}")
    evaluate >> train >> propose


@dag(schedule=None, start_date=datetime(2026, 12, 1), catchup=False, default_args=DEFAULTS, tags=["raincheck"],
     params={"first": Param(2024, type="integer"), "last": Param(2025, type="integer")})
def backfill():
    """Rebuild any period from raw data. Partitions are replaced, so a second run gives the same tables."""
    rng = "{{ params.first }}-{{ params.last }}"
    a = sh("fetch", "scripts/fetch_raw.sh {{ params.first }} {{ params.last }}")
    check = sh("validate", f"{PY} -m raincheck.checks raw {{{{ params.first }}}} {{{{ params.last }}}}")
    b = sh("to_parquet", f"scripts/spark.sh spark/to_parquet.py --years {rng} --stats data/lake/backfill_stats.json")
    c = sh("features", f"scripts/spark.sh spark/features.py --years {rng}")
    a >> check >> b >> c >> sh("dbt_build", "scripts/dbt.sh build")


@dag(schedule="0 18 * * *", start_date=datetime(2026, 12, 1), catchup=False, default_args={"retries": 0}, tags=["raincheck"])
def monitoring():
    """Fails, and so alerts, on late data, unusual gaps, changed rain patterns or worsening calibration."""

    @task
    def freshness():
        import subprocess
        subprocess.run([PY, "-m", "raincheck.checks", "monitor"], cwd=ROOT, check=True)

    freshness()


daily(), monthly(), backfill(), monitoring()
