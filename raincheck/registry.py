"""Model approval. A candidate sets prices only if it passes fixed checks; otherwise the old model stays and the reason is kept.
python -m raincheck.registry propose <kind> [run_id] | promote <run_id> | rollback | check <run_id> | list"""
import datetime as dt, json, os, pathlib, sys, tempfile

os.environ.setdefault("MLFLOW_DISABLE_AGENT_HINT", "1")
import duckdb, mlflow
from mlflow import MlflowClient

from .config import DATA, ROOT, assumptions

NAME = "rain-probability"
MIN_DAYS = 50_000  # station days needed to judge a model, about two months of all stations
THRESHOLDS = {"0.10": "", "0.25": "_0.25", "0.50": "_0.50"}  # suffix of file and metric names
GATES = {"better than the baseline on known stations": lambda n, live: n["improvement_known_lo"] > 0,
         "better than the baseline on unseen stations": lambda n, live: n["improvement_unseen_lo"] > 0,
         "calibration error at most 0.015": lambda n, live: n["ece_known"] <= 0.015 and n["ece_unseen"] <= 0.015,
         "not worse than the live model": lambda n, live: live is None or n["brier_known"] <= live["brier_known"] + 0.0002}


# The evaluation above judges the recipe on models of its own. These checks judge the very tables that would set prices.
OWN = {"its tables are complete probabilities": lambda n: n["own_complete"] == 1,
       "its tables beat a constant average on later years": lambda n: n["own_brier"] < n["own_brier_constant"],
       "rain on later years within 0.8 to 1.25 times its tables": lambda n: 0.8 <= n["own_ratio"] <= 1.25,
       "its tables are not worse than the live ones on later years": lambda n: "own_brier_live" not in n or n["own_brier_shared"] <= n["own_brier_live"] + 0.0002}


def own_metrics(run_id, live_run=None):
    """Scores a model's own probability tables on the years after its training, next to the live tables on the same days."""
    con, models = duckdb.connect(), DATA / "models"
    info = lambda r: json.loads((models / r / "info.json").read_text())
    probs = lambda r: f"(SELECT station, bin, threshold, p FROM '{models}/{r}/probs.parquet')"
    after = info(run_id)["trained_through"]
    bins = lambda y: f"(SELECT station, bin, n, wet10, wet25, wet50 FROM '{DATA}/lake/model_bins/*/*.parquet' WHERE year>{int(y)})"
    out = {}
    for t, suffix in THRESHOLDS.items():
        w = f"wet{t[2:]}"
        brier = lambda p, w=w: f"sum({w}*(1-{p})*(1-{p})+(n-{w})*{p}*{p})/sum(n)"
        rows, stations, bad = con.execute(f"SELECT count(*), count(DISTINCT station), count(*) FILTER (p IS NULL OR isnan(p) OR p<=0 OR p>=1) FROM {probs(run_id)} WHERE threshold='{t}'").fetchone()
        n, b, ratio, wet = con.execute(f"SELECT sum(n), {brier('p')}, sum({w})/sum(n*p), sum({w})/sum(n) FROM {bins(after)} JOIN {probs(run_id)} USING (station, bin) WHERE threshold='{t}'").fetchone()
        if not n or n < MIN_DAYS:
            raise ValueError(f"{int(n or 0)} station days after {after}, the last training year of {run_id}: too few to judge it")
        part = {"own_complete": int(bad == 0 and rows == stations * 73), "own_days": n, "own_brier": b, "own_ratio": ratio, "own_brier_constant": wet * (1 - wet)}
        if live_run and live_run != run_id:
            both = con.execute(f"""SELECT {brier('a.p')}, {brier('l.p')} FROM {bins(max(after, info(live_run)['trained_through']))} JOIN {probs(run_id)} a USING (station, bin)
                JOIN {probs(live_run)} l USING (station, bin, threshold) WHERE threshold='{t}'""").fetchone()
            part |= {"own_brier_shared": both[0], "own_brier_live": both[1]} if both[0] is not None else {}
        out |= {k + suffix: 9.0 if v is None else float(v) for k, v in part.items()}  # 9: nothing to score, fails every check
    return out


