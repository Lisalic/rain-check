#!/usr/bin/env bash
# Renders report/exploration.html. Quarto wants to write next to its source, so it works in /tmp and copies the result.
cd "$(dirname "$0")/.."
exec docker run --rm --cpus 2 --memory 1500m --user "$(id -u):$(id -g)" -v "$PWD:/work" -e HOME=/tmp -e R_PROFILE=/dev/null raincheck-r:dev \
  sh -c 'cp report/exploration.qmd /tmp/ && cd /tmp && quarto render exploration.qmd && cp exploration.html /work/report/'
