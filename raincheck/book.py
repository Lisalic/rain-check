"""Policies in the database: quote, buy, settle. Every write can be repeated without changing the result."""
import datetime as dt, json, sqlite3, threading, uuid
import duckdb, numpy as np, pandas as pd

from .config import DATA, assumptions
from .pricing import bin_of, crowding_load, km_between, price

SCHEMA = """
CREATE TABLE IF NOT EXISTS quotes(id TEXT PRIMARY KEY, created TEXT NOT NULL, inputs TEXT NOT NULL, result TEXT NOT NULL, price_cents INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS policies(id TEXT PRIMARY KEY, quote_id TEXT UNIQUE NOT NULL REFERENCES quotes(id), bought TEXT NOT NULL, event_date TEXT NOT NULL,
  station TEXT NOT NULL, backup TEXT, region TEXT NOT NULL, threshold_tenths INTEGER NOT NULL, payout_cents INTEGER NOT NULL CHECK(payout_cents>0),
  premium_cents INTEGER NOT NULL CHECK(premium_cents>0), p REAL NOT NULL, model TEXT NOT NULL, assumptions TEXT NOT NULL, demo INTEGER NOT NULL DEFAULT 0);
CREATE TABLE IF NOT EXISTS settlements(policy_id TEXT PRIMARY KEY REFERENCES policies(id), settled TEXT NOT NULL, outcome TEXT NOT NULL CHECK(outcome IN ('paid','expired','refunded')),
  station_used TEXT, rain_tenths INTEGER, source_version TEXT, amount_cents INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS ledger(policy_id TEXT NOT NULL, kind TEXT NOT NULL CHECK(kind IN ('premium','payout','refund')), at TEXT NOT NULL, cents INTEGER NOT NULL, PRIMARY KEY(policy_id, kind));
CREATE INDEX IF NOT EXISTS policies_day ON policies(event_date);
"""


# Writers in one service queue here. SQLite alone lets them sleep and retry, which made some callers wait for seconds.
writing = threading.Lock()


class Refused(Exception):
    pass


def still_reporting(stations, days=60):
    """True for each station with a reading in the last `days` days of the data."""
    if not any((DATA / "lake/settlement_daily").glob("*/*.parquet")):
        return np.ones(len(stations), bool)
    seen = duckdb.connect().execute(f"""WITH d AS (SELECT station, date FROM '{DATA}/lake/settlement_daily/*/*.parquet'
        WHERE year>=(SELECT max(year)-1 FROM '{DATA}/lake/settlement_daily/*/*.parquet'))
        SELECT station FROM d GROUP BY 1 HAVING max(date)>=(SELECT max(date) FROM d)-{int(days)}""").fetchall()
    return stations.isin([s for s, in seen])


class Model:
    """The live model: probability tables for today's stations, read once into memory."""

    def __init__(self, run_id=None):
        reg = DATA / "models/live.json"
        self.live = json.loads(reg.read_text()) if reg.exists() else {}
        self.run_id = run_id or self.live["run_id"]
        d = DATA / "models" / self.run_id
        st = pd.read_parquet(DATA / "lake/stations.parquet").set_index("station")
        pr = pd.read_parquet(d / "probs.parquet")
        self.stations = st.loc[sorted(set(pr.station))]
        # Only stations that still report are offered. The others stay in the tables, so that old quotes can be recomputed.
        self.reporting = still_reporting(self.stations.index)
        self.p = {t: g.pivot(index="station", columns="bin", values="p").loc[self.stations.index].to_numpy() for t, g in pr.groupby("threshold")}
        self.se = {t: g.pivot(index="station", columns="bin", values="se").loc[self.stations.index].to_numpy() for t, g in pr.groupby("threshold")}
        f = DATA / "sim/capital_ratio.json"
        self.capital = json.loads(f.read_text()) if f.exists() else {}


def connect(path=None):
    db = sqlite3.connect(path or DATA / "app.db", timeout=20, isolation_level=None, check_same_thread=False)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA journal_mode=WAL")
    db.execute("PRAGMA foreign_keys=ON")
    db.executescript(SCHEMA)
    return db


def _exposure(db, date, station, region):
    q = "SELECT COALESCE(SUM(payout_cents),0) FROM policies WHERE event_date=?"
    return (db.execute(q + " AND station=?", (date, station)).fetchone()[0], db.execute(q + " AND region=?", (date, region)).fetchone()[0], db.execute(q, (date,)).fetchone()[0])


def _crowding(db, cfg, date, station, region, payout_cents):
    """The surcharge for a busy day, and whether the policy still fits under every limit."""
    load, fits = 0.0, True
    for used, key in zip(_exposure(db, date, station, region), ("station_day", "region_day", "total_day")):
        x, ok = crowding_load(cfg, used, payout_cents, cfg["limits"][key])
        load, fits = max(load, float(x)), fits and bool(ok)
    return round(load, 6), fits


