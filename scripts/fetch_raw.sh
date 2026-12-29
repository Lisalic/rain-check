#!/usr/bin/env bash
# Land US rainfall rows from NOAA GHCN-Daily, one gzip per year. Resumable: finished years are skipped.
# Rows are kept verbatim (all flags and observation time); only non-US and non-PRCP rows are dropped, to fit the disk limit.
set -euo pipefail
cd "$(dirname "$0")/.."
BASE=https://noaa-ghcn-pds.s3.amazonaws.com
FROM=${1:-1970}; TO=${2:-2025}
mkdir -p data/raw
# Everything is downloaded to a .part file first, so a cut-off download never takes the place of a good file.
for f in ghcnd-stations.txt ghcnd-inventory.txt readme.txt; do
  if [ ! -s data/raw/$f ]; then curl -sfL $BASE/$f -o data/raw/$f.part; mv data/raw/$f.part data/raw/$f; fi
done
[ -s data/raw/manifest.csv ] || echo "year,etag,last_modified,source_bytes,rows" > data/raw/manifest.csv
for y in $(seq "$TO" -1 "$FROM"); do
  out=data/raw/us_prcp_$y.csv.gz
  [ -s "$out" ] && [ -z "${REFRESH:-}" ] && continue
  hdr=$(curl -sfI --retry 5 $BASE/csv.gz/by_year/$y.csv.gz | tr -d '\r')
  # With REFRESH=1 a year is fetched again only if NOAA has published a new version of the file.
  if [ -s "$out" ] && grep -q "^$y,$(echo "$hdr" | grep -i '^etag:' | cut -d' ' -f2 | tr -d '"')," data/raw/manifest.csv; then echo "$y unchanged"; continue; fi
  # Into a file, not a pipe: a retry then starts over instead of appending to what already arrived.
  curl -sf --retry 5 $BASE/csv.gz/by_year/$y.csv.gz -o "$out.download"
  want=$(echo "$hdr" | grep -i '^content-length:' | head -1 | tr -dc '0-9' || true)
  got=$(wc -c < "$out.download")
  [ -z "$want" ] || [ "$got" -eq "$want" ] || { echo "download of $y is cut off: $got of $want bytes"; exit 1; }
  gzip -dc "$out.download" | LC_ALL=C grep -E '^US[^,]*,[0-9]{8},PRCP,' | gzip -3 > "$out.part"
  rows=$(gzip -dc "$out.part" | wc -l)
  [ "$rows" -gt "${MIN_ROWS:-100000}" ] || { echo "suspiciously few rows for $y: $rows"; exit 1; }
  mv "$out.part" "$out"
  rm "$out.download"
  grep -v "^$y," data/raw/manifest.csv > data/raw/manifest.part && mv data/raw/manifest.part data/raw/manifest.csv
  g() { echo "$hdr" | grep -i "^$1:" | head -1 | cut -d' ' -f2- | tr -d '",'; }
  echo "$y,$(g etag),$(g last-modified),$(g content-length),$rows" >> data/raw/manifest.csv
  echo "$(date -u +%Y-%m-%dT%H:%M:%SZ) $y $rows"
done
echo DONE
