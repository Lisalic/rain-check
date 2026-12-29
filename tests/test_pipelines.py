"""One test per way a pipeline can fail. Everything happens in temporary folders with invented data."""
import datetime as dt, gzip, hashlib, json, os, pathlib, shutil, signal, subprocess, sys, time, types
import duckdb, pandas as pd, pytest

import raincheck.book as book
import raincheck.checks as checks
import raincheck.jobs as jobs
import raincheck.registry as registry

REPO = pathlib.Path(__file__).resolve().parents[1]


def row(day, value=10, station="USW00000001", m="", q="", s="W", obs="2400"):
    return f"{station},{day},PRCP,{value},{m},{q},{s},{obs}\n"


def land(folder, year, lines):
    folder.mkdir(parents=True, exist_ok=True)
    (folder / f"us_prcp_{year}.csv.gz").write_bytes(gzip.compress("".join(lines).encode()))


def hashes(folder):
    return {str(f.relative_to(folder)): hashlib.sha256(f.read_bytes()).hexdigest() for f in sorted(folder.rglob("*")) if f.is_file()}


def project(tmp_path, *files):
    """A copy of some scripts in an empty project folder, so that they cannot reach the real data."""
    for f in files:
        (tmp_path / f).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(REPO / f, tmp_path / f)
    return tmp_path


# Bad files

def test_missing_year_stops_the_backfill(tmp_path):
    land(tmp_path / "raw", 2023, [row("20230101")])
    r = subprocess.run([sys.executable, "-m", "raincheck.checks", "raw", "2023", "2024"], cwd=REPO, capture_output=True, text=True, env={**os.environ, "RAINCHECK_DATA": str(tmp_path)})
    assert r.returncode and "us_prcp_2024.csv.gz is missing" in r.stderr


@pytest.mark.parametrize("bad,why", [
    ("USW00000001,20250101,PRCP,10,,,W,2400,x\n", "8 columns"),
    (row("20250101", q="T"), None),                                  # a quality flag T is real, and only counted
    (row("20250101", m="Z"), "unexpected row"),                      # measurement and quality flag changed places
    ("USW00000001,20250101,PRCP,,10,,W,2400\n", "unexpected row"),   # value and flag changed places
    ("20250101,USW00000001,PRCP,10,,,W,2400\n", "unexpected row"),   # station and date changed places
    (row("20250101", s="2400", obs="W"), "unexpected row"),          # source and time changed places
])
def test_changed_columns_are_caught_on_any_row(tmp_path, bad, why):
    lines = [row("20250101")] * 3000
    lines[1502] = bad  # not one of the rows an every-50th sample would read
    land(tmp_path, 2025, lines)
    if why is None:
        assert checks.raw(2025, tmp_path)["rows_checked"] == 3000
    else:
        with pytest.raises(checks.BadData, match=why):
            checks.raw(2025, tmp_path)


CURL = """#!/usr/bin/env python3
import os, sys, pathlib
a, box = sys.argv[1:], pathlib.Path(os.environ["FAKE_NOAA"])
url = next(x for x in a if x.startswith("http"))
body = (box / url.rsplit("/", 1)[1]).read_bytes()
if "-sfI" in a:
    print(f'HTTP/1.1 200 OK\\nETag: "v1"\\nLast-Modified: today\\nContent-Length: {len(body)}')
    sys.exit(0)
cut = (box / "cut").exists() and (box / "cut").read_text() in url
data = body[: len(body) // 2] if cut else body
if "-o" in a:
    pathlib.Path(a[a.index("-o") + 1]).write_bytes(data)
else:
    sys.stdout.buffer.write(data)
sys.exit(18 if cut and url.endswith(".txt") else 0)
"""