def shown(kind):
    """The evaluation and calibration files the app shows."""
    return [f"{stem}_{kind}{suffix}.json" for stem in ("eval", "calibration") for suffix in THRESHOLDS.values()]


def eval_dir():
    return ROOT / os.environ.get("EVAL_OUT", DATA / "models")


def live_version():
    f = DATA / "models/live.json"
    return str(json.loads(f.read_text())["version"]) if f.exists() else None


def client():
    uri = f"sqlite:///{DATA}/mlflow.db"
    mlflow.set_tracking_uri(uri)
    if not mlflow.get_experiment_by_name("rain"):
        mlflow.create_experiment("rain", artifact_location=(DATA / "mlartifacts").as_uri())
    mlflow.set_experiment("rain")
    c = MlflowClient()
    try:
        c.get_registered_model(NAME)
    except mlflow.exceptions.MlflowException:
        c.create_registered_model(NAME)
    return c


def metrics(kind):
    """The 0.10 evaluation and the metrics of all three thresholds, those of 0.25 and 0.50 with a suffix."""
    get = lambda rows, **k: next(r for r in rows if all(r[a] == b for a, b in k.items()))
    m, evals = {}, {}
    for t, suffix in THRESHOLDS.items():
        e = evals[t] = json.loads((eval_dir() / f"eval_{kind}{suffix}.json").read_text())
        for short, g in (("known", "known stations"), ("unseen", "unseen stations")):
            i = get(e["improvement_over_baseline"], group=g)
            part = {f"brier_{short}": get(e["overall"], method="model", group=g)["brier"], f"brier_baseline_{short}": get(e["overall"], method="baseline", group=g)["brier"],
                    f"log_loss_{short}": get(e["overall"], method="model", group=g)["log_loss"], f"improvement_{short}": i["improvement"], f"improvement_{short}_lo": i["lo"],
                    f"improvement_{short}_hi": i["hi"], f"ece_{short}": get(e["calibration_error"], method="model", group=g)["ece"]}
            m |= {k + suffix: v for k, v in part.items()}
    return evals["0.10"], m


def check_gates(m, live):
    failed = []
    for t, suffix in THRESHOLDS.items():
        new = {k[:len(k) - len(suffix)]: v for k, v in m.items() if k.endswith(suffix)}
        # A live model approved before a threshold was evaluated has nothing to compare with there.
        old = {"brier_known": live["brier_known" + suffix]} if live and "brier_known" + suffix in live else None
        failed += [g + (f" at {t} inch" if suffix else "") for g, ok in GATES.items() if not ok(new, old)]
        if "own_brier" in new:
            failed += [g + (f" at {t} inch" if suffix else "") for g, ok in OWN.items() if not ok(new)]
    return failed


def complete(run_id):
    d = DATA / "models" / run_id
    if not all((d / f).exists() for f in ("info.json", "probs.parquet")):
        raise FileNotFoundError(f"the model {run_id} is not complete in {d}")


def set_live(c, version, why):
    """Switches prices to a version. The files the app shows are swapped first and live.json last, each by rename."""
    v = c.get_model_version(NAME, version)
    complete(v.tags["run_id"])
    models, old = DATA / "models", live_version()
    if old and old != str(version):
        c.set_registered_model_alias(NAME, "previous", old)
        o = c.get_model_version(NAME, old)
        if not c.list_artifacts(o.run_id, "shown"):  # keep its files, so that a rollback can show them again
            for f in shown(o.tags["kind"]):
                if (models / f).exists():
                    c.log_artifact(o.run_id, str(models / f), "shown")
    c.set_registered_model_alias(NAME, "live", version)
    if c.list_artifacts(v.run_id, "shown"):
        with tempfile.TemporaryDirectory(dir=models) as tmp:
            for f in sorted(pathlib.Path(c.download_artifacts(v.run_id, "shown", tmp)).iterdir()):
                f.replace(models / f.name)
    tmp = models / "live.json.tmp"
    tmp.write_text(json.dumps({"run_id": v.tags["run_id"], "version": str(version), "kind": v.tags["kind"], "since": dt.datetime.now(dt.UTC).isoformat(), "why": why}))
    tmp.replace(models / "live.json")


