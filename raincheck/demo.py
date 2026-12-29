"""Fills the dashboard with an invented book for a past year, bought 30 days before each event and settled with real rain.
Leaves an existing database alone. With --fresh it replaces one, but only if every policy in it is invented too.
python -m raincheck.demo [year] [policies] [--fresh]"""
import datetime as dt, json, os, sys
import numpy as np

from .book import Model, Refused, buy, connect, quote, settle
from .config import DATA, assumptions
from .risk import customers


def fill(db, year=2025, n=1500):
    m, cfg = Model(), assumptions()
    rng = np.random.default_rng(5)
    st = m.stations.reset_index()
    f = customers(rng, cfg, year, np.arange(len(st)), st).sample(n, random_state=1).sort_values("doy")
    f["threshold"] = rng.choice(["0.10", "0.25", "0.50"], len(f), p=[0.6, 0.25, 0.15])
    sold = refused = 0
    for r in f.itertuples():
        day = dt.date(year, 1, 1) + dt.timedelta(days=int(r.doy))
        today = day - dt.timedelta(days=30)
        s = st.iloc[r.station]
        try:
            q = quote(db, m, round(float(s.lat) + 0.05, 3), round(float(s.lon), 3), day.isoformat(), int(r.payout) // 100 * 100, threshold=r.threshold, today=today)
            if q["price_cents"] <= r.payout * q["p"] * (1 + r.markup):
                buy(db, q["id"], today=today, demo=True)
                sold += 1
        except Refused:
            refused += 1
    return {"sold": sold, "refused": refused, "first": settle(db, dt.date(year + 1, 3, 1)), "again": settle(db, dt.date(year + 1, 3, 1))}


def main(year=2025, n=1500, fresh=False):
    path = DATA / "app.db"
    if path.exists():
        db = connect(path)
        total, invented = db.execute("SELECT COUNT(*), COALESCE(SUM(demo),0) FROM policies").fetchone()
        db.close()
        if total != invented:
            return {"kept": f"{total - invented} of {total} policies were not made by this script"}
        if total and not fresh:
            return {"kept": f"already holds {total} invented policies, use --fresh to replace them"}
    # Built next to the old one and swapped in when complete.
    new = DATA / "app.db.new"
    for x in DATA.glob("app.db.new*"):
        x.unlink()
    db = connect(new)
    r = fill(db, year, n)
    db.execute("PRAGMA wal_checkpoint(TRUNCATE)")
    db.execute("PRAGMA journal_mode=DELETE")
    db.close()
    for x in ("app.db-wal", "app.db-shm"):
        (DATA / x).unlink(missing_ok=True)
    os.replace(new, path)
    return r


if __name__ == "__main__":
    a = [x for x in sys.argv[1:] if x != "--fresh"]
    print(json.dumps(main(*[int(x) for x in a], fresh="--fresh" in sys.argv)))