@pytest.mark.parametrize("cut", ["2025.csv.gz", "ghcnd-stations.txt"])
def test_cut_off_download_never_replaces_a_good_file(tmp_path, cut):
    root = project(tmp_path / "p", "scripts/fetch_raw.sh")
    noaa, bin_ = tmp_path / "noaa", tmp_path / "bin"
    noaa.mkdir()
    bin_.mkdir()
    (bin_ / "curl").write_text(CURL)
    (bin_ / "curl").chmod(0o755)
    for f in ("ghcnd-stations.txt", "ghcnd-inventory.txt", "readme.txt"):
        (noaa / f).write_text("a line\n" * 100)
    land(noaa, 2025, [row("20250101", i) for i in range(500)])
    (noaa / "us_prcp_2025.csv.gz").rename(noaa / "2025.csv.gz")
    (noaa / "cut").write_text(cut)
    fetch = lambda: subprocess.run(["bash", str(root / "scripts/fetch_raw.sh"), "2025", "2025"], capture_output=True, text=True,
                                   env={**os.environ, "PATH": f"{bin_}:{os.environ['PATH']}", "FAKE_NOAA": str(noaa), "MIN_ROWS": "1", "REFRESH": "1"})
    raw = root / "data/raw"
    assert fetch().returncode
    assert not (raw / "us_prcp_2025.csv.gz").exists()
    assert cut == "2025.csv.gz" or not (raw / cut).exists()
    (noaa / "cut").unlink()
    assert fetch().returncode == 0
    assert checks.raw(2025, raw)["rows_checked"] == 500 and (raw / "ghcnd-stations.txt").read_text() == "a line\n" * 100
    assert "2025 unchanged" in fetch().stdout


def test_dbt_does_not_build_on_a_failed_export(tmp_path):
    root = project(tmp_path, "scripts/dbt.sh")
    (root / "dbt").mkdir()
    (root / ".venv/bin").mkdir(parents=True)
    for name, body in (("python", "exit 1"), ("dbt", f"touch {root}/built")):
        (root / f".venv/bin/{name}").write_text(f"#!/bin/sh\n{body}\n")
        (root / f".venv/bin/{name}").chmod(0o755)
    assert subprocess.run(["bash", str(root / "scripts/dbt.sh"), "build"]).returncode
    assert not (root / "built").exists()


# Running twice and dying half way

def test_settling_twice_and_after_a_kill_pays_once(tmp_path, monkeypatch):
    monkeypatch.setattr(book, "DATA", tmp_path)
    monkeypatch.setattr(jobs, "DATA", tmp_path)
    (tmp_path / "lake/settlement_daily/year=2025").mkdir(parents=True)
    pd.DataFrame({"station": "A", "date": [dt.date(2025, 2, 1), dt.date(2025, 2, 2)], "prcp_tenths_mm": [90, 90]}).to_parquet(tmp_path / "lake/settlement_daily/year=2025/a.parquet")
    db = book.connect(tmp_path / "app.db")
    for i, day in enumerate(("2025-02-01", "2025-02-02")):
        db.execute("INSERT INTO quotes VALUES(?,?,?,?,?)", (f"q{i}", "x", "{}", "{}", 100))
        db.execute("INSERT INTO policies VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)", (f"p{i}", f"q{i}", "2025-01-01", day, "A", None, "Central", 25, 1000, 100, 0.3, "m", "v", 0))

    class Killed:  # the job dies between recording the second outcome and writing its ledger line
        outcomes = 0

        def execute(self, sql, *a):
            if sql.startswith("INSERT INTO ledger"):
                self.outcomes += 1
                if self.outcomes == 2:
                    db.execute("ROLLBACK")
                    raise KeyboardInterrupt
            return db.execute(sql, *a)

    with pytest.raises(KeyboardInterrupt):
        book.settle(Killed(), dt.date(2025, 3, 1))
    assert book.settle(db, dt.date(2025, 3, 1))["paid"] == 1
    jobs.export(db)
    before = [db.execute(f"SELECT * FROM {t} ORDER BY 1").fetchall() for t in ("settlements", "ledger")]
    assert book.settle(db, dt.date(2025, 3, 1))["due"] == 0
    assert before == [db.execute(f"SELECT * FROM {t} ORDER BY 1").fetchall() for t in ("settlements", "ledger")]
    assert db.execute("SELECT SUM(cents) FROM ledger").fetchone()[0] == -2000


