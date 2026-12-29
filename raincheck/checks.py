"""Data checks. A failed check stops the pipeline before bad data reaches prices or settlements.
python -m raincheck.checks raw <year> [last_year] | monitor"""
import datetime as dt, gzip, json, re, sys, zlib
import duckdb

from .config import DATA


class BadData(Exception):
    pass


def raw(year, folder=None):
    """The landed file must exist, be a whole gzip file, and have the columns and units we expect."""
    f = (folder or DATA / "raw") / f"us_prcp_{year}.csv.gz"
    if not f.exists():
        raise BadData(f"{f.name} is missing")
    # station, date, element, value, measurement flag, quality flag, source flag, observation time. Every row is checked,
    # and each flag has its own letters, so columns that changed places are caught too.
    row = re.compile(rf"US[^,]*,{year}\d{{4}},PRCP,-?\d+,[BDHKLOPTW]?,([DGIKLMNORSTWXZ]?),[^,],(?:\d{{4}})?").fullmatch
    n = bad = 0
    try:
        with gzip.open(f, "rt", newline="") as fh:
            for line in fh:
                n += 1
                m = row(line.rstrip("\r\n"))
                if not m:
                    r = line.rstrip("\r\n").split(",")
                    if len(r) != 8:
                        raise BadData(f"expected 8 columns, found {len(r)}: did NOAA change the format?")
                    raise BadData(f"unexpected row {r}")
                bad += m[1] != ""
    except (EOFError, gzip.BadGzipFile, zlib.error, UnicodeDecodeError) as e:
        raise BadData(f"{f.name} is cut off or damaged: {e}")
    if n == 0:
        raise BadData(f"{f.name} is empty")
    if bad / n > 0.02:
        raise BadData(f"{bad / n:.1%} of rows fail NOAA's own quality checks, usually about 0.1%")
    return {"rows_checked": n, "failed_quality_share": round(bad / n, 5)}


def monitor(today=None):
    today = today or dt.date.today()
    con, p = duckdb.connect(), {}
    q = lambda s: con.execute(s).fetchall()
    sd = f"'{DATA}/lake/settlement_daily/*/*.parquet'"
    last, = q(f"SELECT max(date) FROM (SELECT date, count(*) n FROM {sd} GROUP BY 1) WHERE n>300")[0]
    p["latest_day"], p["days_old"] = str(last), (today - last).days
    # Reporting and rain share by year against the ten years before.
    rows = q(f"SELECT year, count(*)/count(DISTINCT date)::DOUBLE per_day, avg((prcp_tenths_mm>=25)::INT) wet FROM {sd} WHERE year>={last.year - 10} GROUP BY 1 ORDER BY 1")
    (yr, n, wet), past = rows[-1], rows[:-1]
    p["reporting_vs_past"] = round(n / (sum(r[1] for r in past) / len(past)), 3)
    p["wet_share"], p["wet_share_past"] = round(wet, 4), round(sum(r[2] for r in past) / len(past), 4)
    ratios = {}
    for t, folder, col in (("0.10", "walk", "wet10"), ("0.25", "walk_0.25", "wet25"), ("0.50", "walk_0.50", "wet50")):
        walk, live = DATA / f"models/{folder}/{yr}.parquet", DATA / "models/live.json"
        if walk.exists():
            model = f"SELECT station, bin, p FROM '{walk}'"
        elif live.exists():  # this year has no replay model, so the one that sets prices is checked
            model = f"SELECT station, bin, p FROM '{DATA}/models/{json.loads(live.read_text())['run_id']}/probs.parquet' WHERE threshold='{t}'"
        else:
            continue
        ratios[t] = round(q(f"SELECT sum(b.{col})/sum(b.n*w.p) FROM '{DATA}/lake/model_bins/*/*.parquet' b JOIN ({model}) w ON w.station=b.station AND w.bin=b.bin WHERE b.year={yr}")[0][0], 3)
        p["calibration_ratio" if t == "0.10" else f"calibration_ratio_{t}"] = ratios[t]
    alerts = []
    if p["days_old"] > 14:
        alerts.append(f"data is {p['days_old']} days old")
    if p["reporting_vs_past"] < 0.85:
        alerts.append("far fewer stations are reporting than usual")
    if abs(p["wet_share"] - p["wet_share_past"]) > 0.05:
        alerts.append("rain is far more or less frequent than usual")
    for t, ratio in ratios.items():
        if abs(ratio - 1) > 0.15:
            alerts.append("it rains much more or less often than the model says" + ("" if t == "0.10" else f" at {t} inch"))
    p["alerts"], p["checked"] = alerts, today.isoformat()
    (DATA / "lake/freshness.json").write_text(json.dumps(p))
    return p


if __name__ == "__main__":
    try:
        r = [raw(y) for y in range(int(sys.argv[2]), int(sys.argv[-1]) + 1)][-1] if sys.argv[1] == "raw" else monitor()
    except BadData as e:
        sys.exit(f"BAD DATA: {e}")
    print(json.dumps(r))
    if r.get("alerts"):
        sys.exit("ALERT: " + "; ".join(r["alerts"]))