def publish(c, v):
    set_live(c, v.version, "passed every check")
    c.set_model_version_tag(NAME, v.version, "published", "yes")


def propose(kind, run_id=None):
    c = client()
    first = run_id and min((v for v in c.search_model_versions(f"name='{NAME}'") if v.tags.get("run_id") == run_id), key=lambda v: int(v.version), default=None)
    if first:  # the same run again: the first decision stands
        ok = first.tags["decision"] == "approved"
        # Finish a switch that was interrupted, but never undo a later one or a rollback.
        if ok and "published" not in first.tags and int(first.version) > int(live_version() or 0):
            publish(c, first)
        print(json.dumps({"version": first.version, "kind": first.tags["kind"], "decision": first.tags["decision"], "reason": first.tags["reason"], "repeat": True}))
        return ok
    if run_id:
        complete(run_id)
    e, m = metrics(kind)
    files = [eval_dir() / f for f in shown(kind)]
    missing = [f.name for f in files if not f.exists()]
    if missing:
        raise FileNotFoundError(f"missing in {eval_dir()}: {', '.join(missing)}")
    try:
        live = c.get_run(c.get_model_version(NAME, live_version()).run_id).data.metrics if live_version() else None
    except mlflow.exceptions.MlflowException:
        live = None
    if run_id:
        f = DATA / "models/live.json"
        m |= own_metrics(run_id, json.loads(f.read_text())["run_id"] if f.exists() else None)
    failed = check_gates(m, live)
    with mlflow.start_run(run_name=f"{kind} {run_id or ''}".strip()) as r:
        mlflow.log_params({"kind": kind, "train": str(e["train"]), "test": str(e["test"]), "assumptions": assumptions()["version"], "run_id": run_id or ""})
        mlflow.log_metrics(m)
        mlflow.log_dict(e, "evaluation.json")
        for f in files:
            mlflow.log_artifact(str(f), "shown")
        man = DATA / "raw/manifest.csv"
        if man.exists():
            mlflow.log_artifact(str(man), "data_version")
        if run_id:
            mlflow.log_artifacts(str(DATA / "models" / run_id), "model")
        uri = mlflow.get_artifact_uri("model")
        rid = r.info.run_id
    v = c.create_model_version(NAME, uri, rid, tags={"kind": kind, "run_id": run_id or "", "decision": "rejected" if failed else "approved", "reason": "; ".join("failed: " + f for f in failed) or "passed every check"})
    if not failed and run_id:
        publish(c, v)
    print(json.dumps({"version": v.version, "kind": kind, "decision": "rejected" if failed else "approved", "failed": failed, "own": {k: round(v, 5) for k, v in m.items() if k.startswith("own")}}))
    return not failed


def history(c=None):
    c = c or client()
    lv = live_version()
    return [{"version": v.version, "kind": v.tags.get("kind"), "run_id": v.tags.get("run_id"), "decision": v.tags.get("decision"), "reason": v.tags.get("reason"), "live": str(v.version) == lv,
             "at": dt.datetime.fromtimestamp(v.creation_timestamp / 1000, dt.UTC).isoformat()} for v in sorted(c.search_model_versions(f"name='{NAME}'"), key=lambda v: int(v.version))]


if __name__ == "__main__":
    cmd, *a = sys.argv[1:]
    if cmd == "propose":
        propose(*a)
    elif cmd == "promote":
        c = client()
        v = next(h for h in reversed(history(c)) if h["run_id"] == a[0] and h["decision"] == "approved")
        set_live(c, v["version"], "promoted by hand")
    elif cmd == "rollback":
        c = client()
        try:
            before = c.get_model_version_by_alias(NAME, "previous").version
        except mlflow.exceptions.MlflowException:
            sys.exit("There is no earlier approved model to go back to.")
        set_live(c, before, "rolled back by hand")
    elif cmd == "check":  # scores a model's own tables, changes nothing
        own = own_metrics(a[0])
        sys.exit(print(json.dumps({"run_id": a[0], "failed": [g + s for s in THRESHOLDS.values() for g, ok in OWN.items() if not ok({k[:len(k) - len(s)]: v for k, v in own.items() if k.endswith(s)})], **own}, indent=1)))
    print(json.dumps(history(), indent=1))