SPARK = (REPO / ".venv/bin/spark-submit").exists() and shutil.which("java")


@pytest.mark.skipif(not SPARK, reason="Spark is not installed")
def test_spark_killed_in_the_middle_of_a_write(tmp_path):
    root = project(tmp_path, "scripts/spark.sh", "spark/to_parquet.py", "config/log4j2.properties")
    (root / ".venv").symlink_to(REPO / ".venv")
    out = root / "data/lake/prcp"

    def write(value):
        for y in (2023, 2024):
            land(root / "data/raw", y, [row(f"{y}0101", value, f"USW{i:08d}") for i in range(150000)])

    command = ["bash", str(root / "scripts/spark.sh"), "spark/to_parquet.py", "--years", "2023-2024"]
    env = {**os.environ, "MEM": "600m"}
    table = lambda: duckdb.sql(f"SELECT year, count(*), sum(prcp_tenths_mm) FROM read_parquet('{out}/*/*.parquet', hive_partitioning=true) GROUP BY 1 ORDER BY 1").fetchall()
    write(1)
    r = subprocess.run(command, env=env, capture_output=True, text=True)
    assert r.returncode == 0, f"Spark failed ({r.returncode}):\nSTDOUT:\n{r.stdout[-3000:]}\nSTDERR:\n{r.stderr[-3000:]}"
    old = table()
    write(2)
    p = subprocess.Popen(command, env=env, start_new_session=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    while p.poll() is None and not list(out.glob(".spark-staging-*")):
        time.sleep(0.01)
    assert p.poll() is None, "Spark finished before it could be killed"
    os.killpg(p.pid, signal.SIGKILL)
    p.wait()
    assert list(out.glob(".spark-staging-*")) and table() == old
    r = subprocess.run(command, env=env, capture_output=True, text=True)
    assert r.returncode == 0, f"Spark failed ({r.returncode}):\nSTDOUT:\n{r.stdout[-3000:]}\nSTDERR:\n{r.stderr[-3000:]}"
    assert table() == [(2023, 150000, 300000), (2024, 150000, 300000)]


# The model registry, with small invented evaluation files

def evaluation(folder, kind="full", brier=0.130, lo=0.001, skip=()):
    folder.mkdir(parents=True, exist_ok=True)
    groups = ("known stations", "unseen stations")
    for t, suffix in registry.THRESHOLDS.items():
        e = {"kind": kind, "train": [1985, 2014], "test": [2015, 2024],
             "improvement_over_baseline": [{"group": g, "improvement": 0.002, "lo": lo if t not in skip else -0.001, "hi": 0.003} for g in groups],
             "overall": [{"method": m, "group": g, "brier": brier, "log_loss": 0.4} for m in ("model", "baseline") for g in groups],
             "calibration_error": [{"method": "model", "group": g, "ece": 0.007} for g in groups]}
        (folder / f"eval_{kind}{suffix}.json").write_text(json.dumps(e))
        (folder / f"calibration_{kind}{suffix}.json").write_text(json.dumps([brier]))


def model(data, run_id):
    (data / "models" / run_id).mkdir(parents=True, exist_ok=True)
    (data / "models" / run_id / "info.json").write_text(json.dumps({"run_id": run_id, "trained_through": 2024}))
    tables(data, run_id, 0.2)
    if not (data / "lake/model_bins").exists():  # one year after training, in which it rained on 20% of days
        (data / "lake/model_bins/year=2025").mkdir(parents=True)
        pd.DataFrame([(s, b, 400, 80 + d, 80 + d, 80 + d) for s in ("A", "B") for b in range(73) for d in (60 * (-1) ** b,)], columns=["station", "bin", "n", "wet10", "wet25", "wet50"]).to_parquet(data / "lake/model_bins/year=2025/a.parquet")


def tables(data, run_id, p, bins=73):
    """Probabilities near p that follow the invented seasons: more rain in even bins than in odd ones."""
    pd.DataFrame([(s, b, t, p * (1 + 0.5 * (-1) ** b), 0.01) for s in ("A", "B") for b in range(bins) for t in registry.THRESHOLDS], columns=["station", "bin", "threshold", "p", "se"]).to_parquet(data / f"models/{run_id}/probs.parquet")


@pytest.fixture(scope="module")
def empty_mlflow(tmp_path_factory):
    d = tmp_path_factory.mktemp("mlflow")
    was, registry.DATA = registry.DATA, d
    registry.client()
    registry.DATA = was
    return d / "mlflow.db"


@pytest.fixture
def reg(tmp_path, monkeypatch, empty_mlflow):
    """A project with a live model m-1, its evaluation shown, and no 0.25 or 0.50 metrics for it, like today's."""
    import sqlite3
    monkeypatch.setattr(registry, "DATA", tmp_path)
    monkeypatch.delenv("EVAL_OUT", raising=False)
    shutil.copy(empty_mlflow, tmp_path / "mlflow.db")
    with sqlite3.connect(tmp_path / "mlflow.db") as db:  # the template's experiment points at the template's folder
        db.execute("UPDATE experiments SET artifact_location=? WHERE name='rain'", ((tmp_path / "mlartifacts").as_uri(),))
    c = registry.client()
    model(tmp_path, "m-1")
    evaluation(tmp_path / "models", brier=0.131)
    with registry.mlflow.start_run() as r:
        registry.mlflow.log_metrics({"brier_known": 0.131})
    v = c.create_model_version(registry.NAME, "x", r.info.run_id, tags={"kind": "full", "run_id": "m-1", "decision": "approved", "reason": "passed every check"})
    registry.set_live(c, v.version, "first")

    def candidate(run_id, **kw):
        model(tmp_path, run_id)
        evaluation(tmp_path / f"models/{run_id}-eval", **kw)
        monkeypatch.setenv("EVAL_OUT", str(tmp_path / f"models/{run_id}-eval"))

    return types.SimpleNamespace(data=tmp_path, c=c, candidate=candidate)


def current(data):
    """What prices use and what the app shows."""
    return {f.name: f.read_text() for f in (data / "models").iterdir() if f.is_file()}


@pytest.mark.parametrize("why,kw", [("at 0.25 inch", {"skip": ("0.25",)}), ("at 0.50 inch", {"skip": ("0.50",)}), ("not worse than the live model", {"brier": 0.14})])
def test_refused_candidate_changes_nothing(reg, why, kw):
    reg.candidate("m-2", **kw)
    before = hashes(reg.data / "models")
    assert not registry.propose("full", "m-2")
    assert hashes(reg.data / "models") == before
    assert why in registry.history()[-1]["reason"]


@pytest.mark.parametrize("why,kw", [("rain on later years", {"p": 0.001}), ("rain on later years", {"p": 0.3}), ("complete probabilities", {"p": 0.2, "bins": 70}), ("complete probabilities", {"p": float("nan")})])
def test_a_candidate_with_bad_tables_is_refused_whatever_its_evaluation_says(reg, why, kw):
    reg.candidate("m-2")
    tables(reg.data, "m-2", **kw)
    before = hashes(reg.data / "models")
    assert not registry.propose("full", "m-2")
    assert hashes(reg.data / "models") == before and why in registry.history()[-1]["reason"]


def test_a_candidate_without_later_data_cannot_be_judged(reg):
    reg.candidate("m-2")
    (reg.data / "models/m-2/info.json").write_text('{"trained_through": 2025}')
    before = hashes(reg.data / "models")
    with pytest.raises(ValueError, match="too few"):
        registry.propose("full", "m-2")
    assert hashes(reg.data / "models") == before


def test_approval_switches_files_and_rollback_brings_them_back(reg):
    old = current(reg.data)
    reg.candidate("m-2")
    assert registry.propose("full", "m-2")
    now = current(reg.data)
    assert json.loads(now["live.json"])["run_id"] == "m-2"
    for f in registry.shown("full"):
        assert now[f] == (reg.data / "models/m-2-eval" / f).read_text() != old[f]
    metrics = reg.c.get_run(reg.c.get_model_version(registry.NAME, 2).run_id).data.metrics
    assert {"brier_known", "brier_known_0.25", "ece_unseen_0.50"} <= set(metrics)
    registry.set_live(reg.c, reg.c.get_model_version_by_alias(registry.NAME, "previous").version, "rolled back")
    assert {k: v for k, v in current(reg.data).items() if k != "live.json"} == {k: v for k, v in old.items() if k != "live.json"}


def test_proposing_the_same_run_twice(reg):
    reg.candidate("m-2")
    assert registry.propose("full", "m-2")
    registry.set_live(reg.c, "1", "rolled back")
    before = current(reg.data)
    assert registry.propose("full", "m-2")
    assert len(registry.history()) == 2 and current(reg.data) == before  # no new version, and the rollback stands


def test_killed_between_the_files_and_live_json(reg, monkeypatch):
    reg.candidate("m-2")
    replace = pathlib.Path.replace

    def die(self, target):
        if self.name == "live.json.tmp":
            raise KeyboardInterrupt
        return replace(self, target)

    with monkeypatch.context() as m:
        m.setattr(pathlib.Path, "replace", die)
        with pytest.raises(KeyboardInterrupt):
            registry.propose("full", "m-2")
    assert json.loads((reg.data / "models/live.json").read_text())["run_id"] == "m-1"
    assert registry.propose("full", "m-2")
    assert json.loads((reg.data / "models/live.json").read_text())["run_id"] == "m-2" and len(registry.history()) == 2


@pytest.mark.parametrize("broken", ["model", "evaluation"])
def test_unfinished_candidate_is_not_proposed(reg, broken):
    reg.candidate("m-2")
    (reg.data / ("models/m-2/info.json" if broken == "model" else "models/m-2-eval/calibration_full_0.50.json")).unlink()
    before = hashes(reg.data / "models")
    with pytest.raises(FileNotFoundError):
        registry.propose("full", "m-2")
    assert hashes(reg.data / "models") == before and len(registry.history()) == 1


def test_monitor_watches_every_threshold(tmp_path, monkeypatch):
    monkeypatch.setattr(checks, "DATA", tmp_path)
    st = [f"S{i}" for i in range(301)]
    frames = {f"lake/settlement_daily/year={y}": pd.DataFrame({"station": st, "date": dt.date(y, 1, 1), "prcp_tenths_mm": 0}) for y in (2024, 2025)}
    frames["lake/model_bins/year=2025"] = pd.DataFrame({"station": st, "year": 2025, "bin": 0, "n": 5, "wet10": 1, "wet25": 1, "wet50": 1})
    for folder, frame in frames.items():
        (tmp_path / folder).mkdir(parents=True)
        (frame if "bins" in folder else frame.assign(year=int(folder[-4:]))).to_parquet(tmp_path / folder / "a.parquet")
    for folder, p in (("walk", 0.2), ("walk_0.25", 0.1), ("walk_0.50", 0.2)):
        (tmp_path / "models" / folder).mkdir(parents=True)
        pd.DataFrame({"station": st, "bin": 0, "p": p}).to_parquet(tmp_path / f"models/{folder}/2025.parquet")
    r = checks.monitor(dt.date(2025, 1, 2))
    assert (r["calibration_ratio"], r["calibration_ratio_0.25"], r["calibration_ratio_0.50"]) == (1.0, 2.0, 1.0)
    assert r["alerts"] == ["it rains much more or less often than the model says at 0.25 inch"]
    # Without a replay model for the year, the live model is watched.
    shutil.rmtree(tmp_path / "models")
    (tmp_path / "models/m-1").mkdir(parents=True)
    (tmp_path / "models/live.json").write_text('{"run_id": "m-1"}')
    pd.concat([pd.DataFrame({"station": st, "bin": 0, "p": p, "threshold": t}) for t, p in (("0.10", 0.2), ("0.25", 0.2), ("0.50", 0.1))]).to_parquet(tmp_path / "models/m-1/probs.parquet")
    assert checks.monitor(dt.date(2025, 1, 2))["alerts"] == ["it rains much more or less often than the model says at 0.50 inch"]


# The order of the DAG tasks, read with stand-ins for Airflow so that the package is not needed

def load_dags(monkeypatch):
    dags, here = {}, []

    class Task:
        def __init__(self, task_id, bash_command="", **kw):
            self.task_id, self.command, self.kw, self.after = task_id, bash_command, kw, set()
            here[-1][task_id] = self

        def __rshift__(self, other):
            other.after.add(self.task_id)
            return other

    def dag(**kw):
        def wrap(f):
            def build():
                here.append({})
                f()
                dags[f.__name__] = types.SimpleNamespace(tasks=here.pop(), kw=kw)
            return build
        return wrap

    fake = {"airflow": {}, "airflow.sdk": {"dag": dag, "task": lambda f: lambda: Task(f.__name__), "Param": lambda default, **kw: default},
            "airflow.providers": {}, "airflow.providers.standard": {}, "airflow.providers.standard.operators": {}, "airflow.providers.standard.operators.bash": {"BashOperator": Task}}
    for name, stuff in fake.items():
        m = types.ModuleType(name)
        m.__dict__.update(stuff)
        monkeypatch.setitem(sys.modules, name, m)
    exec(compile((REPO / "airflow/dags/rain_check.py").read_text(), "rain_check", "exec"), {"__file__": str(REPO / "airflow/dags/rain_check.py")})
    return dags


def test_nothing_runs_after_a_failed_step(monkeypatch):
    dags = load_dags(monkeypatch)
    chains = {"daily": ["fetch", "validate", "to_parquet", "features", "settle", "dbt_build"], "backfill": ["fetch", "validate", "to_parquet", "features", "dbt_build"],
              "monthly": ["evaluate", "train", "propose"]}
    for name, chain in chains.items():
        t = dags[name].tasks
        assert list(t) == chain and all(t[b].after == {a} for a, b in zip(chain, chain[1:])), name
        # Airflow's default is to run a task only if the one before it succeeded. Nothing may override that.
        assert not any("trigger_rule" in x.kw for x in t.values()) and "trigger_rule" not in dags[name].kw["default_args"]


def test_daily_still_reads_last_year_in_january(monkeypatch):
    jinja2 = pytest.importorskip("jinja2")
    t = load_dags(monkeypatch)["daily"].tasks
    show = lambda name, day: jinja2.Template(t[name].command).render(logical_date=day, macros=dt)
    assert "fetch_raw.sh 2026 2027" in show("fetch", dt.datetime(2027, 1, 20)) and "--years 2026-2027" in show("to_parquet", dt.datetime(2027, 1, 20))
    assert "raw 2026 2027" in show("validate", dt.datetime(2027, 1, 20)) and "fetch_raw.sh 2026 2026" in show("fetch", dt.datetime(2026, 12, 23))


def test_monthly_never_touches_the_live_run(monkeypatch):
    d = load_dags(monkeypatch)["monthly"]
    run = "m-{{ (logical_date or macros.datetime.now()).strftime('%Y-%m-%d') }}"
    out = f"EVAL_OUT=data/models/{run}-eval "
    assert d.tasks["evaluate"].command == out + "scripts/r.sh Rscript --no-site-file R/evaluate.R {{ params.kind }}"
    assert f"R/train.R {run} " in d.tasks["train"].command and d.tasks["train"].command.endswith(" {{ params.kind }}")
    assert d.tasks["propose"].command.startswith(out) and d.tasks["propose"].command.endswith("propose {{ params.kind }} " + run)
    assert d.kw["params"] == {"kind": "full"}
