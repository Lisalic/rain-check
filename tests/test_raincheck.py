"""Uses a small invented lake, so it needs no download. Tests marked `real` check the full data when it is present."""
import datetime as dt, gzip, json
import numpy as np, pandas as pd, pytest

import raincheck.book as book
import raincheck.checks as checks
import raincheck.risk as risk
from raincheck.config import DATA, assumptions
from raincheck.pricing import bin_of, crowding_load, price

TODAY = dt.date(2025, 1, 1)


@pytest.fixture
def lake(tmp_path, monkeypatch):
    for m in (book, checks, risk):
        monkeypatch.setattr(m, "DATA", tmp_path)
    st = pd.DataFrame({"station": ["USW00000001", "USW00000002", "USW00000003"], "lat": [40.0, 40.5, 30.0], "lon": [-90.0, -90.0, -100.0], "elev": 100.0, "state": ["IL", "IL", "TX"],
                       "name": ["ONE", "TWO", "THREE"], "region": ["Central", "Central", "South"], "first_year": 1970, "last_year": 2025, "full_years": 50})
    (tmp_path / "lake").mkdir()
    st.to_parquet(tmp_path / "lake/stations.parquet")
    d = tmp_path / "models/m1"
    d.mkdir(parents=True)
    pd.DataFrame([(s, b, t, 0.3, 0.01) for s in st.station for b in range(73) for t in ("0.10", "0.25", "0.50")], columns=["station", "bin", "threshold", "p", "se"]).to_parquet(d / "probs.parquet")
    (tmp_path / "models/live.json").write_text(json.dumps({"run_id": "m1"}))
    return tmp_path


def rain(lake, rows):
    f = lake / "lake/settlement_daily/year=2025"
    f.mkdir(parents=True, exist_ok=True)
    d = pd.DataFrame(rows, columns=["station", "date", "prcp_tenths_mm"])
    d["date"] = pd.to_datetime(d.date).dt.date
    d.to_parquet(f / "a.parquet")


def sell(db, date="2025-02-01", payout=100000, lat=40.0, today=TODAY):
    q = book.quote(db, book.Model(), lat, -90.0, date, payout, today=today)
    return q, book.buy(db, q["id"], today=today)


def test_price_parts_add_up_and_grow_with_risk():
    c = assumptions()
    rng = np.random.default_rng(0)
    pay, p, se = rng.integers(10000, 5000000, 1000), rng.uniform(0, 1, 1000), rng.uniform(0, .1, 1000)
    a = price(c, pay, p, se, 10, 0.05)
    assert (sum(a["parts"].values()) == a["price"]).all()
    assert (a["price"] >= pay * p).all()
    assert (price(c, pay, p, se + 0.01, 10, 0.05)["price"] >= a["price"]).all()


def test_crowding_rises_then_refuses():
    c = assumptions()
    assert crowding_load(c, 0, 40, 100) == (0, True)
    assert crowding_load(c, 40, 40, 100)[0] == pytest.approx(0.3)
    assert not crowding_load(c, 90, 20, 100)[1]


def test_quote_is_reproducible(lake):
    db = book.connect(lake / "t.db")
    q, _ = sell(db)
    row = db.execute("SELECT * FROM quotes").fetchone()
    assert book.compute(json.loads(row["inputs"]), book.Model("m1"), assumptions()) == json.loads(row["result"])


@pytest.mark.parametrize("date,payout,lat,why", [("2025-01-10", 100000, 40.0, "14 days"), ("2025-02-01", 1, 40.0, "between"), ("2025-02-01", 100000, 46.0, "too far"), ("2027-02-01", 100000, 40.0, "up to")])
def test_refusals(lake, date, payout, lat, why):
    with pytest.raises(book.Refused, match=why):
        book.quote(book.connect(lake / "t.db"), book.Model(), lat, -90.0, date, payout, today=TODAY)


def test_limits_hold_between_quote_and_purchase(lake):
    db, m = book.connect(lake / "t.db"), book.Model()
    ask = lambda: book.quote(db, m, 40.0, -90.0, "2025-02-01", 4000000, today=TODAY)
    first, early = ask(), ask()
    book.buy(db, first["id"], today=TODAY)
    # The early quote has no surcharge for the day that is busy now, so it no longer sells.
    with pytest.raises(book.Refused, match="price went up"):
        book.buy(db, early["id"], today=TODAY)
    second = ask()
    assert second["price_cents"] > early["price_cents"]
    book.buy(db, second["id"], today=TODAY)
    with pytest.raises(book.Refused, match="filled up"):
        book.buy(db, early["id"], today=TODAY)


