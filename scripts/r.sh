#!/usr/bin/env bash
# Runs an R command in the project's container with this machine's limits.
cd "$(dirname "$0")/.."
exec docker run --rm --name "raincheck-r-$$" --cpus 2 --memory "${MEM:-1500m}" --cpu-shares 128 --user "$(id -u):$(id -g)" -v "$PWD:/work" -e HOME=/tmp -e EVAL_OUT -e LAKE raincheck-r:dev "$@"
