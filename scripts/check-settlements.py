"""Looks up settled policies directly in NOAA's raw rows, without Spark, Parquet or the settlement code."""
import gzip, sqlite3, sys
n = int(sys.argv[1]) if len(sys.argv) > 1 else 40
db = sqlite3.connect("data/app.db")
rows = db.execute("SELECT p.event_date,p.station,p.backup,p.threshold_tenths,s.outcome,s.station_used,s.rain_tenths FROM policies p JOIN settlements s ON s.policy_id=p.id ORDER BY substr(p.id,3) LIMIT ?", (n,)).fetchall()
want = {(s, d.replace("-", "")) for d, a, b, *_ in rows for s in (a, b) if s}
raw = {}
for y in {d[:4] for _, d in want}:
    with gzip.open(f"data/raw/us_prcp_{y}.csv.gz", "rt") as f:
        for line in f:
            c = line.rstrip("\n").split(",")
            if (c[0], c[1]) in want and not c[5]:
                raw[c[0], c[1]] = 0 if c[4] == "T" else int(c[3])
bad = 0
for d, a, b, th, out, used, rain in rows:
    v = next(((s, raw[s, d.replace("-", "")]) for s in (a, b) if s and (s, d.replace("-", "")) in raw), (None, None))
    expect = "refunded" if v[0] is None else "paid" if v[1] >= th else "expired"
    ok = (expect, *v) == (out, used, rain)
    bad += not ok
    print("ok  " if ok else "BAD ", d, a, "raw:", v, "settled:", out, used, rain)
print(f"{len(rows)} policies checked, {bad} wrong")
sys.exit(bool(bad))