def test_settlement_pays_once_uses_backup_and_refunds(lake):
    db = book.connect(lake / "t.db")
    dates = {"paid": "2025-02-01", "edge": "2025-02-02", "dry": "2025-02-03", "backup": "2025-02-04", "none": "2025-02-05"}
    ids = {k: sell(db, d)[1] for k, d in dates.items()}
    a, b = "USW00000001", "USW00000002"
    # 25 tenths of a millimetre is how NOAA stores exactly 0.10 inch, so it must pay.
    rain(lake, [(a, "2025-02-01", 90), (a, "2025-02-02", 25), (a, "2025-02-03", 24), (b, "2025-02-03", 99), (b, "2025-02-04", 50), (b, "2025-03-20", 0)])
    first = book.settle(db, dt.date(2025, 2, 11))
    assert first == {"due": 5, "paid": 3, "expired": 1, "refunded": 0, "waiting": 1}
    book.settle(db, dt.date(2025, 2, 11))
    book.settle(db, dt.date(2025, 4, 1))
    book.settle(db, dt.date(2025, 4, 1))
    out = {k: db.execute("SELECT outcome, station_used FROM settlements WHERE policy_id=?", (i,)).fetchone() for k, i in ids.items()}
    assert [out[k][0] for k in dates] == ["paid", "paid", "expired", "paid", "refunded"] and out["backup"][1] == b
    paid = db.execute("SELECT SUM(cents) FROM ledger WHERE kind='payout'").fetchone()[0]
    assert paid == -300000
    assert db.execute("SELECT SUM(cents) FROM ledger WHERE policy_id=?", (ids["none"],)).fetchone()[0] == 0


def test_a_late_reading_of_the_named_station_beats_the_backup(lake):
    db, a, b = book.connect(lake / "t.db"), "USW00000001", "USW00000002"
    sell(db)
    early = [(b, "2025-02-01", 0), (b, "2025-02-07", 0)]
    rain(lake, early)
    assert book.settle(db, dt.date(2025, 2, 8))["waiting"] == 1  # only six days of data after the event
    rain(lake, early + [(a, "2025-02-01", 500)])
    assert book.settle(db, dt.date(2025, 2, 8))["paid"] == 1


def test_old_data_never_causes_a_refund(lake):
    db, a = book.connect(lake / "t.db"), "USW00000001"
    sell(db)
    waits = lambda: book.settle(db, dt.date(2025, 12, 1)) == {"due": 1, "paid": 0, "expired": 0, "refunded": 0, "waiting": 1}
    rain(lake, [(a, "2025-01-31", 0)])
    assert waits()
    rain(lake, [(a, "2025-01-31", 0), (a, "2025-03-02", 0)])
    assert waits()  # 29 days of data after the event
    rain(lake, [(a, "2025-01-31", 0), (a, "2025-03-03", 0)])
    assert book.settle(db, dt.date(2025, 12, 1))["refunded"] == 1


def test_silent_stations_are_not_offered_but_old_quotes_still_compute(lake):
    db = book.connect(lake / "t.db")
    q, _ = sell(db)
    assert q["station"] == "USW00000001"
    rain(lake, [("USW00000001", "2025-03-01", 0), ("USW00000002", "2025-06-01", 0), ("USW00000003", "2025-06-01", 0)])
    m, row = book.Model(), db.execute("SELECT * FROM quotes").fetchone()
    new = book.quote(db, m, 40.0, -90.0, "2025-08-01", 100000, today=dt.date(2025, 6, 2))
    assert new["station"] == "USW00000002" and new["backup"] is None
    assert book.compute(json.loads(row["inputs"]), m, assumptions()) == json.loads(row["result"])


def test_buying_twice_is_one_policy(lake):
    db = book.connect(lake / "t.db")
    q, pid = sell(db)
    assert book.buy(db, q["id"], today=TODAY) == pid
    with pytest.raises(book.Refused, match="another day"):
        book.buy(db, book.quote(db, book.Model(), 40.0, -90.0, "2025-03-01", 100000, today=TODAY)["id"], today=TODAY + dt.timedelta(1))


def test_storms_make_the_tail_heavier():
    rng = np.random.default_rng(0)
    n = 1000
    b = pd.DataFrame({"payout": np.full(n, 100), "p_used": 0.2, "doy": 5, "premium": 25, "station": 0})
    losses = np.zeros((37, 50))
    losses[0, :10] = n * 100  # one storm in five years hits everybody
    dep, ind = risk.simulate_dependent(rng, losses, 20000), risk.simulate_independent(rng, b, 20000)
    assert abs(dep.mean() / ind.mean() - 1) < 0.05
    assert np.quantile(dep, 0.995) > 4 * np.quantile(ind, 0.995)


@pytest.mark.parametrize("content,why", [(None, "missing"), (b"", "empty"), (gzip.compress(b"USW1,20250101,PRCP,1,,,W\n"), "8 columns"), (gzip.compress(b"USW1,20250101,PRCP,1,,,W,\n" * 9)[:-12], "cut off")])
def test_bad_files_stop_the_pipeline(tmp_path, content, why):
    if content is not None:
        (tmp_path / "us_prcp_2025.csv.gz").write_bytes(content)
    with pytest.raises(checks.BadData, match=why):
        checks.raw(2025, tmp_path)


def test_day_of_year_bins():
    assert bin_of(1) == 0 and bin_of(5) == 0 and bin_of(6) == 1 and bin_of(366) == 72


walks = sorted((DATA / "models/walk").glob("*.parquet"))


@pytest.mark.skipif(not walks, reason="walk-forward models not built")
def test_no_replay_model_has_seen_its_own_year():
    for f in walks:
        assert pd.read_parquet(f, columns=["trained_through"]).trained_through.max() < int(f.stem), f.name


@pytest.mark.skipif(not (DATA / "sim/replay.json").exists(), reason="replay not built")
def test_replay_records_what_each_model_saw():
    y = json.loads((DATA / "sim/replay.json").read_text())["years"]
    assert y and all(r["trained_through"] < r["year"] for r in y)
