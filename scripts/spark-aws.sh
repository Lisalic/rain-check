#!/usr/bin/env bash
# The Spark simulation on EMR Serverless. NEVER RUN ON AWS, and it costs money: ask first. Steps: docs/aws-runbook.md
#   scripts/spark-aws.sh package        build the two archives in data/tmp/aws (downloads Python and wheels; no AWS)
#   scripts/spark-aws.sh upload-lake    copy the tables that dbt reads to S3
#   scripts/spark-aws.sh spark/simulate.py --portfolios 2000 --years 20000
# env.tar.gz is Python with its libraries for ARM64. job.tar.gz is the code, the config and the rain history.
# Both are unpacked next to the driver and every worker. The result is printed by the driver and read back from its log.
set -euo pipefail
cd "$(dirname "$0")/.."
OUT=${AWS_BUILD:-data/tmp/aws} ARCH=${ARCH:-aarch64} PYV=3.12
tf() { terraform -chdir=infra/terraform output -raw "$1"; }

package() {
  mkdir -p "$OUT"
  if [ ! -s "$OUT/env-$ARCH.tar.gz" ]; then
    uv python install "cpython-$PYV-linux-$ARCH-gnu" --install-dir "$OUT/python-$ARCH" --no-bin
    local py pins
    py=$(find "$OUT/python-$ARCH" -maxdepth 1 -type d -name "cpython-$PYV.*-$ARCH-*" | head -1)
    # the versions of this machine, so that both sides compute the same numbers
    pins=$(.venv/bin/python -c 'from importlib.metadata import version as v; print(*[f"{p}=={v(p)}" for p in ("numpy","pandas","pyarrow","duckdb","pyyaml")])')
    # shellcheck disable=SC2086
    uv pip install --target "$py/lib/python$PYV/site-packages" --python-version $PYV --python-platform "$ARCH-manylinux_2_28" --only-binary :all: $pins
    tar -C "$py" -czf "$OUT/env.part" . && mv "$OUT/env.part" "$OUT/env-$ARCH.tar.gz"
    rm -rf "$OUT/python-$ARCH"
  fi
  local files=(raincheck config spark/simulate.py data/lake/stations.parquet data/lake/settlement_daily) t
  for t in walk walk_0.25 walk_0.50; do [ ! -f "data/models/$t/2025.parquet" ] || files+=("data/models/$t/2025.parquet"); done
  tar --exclude=__pycache__ -czf "$OUT/job.tar.gz" "${files[@]}"
  ls -l "$OUT/env-$ARCH.tar.gz" "$OUT/job.tar.gz"
}

upload_lake() { # one folder per Glue table; --delete because a rebuilt lake has new file names
  local b t; b=$(tf bucket)
  for t in settlement_daily station_year model_bins; do aws s3 sync "data/lake/$t" "s3://$b/lake/$t/" --delete --exclude '*' --include '*.parquet'; done
  aws s3 cp data/lake/stations.parquet "s3://$b/lake/tables/stations/stations.parquet"
  for t in policies settlements ledger; do aws s3 cp "data/lake/app/$t.parquet" "s3://$b/lake/tables/app_$t/$t.parquet"; done
}

