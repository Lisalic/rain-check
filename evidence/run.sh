#!/usr/bin/env bash
# Runs a command and records what A4 of the brief asks for: command, code version, hardware, date and raw output.
# usage: evidence/run.sh <name> <command...>    Never overwrites: a second run of the same name gets the time added.
# Works on Linux and macOS.
out="$(dirname "$0")/$1.txt"; [ -e "$out" ] && out="$(dirname "$0")/$1-$(date -u +%Y%m%dT%H%M%S).txt"; shift
sha() { if command -v sha256sum >/dev/null; then sha256sum "$@"; else shasum -a 256 "$@"; fi; }
source_hash() {
  cd "$(dirname "$0")/.." && find . -type f \( -name '*.go' -o -name '*.py' -o -name '*.lua' -o -name '*.ts' -o -name '*.R' -o -name '*.json' -o -name '*.sql' \) \
    -not -path '*/node_modules/*' -not -path '*/.venv/*' -not -path '*/data/*' -not -path '*/.next/*' -not -path '*/.snapshots/*' -print0 |
    LC_ALL=C sort -z | while IFS= read -r -d '' f; do sha "$f"; done | sha | cut -c1-16
}
if [ -r /proc/cpuinfo ]; then
  cpu=$(grep -m1 'model name' /proc/cpuinfo | cut -d: -f2 | xargs); threads=$(nproc); load=$(cut -d' ' -f1 /proc/loadavg)
else
  cpu=$(sysctl -n machdep.cpu.brand_string); threads=$(sysctl -n hw.ncpu); load=$(sysctl -n vm.loadavg | awk '{print $2}')
fi
{ echo "# command:  $*"; echo "# date:     $(date +%Y-%m-%dT%H:%M:%S%z | sed 's/..$/:&/')"; echo "# code:     $(git rev-parse HEAD 2>/dev/null || echo "uncommitted, source sha256 $(source_hash)")"
  echo "# hardware: $cpu, $threads threads shared with other jobs, load $load"; echo; } > "$out"
set -o pipefail; "$@" 2>&1 | tee -a "$out"; code=$?; echo "saved $out" >&2; exit $code