def compute(inputs: dict, m: Model, cfg: dict) -> dict:
    """Pure function of stored inputs, model version and assumptions, so that any quote can be reproduced exactly."""
    i = m.stations.index.get_loc(inputs["station"])
    b = int(bin_of(dt.date.fromisoformat(inputs["event_date"]).timetuple().tm_yday))
    p, se = float(m.p[inputs["threshold"]][i, b]), float(m.se[inputs["threshold"]][i, b])
    out = price(cfg, inputs["payout_cents"], p, se, inputs["km"], inputs["capital_ratio"], inputs["crowding"])
    return {"price_cents": int(out["price"]), "parts": {k: int(v) for k, v in out["parts"].items()}, "p": p, "p_low": max(p - 1.96 * se, 0), "p_high": min(p + 1.96 * se, 1)}


def quote(db, m: Model, lat, lon, event_date: str, payout_cents: int, threshold="0.10", today: dt.date | None = None) -> dict:
    cfg = assumptions()
    rules = cfg["rules"]
    today = today or dt.date.today()
    try:
        day = dt.date.fromisoformat(event_date)
    except ValueError:
        raise Refused("The date is not valid.")
    ahead = (day - today).days
    if threshold not in cfg["thresholds_tenths_mm"] or threshold not in m.p:
        raise Refused("That rain amount is not offered.")
    if ahead < rules["min_days_ahead"]:
        raise Refused(f"Cover must be bought at least {rules['min_days_ahead']} days ahead, before weather forecasts become useful.")
    if ahead > rules["max_days_ahead"]:
        raise Refused(f"Cover is offered up to {rules['max_days_ahead']} days ahead.")
    if not rules["min_payout_cents"] <= payout_cents <= rules["max_payout_cents"]:
        raise Refused("The amount must be between $%d and $%d." % (rules["min_payout_cents"] / 100, rules["max_payout_cents"] / 100))
    km = np.where(m.reporting, km_between(lat, lon, m.stations.lat.to_numpy(), m.stations.lon.to_numpy()), np.inf)
    o = np.argsort(km)[:2]
    if km[o[0]] > rules["max_station_km"]:
        raise Refused(f"The nearest weather station is {km[o[0]]:.0f} km away. That is too far to settle fairly.")
    s = m.stations.iloc[o[0]]
    name = m.stations.index[o[0]]
    load, fits = _crowding(db, cfg, event_date, name, s.region, payout_cents)
    if not fits:
        raise Refused("We already hold as much risk as we allow for that day and area.")
    backup = m.stations.index[o[1]] if km[o[1]] <= rules["backup_station_km"] else None
    inputs = {"lat": lat, "lon": lon, "event_date": event_date, "payout_cents": payout_cents, "threshold": threshold, "station": name, "km": round(float(km[o[0]]), 2), "backup": backup,
              "region": s.region,
              "capital_ratio": m.capital.get(threshold, m.capital.get("all", cfg["pricing"]["default_capital_ratio"])), "crowding": load, "model": m.run_id, "assumptions": cfg["version"] + "/" + cfg["hash"], "today": today.isoformat()}
    r = compute(inputs, m, cfg)
    qid = str(uuid.uuid4())
    with writing:
        db.execute("PRAGMA synchronous=NORMAL")  # a power cut may lose the last quotes, never a purchase
        db.execute("INSERT INTO quotes VALUES(?,?,?,?,?)", (qid, dt.datetime.now(dt.UTC).isoformat(), json.dumps(inputs), json.dumps(r), r["price_cents"]))
    pct = lambda x: f"{100 * x:.0f}%"
    return {"id": qid, **inputs, **r, "station_name": s["name"].title(), "station_state": s.state, "backup_name": None if backup is None else m.stations.loc[backup, "name"].title(),
            "explanation": f"Around this date it rains at least {threshold} inch at {s['name'].title()} on about {pct(r['p'])} of days "
                           f"(likely range {pct(r['p_low'])} to {pct(r['p_high'])}). That makes the average payout ${r['parts']['expected_payout'] / 100:,.0f}. The rest covers uncertainty, capital for storms that hit many policies at once, and expenses.",
            "basis_risk": f"The station is {inputs['km']:.0f} km from your event. It can rain on you and not on the station, or the other way round. Only the station's reading counts.",
            "notice": "This is a simulation. It is not an offer of insurance and no money changes hands."}


def buy(db, quote_id: str, today: dt.date | None = None, demo=False) -> str:
    """Buying the same quote twice returns the same policy. Limits are checked again inside the transaction."""
    with writing:
        db.execute("PRAGMA synchronous=FULL")
        return _buy(db, quote_id, today or dt.date.today(), demo)