submit() {
  local job=$1 a; shift
  for a in "$@"; do case $a in --out*|--plan) echo "$a writes files that are lost with the driver; not supported on EMR" >&2; exit 2;; esac; done
  [ "$ARCH" = aarch64 ] || { echo "the EMR application is ARM64" >&2; exit 2; }
  package
  local b app role code id state start driver
  b=$(tf bucket) app=$(tf spark_application) role=$(tf spark_role)
  code="s3://$b/code/$(date -u +%Y%m%dT%H%M%S)"
  start=$(date +%s)
  aws s3 cp "$OUT/env-$ARCH.tar.gz" "$code/env.tar.gz"
  aws s3 cp "$OUT/job.tar.gz" "$code/job.tar.gz"
  aws s3 cp "$job" "$code/$(basename "$job")"
  # a driver and EXECUTORS workers of 4 vCPU and 8 GB each, fixed, so that every repeat gets the same machines
  driver=$(EXECUTORS=${EXECUTORS:-8} python3 - "$code" "$(basename "$job")" "$@" <<'PY'
import json, os, sys
code, job, args = sys.argv[1], sys.argv[2], sys.argv[3:]
n = int(os.environ["EXECUTORS"])
py = "./env/bin/python3.12"
conf = {"spark.archives": f"{code}/env.tar.gz#env,{code}/job.tar.gz#job",
        "spark.dynamicAllocation.enabled": "false", "spark.executor.instances": n, "spark.default.parallelism": 4 * n,
        "spark.executor.cores": 4, "spark.executor.memory": "4g", "spark.executor.memoryOverhead": "4g",
        "spark.driver.cores": 4, "spark.driver.memory": "4g", "spark.driver.memoryOverhead": "4g",
        "spark.emr-serverless.driverEnv.PYSPARK_DRIVER_PYTHON": py, "spark.emr-serverless.driverEnv.PYSPARK_PYTHON": py, "spark.executorEnv.PYSPARK_PYTHON": py,
        "spark.emr-serverless.driverEnv.RAINCHECK_ROOT": "./job", "spark.emr-serverless.driverEnv.CORES": 4 * n}
for k, v in (("PYTHONPATH", "./job"), ("OPENBLAS_NUM_THREADS", "1")):
    conf[f"spark.emr-serverless.driverEnv.{k}"] = conf[f"spark.executorEnv.{k}"] = v
print(json.dumps({"sparkSubmit": {"entryPoint": f"{code}/{job}", "entryPointArguments": args,
                                  "sparkSubmitParameters": " ".join(f"--conf {k}={v}" for k, v in conf.items())}}))
PY
)
  id=$(aws emr-serverless start-job-run --application-id "$app" --execution-role-arn "$role" --execution-timeout-minutes "${TIMEOUT:-60}" \
    --job-driver "$driver" --configuration-overrides "{\"monitoringConfiguration\":{\"s3MonitoringConfiguration\":{\"logUri\":\"s3://$b/logs/\"}}}" \
    --query jobRunId --output text)
  trap 'aws emr-serverless cancel-job-run --application-id "$app" --job-run-id "$id"; exit 130' INT TERM
  echo "job $id"
  while :; do
    state=$(aws emr-serverless get-job-run --application-id "$app" --job-run-id "$id" --query jobRun.state --output text)
    case $state in SUCCESS|FAILED|CANCELLED) break;; esac
    sleep "${POLL:-15}"
  done
  trap - INT TERM
  local end res=data/sim/aws; end=$(date +%s); mkdir -p $res
  aws emr-serverless get-job-run --application-id "$app" --job-run-id "$id" --output json >"$res/$id.run.json"
  [ "$state" = SUCCESS ] || { echo "job $state; logs in s3://$b/logs/applications/$app/jobs/$id/" >&2; exit 1; }
  aws s3 cp "s3://$b/logs/applications/$app/jobs/$id/SPARK_DRIVER/stdout.gz" "$res/$id.stdout.gz"
  python3 - "$res/$id" $((end - start)) <<'PY'
import gzip, json, sys
base, wall = sys.argv[1], int(sys.argv[2])
out = gzip.open(base + ".stdout.gz", "rt").read()
result, _ = json.JSONDecoder().raw_decode(out[out.index('{\n "engine"'):])
run = json.load(open(base + ".run.json"))["jobRun"]
# wall_seconds: from the first upload to the end of the job, so start-up is in it; result["seconds"] is the simulation alone
result |= {"wall_seconds": wall, "created": run.get("createdAt"), "ended": run.get("updatedAt"), "used": run.get("totalResourceUtilization"), "billed": run.get("billedResourceUtilization")}
json.dump(result, open(base + ".json", "w"), indent=1)
print(f"{base}.json: wall {wall} s, simulation {result['seconds']} s, billed {result['billed']}")
PY
}

case ${1:-} in
  package) package ;;
  upload-lake) upload_lake ;;
  *.py) submit "$@" ;;
  *) sed -n '2,7p' "$0"; exit 2 ;;
esac
