#!/usr/bin/env bash
# API and web pages on this computer, once the data and models exist. Open http://127.0.0.1:3300
# Ctrl+C stops both. RAINCHECK_OPEN=1 opens the browser when they are ready.
set -euo pipefail
cd "$(dirname "$0")/.."
[ -s "${RAINCHECK_DATA:-data}/models/live.json" ] || { echo "Build the data first: see README, Build it from nothing"; exit 1; }
venv="$HOME/.venvs/rain-check"; [ -x "$venv/bin/python" ] || venv=.venv
[ -x "$venv/bin/python" ] || { echo "No Python environment: see README"; exit 1; }
for port in 8300 3300; do
  if (exec 3<>"/dev/tcp/127.0.0.1/$port") 2>/dev/null; then
    echo "Port $port is already in use. If Rain Check is still starting in another window, wait for it. Otherwise close the program on that port."
    exit 1
  fi
done
[ -f web/node_modules/next/dist/bin/next ] || (cd web && npm ci)

api="" web=""
tree() { local c; for c in $(pgrep -P "$1"); do tree "$c"; done; echo "$1"; }   # a process and all it started
stop() {
  set +e
  trap '' INT TERM HUP
  local pids p
  pids=$(for p in $api $web; do tree "$p"; done)
  [ -n "$pids" ] || return
  kill $pids 2>/dev/null
  for _ in {1..50}; do
    kill -0 $pids 2>/dev/null || { for p in $pids; do kill -0 "$p" 2>/dev/null && break; done || return; }
    sleep 0.1
  done
  kill -9 $pids 2>/dev/null
}
trap stop EXIT
trap 'exit 130' INT TERM HUP

"$venv/bin/python" -m uvicorn raincheck.api:app --host 127.0.0.1 --port 8300 --log-level warning &
api=$!
# node runs next directly: a ":" in the folder path breaks the PATH that npm sets up.
(cd web && NEXT_TELEMETRY_DISABLED=1 exec node node_modules/next/dist/bin/next dev -H 127.0.0.1 -p 3300) &
web=$!

ready=""
for ((i = 0; ; i++)); do
  kill -0 "$api" 2>/dev/null && kill -0 "$web" 2>/dev/null || { echo "Rain Check stopped: see the messages above."; exit 1; }
  if [ -z "$ready" ]; then
    if curl -s --max-time 2 http://127.0.0.1:8300/api/health | grep -q '"ok":true' && curl -sf --max-time 60 -o /dev/null http://127.0.0.1:3300/; then
      ready=1
      echo "Open at http://127.0.0.1:3300. Press Ctrl+C here to stop."
      [ -z "${RAINCHECK_OPEN:-}" ] || open http://127.0.0.1:3300/
    elif [ "$i" -ge 180 ]; then
      echo "Rain Check did not become ready in 3 minutes."; exit 1
    fi
  fi
  sleep 1
done
