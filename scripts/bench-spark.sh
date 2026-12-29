#!/usr/bin/env bash
# The same simulation in one Python process and in Spark with two cores, at three sizes. Times exclude loading the rain history.
cd "$(dirname "$0")/.."
for n in 4 16 64; do for e in single spark; do echo -n "portfolios=$n engine=$e "; scripts/spark.sh spark/simulate.py --portfolios $n --years 20000 --engine $e 2>/dev/null | grep '"seconds"'; done; done
