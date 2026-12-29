"""The AWS files, checked without AWS: table names and columns against the local data, and the Spark script against stand-in commands."""
import gzip, json, os, pathlib, re, subprocess, sys, types

import jinja2, pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
TF = (ROOT / "infra/terraform/main.tf").read_text()


def glue_columns():
    return {name: re.findall(r'\["(\w+)", "\w+"\]', body) for name, body in re.findall(r"^    (\w+) *= \[(\[.*?\])\]$", TF, re.S | re.M)}


def lake(name, target, partitioned=False):
    macro = (ROOT / "dbt/macros/lake.sql").read_text().split("{% test")[0]
    call = f"{{{{ lake('{name}', {str(partitioned).lower()}) }}}}"
    return jinja2.Environment().from_string(macro + call).render(target=types.SimpleNamespace(type=target), env_var=lambda _: "L").strip()


def test_every_source_has_a_glue_table():
    used = {m for f in (ROOT / "dbt/models").rglob("*.sql") for m in re.findall(r"lake\('([^']+)'", f.read_text())}
    for name in used:
        table = re.fullmatch(r'"raincheck_lake"\."(\w+)"', lake(name, "athena"))
        assert table and table[1] in glue_columns(), name
    assert lake("app/ledger", "duckdb") == "read_parquet('L/app/ledger.parquet')"


def test_glue_columns_match_the_policy_tables(tmp_path, monkeypatch):
    from raincheck import book, jobs
    import pyarrow.parquet as pq
    monkeypatch.setattr(jobs, "DATA", tmp_path)
    jobs.export(book.connect(tmp_path / "app.db"))
    for t in ("policies", "settlements", "ledger"):
        assert glue_columns()[f"app_{t}"] == pq.read_schema(tmp_path / f"lake/app/{t}.parquet").names


@pytest.mark.parametrize("state", ["SUCCESS", "FAILED"])
def test_spark_script_submits_and_reads_the_result_back(tmp_path, state):
    (tmp_path / "scripts").mkdir()
    (tmp_path / "spark").mkdir()
    (tmp_path / "scripts/spark-aws.sh").write_text((ROOT / "scripts/spark-aws.sh").read_text())
    (tmp_path / "spark/simulate.py").write_text("")
    for f in ("raincheck", "config", "data/lake/settlement_daily", "data/lake/stations.parquet"):
        p = tmp_path / f
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text("") if "." in f else p.mkdir()
    out = tmp_path / "build"
    out.mkdir()
    (out / "env-aarch64.tar.gz").write_text("stand-in")  # so that nothing is downloaded
    log = gzip.compress(('noise\n' + json.dumps({"engine": "spark", "seconds": 5.0}, indent=1) + "\n").encode())
    (tmp_path / "stdout.gz").write_bytes(log)
    fake = tmp_path / "bin"
    fake.mkdir()
    (fake / "terraform").write_text("#!/bin/sh\necho mock\n")
    (fake / "aws").write_text(f"""#!{sys.executable}
import json, shutil, sys
a = sys.argv[1:]
open("{tmp_path}/calls", "a").write(json.dumps(a) + "\\n")
if "start-job-run" in a: print("job1")
elif "get-job-run" in a: print("{state}" if "text" in a else json.dumps({{"jobRun": {{"billedResourceUtilization": {{"vCPUHour": 1}}}}}}))
elif a[:2] == ["s3", "cp"] and a[2].endswith("stdout.gz"): shutil.copy("{tmp_path}/stdout.gz", a[3])
""")
    for f in fake.iterdir():
        f.chmod(0o755)
    env = os.environ | {"PATH": f"{fake}:{os.environ['PATH']}", "AWS_BUILD": str(out), "POLL": "0", "ARCH": "aarch64"}
    run = lambda *a: subprocess.run(["bash", "scripts/spark-aws.sh", "spark/simulate.py", *a], cwd=tmp_path, env=env, capture_output=True, text=True)
    assert run("--out", "x.json").returncode == 2 and not (tmp_path / "calls").exists()  # refused before anything is sent
    r = run("--portfolios", "2000", "--years", "20000")
    calls = [json.loads(x) for x in (tmp_path / "calls").read_text().splitlines()]
    start = next(c for c in calls if "start-job-run" in c)
    job = json.loads(start[start.index("--job-driver") + 1])["sparkSubmit"]
    assert job["entryPointArguments"] == ["--portfolios", "2000", "--years", "20000"]
    conf = job["sparkSubmitParameters"]
    assert "env.tar.gz#env" in conf and "job.tar.gz#job" in conf and "spark.default.parallelism=32" in conf
    assert "--execution-timeout-minutes" in start
    if state == "FAILED":
        assert r.returncode == 1 and not (tmp_path / "data/sim/aws/job1.json").exists()
    else:
        assert r.returncode == 0, r.stderr
        res = json.loads((tmp_path / "data/sim/aws/job1.json").read_text())
        assert res["seconds"] == 5.0 and res["billed"] == {"vCPUHour": 1} and res["wall_seconds"] >= 0