def _buy(db, quote_id, today, demo):
    cfg = assumptions()
    db.execute("BEGIN IMMEDIATE")
    try:
        old = db.execute("SELECT id FROM policies WHERE quote_id=?", (quote_id,)).fetchone()
        if old:
            db.execute("COMMIT")
            return old[0]
        q = db.execute("SELECT * FROM quotes WHERE id=?", (quote_id,)).fetchone()
        if not q:
            raise Refused("Unknown quote.")
        i, r = json.loads(q["inputs"]), json.loads(q["result"])
        if i["today"] != today.isoformat():
            raise Refused("This quote is from another day. Ask for a new one.")
        # Quotes made before 23 December 2026 did not store the region.
        region = i.get("region") or duckdb.connect().execute(f"SELECT region FROM '{DATA}/lake/stations.parquet' WHERE station=?", [i["station"]]).fetchone()[0]
        load, fits = _crowding(db, cfg, i["event_date"], i["station"], region, i["payout_cents"])
        if not fits:
            raise Refused("That day filled up while you were deciding.")
        if load > i["crowding"]:
            raise Refused("Others bought cover for that day while you were deciding, so the price went up. Ask for a new price.")
        pid = str(uuid.uuid4())
        db.execute("INSERT INTO policies VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)", (pid, quote_id, today.isoformat(), i["event_date"], i["station"], i["backup"], region,
                   cfg["thresholds_tenths_mm"][i["threshold"]], i["payout_cents"], q["price_cents"], r["p"], i["model"], i["assumptions"], int(demo)))
        db.execute("INSERT INTO ledger VALUES(?,?,?,?)", (pid, "premium", today.isoformat(), q["price_cents"]))
        db.execute("COMMIT")
        return pid
    except BaseException:
        db.execute("ROLLBACK")
        raise


def settle(db, today: dt.date, lake=None) -> dict:
    """Settles every due policy from station readings. The primary key on settlements makes a second payment impossible.

    The named station decides if it reported. The backup decides only when the data reaches some days past the event, so that
    a late reading is not ignored. A refund also waits for the data, so old data can never cause one."""
    cfg = assumptions()
    lake = lake or DATA / "lake"
    due = [dict(r) for r in db.execute("SELECT * FROM policies WHERE event_date<? AND id NOT IN (SELECT policy_id FROM settlements)", (today.isoformat(),))]
    counts = {"due": len(due), "paid": 0, "expired": 0, "refunded": 0, "waiting": 0}
    if not due:
        return counts
    want = pd.DataFrame([(d["event_date"], s) for d in due for s in (d["station"], d["backup"]) if s], columns=["date", "station"]).drop_duplicates()
    con = duckdb.connect()
    con.register("want", want)
    years = sorted({int(d["event_date"][:4]) for d in due})
    rain = {(str(a), b): c for a, b, c in con.execute(f"""SELECT d.date, d.station, d.prcp_tenths_mm FROM '{lake}/settlement_daily/*/*.parquet' d
        JOIN want w ON w.station=d.station AND w.date::DATE=d.date WHERE d.year IN ({','.join(map(str, years))})""").fetchall()}
    newest = con.execute(f"SELECT max(date) FROM '{lake}/settlement_daily/*/*.parquet'").fetchone()[0]
    versions = {}
    f = DATA / "raw/manifest.csv"
    if f.exists():
        versions = {str(r.year): r.etag for r in pd.read_csv(f).itertuples()}
    for d in due:
        covered = (min(today, newest) - dt.date.fromisoformat(d["event_date"])).days if newest else -1
        may_decide = [d["station"]] + ([d["backup"]] if covered >= cfg["settlement"]["primary_wait_days"] else [])
        used, value = next(((s, rain[(d["event_date"], s)]) for s in may_decide if s and (d["event_date"], s) in rain), (None, None))
        if used is None:
            if covered < cfg["settlement"]["refund_after_days"]:
                counts["waiting"] += 1
                continue
            outcome, kind, amount = "refunded", "refund", d["premium_cents"]
        elif value >= d["threshold_tenths"]:
            outcome, kind, amount = "paid", "payout", d["payout_cents"]
        else:
            outcome, kind, amount = "expired", None, 0
        db.execute("BEGIN IMMEDIATE")
        new = db.execute("INSERT OR IGNORE INTO settlements VALUES(?,?,?,?,?,?,?)", (d["id"], today.isoformat(), outcome, used, None if value is None else int(value), versions.get(d["event_date"][:4]), amount)).rowcount
        if new and kind:
            db.execute("INSERT INTO ledger VALUES(?,?,?,?)", (d["id"], kind, today.isoformat(), -amount))
        db.execute("COMMIT")
        counts[outcome] += new
    return counts
