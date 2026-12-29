#!/usr/bin/env bash
# Airflow with its files inside this project. First use: scripts/airflow.sh db migrate. Web page: scripts/airflow.sh standalone
cd "$(dirname "$0")/.."
export AIRFLOW_HOME=$PWD/airflow RAINCHECK_ROOT=$PWD AIRFLOW__CORE__DAGS_FOLDER=$PWD/airflow/dags AIRFLOW__CORE__LOAD_EXAMPLES=False AIRFLOW__CORE__PARALLELISM=2 \
  AIRFLOW__DATABASE__SQL_ALCHEMY_CONN=sqlite:///$PWD/airflow/airflow.db AIRFLOW__API__HOST=127.0.0.1 AIRFLOW__USAGE_DATA_COLLECTION__ENABLED=False PATH=$PWD/airflow/.venv/bin:$PATH
exec nice airflow "$@"
