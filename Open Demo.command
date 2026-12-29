#!/bin/bash
# Starts Rain Check and opens it in the browser. Ctrl+C or closing this window stops it.
# RAINCHECK_NO_OPEN=1 keeps the browser shut.
set -euo pipefail
cd "$(dirname "$0")"
export PATH="$PATH:/opt/homebrew/bin:/usr/local/bin"
url=http://127.0.0.1:3300/

if curl -s --max-time 5 "${url}api/health" 2>/dev/null | grep -q '"ok":true,"model"' && curl -s --max-time 30 "$url" | grep -q 'Rain Check'; then
  echo "Rain Check is already running at $url"
  [[ -n "${RAINCHECK_NO_OPEN:-}" ]] || open "$url"
  exit 0
fi

command -v npm >/dev/null || { echo "This app needs Node.js 22 or newer: https://nodejs.org/"; exit 1; }

# The Python environment. Made on the first start, about 500 MB.
venv="$HOME/.venvs/rain-check"
usable() { "$1/bin/python" -c 'import fastapi, uvicorn, duckdb, numpy, pandas, pyarrow, yaml, mlflow, sqlalchemy, alembic' 2>/dev/null; }
if ! usable "$venv" && ! { [[ ! -e "$venv" ]] && usable .venv; }; then
  python=""
  for p in python3.12 python3.13 python3.14 python3; do
    if command -v "$p" >/dev/null && "$p" -c 'import sys; sys.exit(not (3, 12) <= sys.version_info < (3, 15))' 2>/dev/null; then python=$p; break; fi
  done
  [[ -n "$python" ]] || { echo "This app needs Python 3.12, 3.13 or 3.14: https://www.python.org/downloads/"; exit 1; }
  echo "First start: setting up Python. This needs the internet and takes a few minutes."
  "$python" -m venv "$venv"
  "$venv/bin/python" -m pip install --no-cache-dir --quiet -r requirements-app.txt
fi

[[ -n "${RAINCHECK_NO_OPEN:-}" ]] || export RAINCHECK_OPEN=1
exec bash scripts/dev.sh
