#!/usr/bin/env bash
# spark-submit with the limits of this shared machine: two cores and about 1.2 GB.
cd "$(dirname "$0")/.."
export PYTHONPATH=$PWD PYSPARK_PYTHON=$PWD/.venv/bin/python SPARK_LOCAL_DIRS=$PWD/data/tmp SPARK_LOCAL_IP=127.0.0.1
mkdir -p data/tmp
exec nice -n 19 .venv/bin/spark-submit --master "local[${CORES:-2}]" --driver-memory "${MEM:-1100m}" --conf spark.ui.enabled=false \
  --conf spark.sql.shuffle.partitions=16 --conf "spark.driver.extraJavaOptions=-Dlog4j2.configurationFile=file:$PWD/config/log4j2.properties" "$@"
