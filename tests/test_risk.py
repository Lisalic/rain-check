"""The risk engine on an invented country: one station per city, with storms that cover whole regions for days."""
import copy, sqlite3
import numpy as np, pandas as pd, pytest

import raincheck.book as book
import raincheck.demo as demo
import raincheck.replay as replay
import raincheck.risk as risk
from raincheck.config import assumptions
from raincheck.portfolio import COLS, Slim, portfolio, summarize, variant

REGION = ["South" if c in ("Dallas", "Houston", "San Antonio", "Austin", "New Orleans") else "Other" for c in risk.CITIES]


class Country:
    def __init__(self, seed=0):
        rng = np.random.default_rng(seed)
        n = len(risk.CITIES)
        self.st = pd.DataFrame({"station": [f"USW{i:08d}" for i in range(n)], "lat": risk.METRO[:, 0], "lon": risk.METRO[:, 1], "region": REGION, "state": "XX", "name": risk.CITIES})
        self.start = {y: int((np.datetime64(f"{y}-01-01") - risk.EPOCH).astype(int)) for y in range(1970, 2027)}
        days = self.start[2026]
        storm = {r: np.repeat(rng.random(days // 5 + 1) < 0.2, 5)[:days] for r in set(REGION)}
        self.rain = np.array([np.where(storm[r], rng.random(days) < 0.9, rng.random(days) < 0.03) for r in REGION]).astype(np.int8)
        self.filled = self.rain
        self.true_p = np.repeat(self.rain.mean(1)[:, None], 73, 1)

    def walk(self, trained_through=2024):
        d = pd.DataFrame([(s, b, p) for s, p in zip(self.st.station, self.true_p[:, 0]) for b in range(73)], columns=["station", "bin", "p"])
        return d.assign(p_base=d.p, se=0.005, trained_through=trained_through)


@pytest.fixture(scope="module")
def land():
    return Country()


def small(book="today", buyers="base", scale=1, n=2500):
    c = variant(assumptions(), book, buyers, scale)
    c["customers"]["per_year"] = n
    return c


def test_missing_days_come_from_the_nearest_station_that_reported():
    st = pd.DataFrame({"lat": [40.0, 40.1, 40.5, 48.0], "lon": [-90.0] * 4})
    rain = np.array([[-1, -1, -1, 1], [-1, 0, -1, 0], [1, 1, -1, 0], [0, 0, 0, 0]], dtype=np.int8)
    out = risk.fill_missing(rain, st)
    assert out[0].tolist() == [1, 0, -1, 1]  # second station, first station, nobody within reach, own reading
    assert rain[0, 0] == -1


def test_filling_keeps_the_storms_of_years_without_a_station(land):
    """Half of the stations open late. With average days in the gap the early years look far calmer than they were."""
    late = copy.copy(land)
    late.st = pd.concat([land.st, land.st.assign(lat=land.st.lat + 0.1)], ignore_index=True)
    late.rain = np.vstack([land.rain, land.rain])
    late.rain[len(land.st):, : land.start[2000]] = -1
    b = pd.DataFrame({"station": np.arange(len(land.st), 2 * len(land.st)), "doy": 100, "payout": 100, "p_used": 0.2})
    late.filled = late.rain
    calm = risk.block_losses(b, late, range(1970, 2000), 10).std(1).max()
    late.filled = risk.fill_missing(late.rain, late.st)
    assert calm == 0 and risk.block_losses(b, late, range(1970, 2000), 10).std(1).max() > 100


def test_blocks_hold_every_day_once(land):
    b = pd.DataFrame({"station": 0, "doy": np.arange(366), "payout": 100, "p_used": 0.2})
    d = risk.day_losses(b, land, range(1970, 2025))
    assert np.allclose(risk.block_losses(b, land, None, 10, d).sum(0), d.sum(0))
    assert (risk.block_losses(b, land, None, 10, d, np.maximum).max(0) == d.max(0)).all()


def test_same_seed_same_result_and_same_years_for_every_insurer(land):
    c = small()
    a, b = portfolio(3, 2000, Slim(land), land.walk(), c), portfolio(3, 2000, Slim(land), land.walk(), c)
    assert a == b and a != portfolio(4, 2000, Slim(land), land.walk(), c)
    d = pd.DataFrame(a, columns=COLS).set_index("strategy")
    big = pd.DataFrame(portfolio(3, 2000, Slim(land), land.walk(), small(scale=1000)), columns=COLS).set_index("strategy")
    # Limits that never bind must give exactly the insurer without limits.
    assert big.loc["limits"].drop("portfolio").tolist() == big.loc["storms"].drop("portfolio").tolist()
    assert d.loc["storms", "capital"] > d.loc["model", "capital"] and d.loc["storms", "failures"] <= d.loc["model", "failures"]


@pytest.mark.parametrize("which", ["today", "crowded"])
def test_limits_are_never_exceeded(land, which):
    c = small(which, n=20000)
    f = risk.customers(np.random.default_rng(1), c, 2025, np.arange(len(land.st)), land.st)
    tab, _ = risk.tables(land, land.walk())
    region = land.st.region.to_numpy()
    free, held = (risk.sell(c, s, f, tab, region, land.true_p, 0.05) for s in ("storms", "limits"))
    assert 0 < len(held) < len(free)
    held = held.assign(region=region[held.station])
    for key, by in (("station_day", ["doy", "station"]), ("region_day", ["doy", "region"]), ("total_day", ["doy"])):
        assert held.groupby(by).payout.sum().max() <= c["limits"][key]
    if which == "crowded":
        assert set(held.region) == {"South"}


def test_customers_who_know_more_buy_only_when_it_is_cheap(land):
    tab, _ = risk.tables(land, land.walk())
    tab["p"] = tab["p"] * 0.7  # the model is wrong in the customers' favour
    for buyers, share in (("none_informed", 0), ("half_informed", 0.5), ("all_informed", 1)):
        f = risk.customers(np.random.default_rng(1), small(buyers=buyers), 2025, np.arange(len(land.st)), land.st)
        assert f.informed.mean() == pytest.approx(share, abs=0.05)
        b = risk.sell(assumptions(), "storms", f, tab, land.st.region.to_numpy(), land.true_p, 0.01)
        i = b[b.informed]
        assert (i.premium <= i.payout * land.true_p[i.station, 0]).all()


def test_summary_compares_limits_with_no_limits(land):
    d = pd.DataFrame([r for s in range(3) for r in portfolio(s, 500, Slim(land), land.walk(), small("crowded", n=8000))], columns=COLS)
    r = summarize(d)
    s = r["strategies"]
    assert r["limits_against_storms"]["premium_given_up"] == pytest.approx(1 - s["limits"]["mean_premium_dollars"] / s["storms"]["mean_premium_dollars"], abs=1e-3)
    assert s["storms"]["survival_rate_range"][0] <= s["storms"]["survival_rate"] <= s["storms"]["survival_rate_range"][1]


@pytest.fixture
def folder(tmp_path, monkeypatch, land):
    for m in (book, demo, risk, replay):
        monkeypatch.setattr(m, "DATA", tmp_path)
    return tmp_path


def test_replay_refuses_a_model_that_saw_its_year_and_adds_up(folder, land):
    for t, d in (("0.10", "walk"), ("0.50", "walk_0.50")):
        (folder / "models" / d).mkdir(parents=True)
        land.walk(1999).to_parquet(folder / f"models/{d}/2000.parquet")
        years, _ = replay.run(2000, 2000, land, threshold=t)
        for r in years:
            net = r["premium"] * (1 - assumptions()["pricing"]["expense_ratio"])
            assert r["end"] == pytest.approx(r["capital"] + net - r["paid"] - r["refunded"], abs=2)
    land.walk(2000).to_parquet(folder / "models/walk/2000.parquet")
    with pytest.raises(AssertionError, match="has seen"):
        replay.run(2000, 2000, land)


def test_invented_book_adds_up_and_never_replaces_real_policies(folder, land):
    (folder / "models/m1").mkdir(parents=True)
    (folder / "models/live.json").write_text('{"run_id": "m1"}')
    st = land.st.assign(elev=100.0)
    (folder / "lake").mkdir()
    st.to_parquet(folder / "lake/stations.parquet")
    pd.DataFrame([(s, b, t, p, 0.01) for s in st.station for b in range(73) for t, p in (("0.10", 0.3), ("0.25", 0.2), ("0.50", 0.1))],
                 columns=["station", "bin", "threshold", "p", "se"]).to_parquet(folder / "models/m1/probs.parquet")
    dates = pd.date_range("2025-01-01", "2025-12-31").date
    rng = np.random.default_rng(0)
    d = pd.DataFrame([(s, x, int(v)) for s in st.station for x, v in zip(dates, rng.choice([0, 30, 70, 200], len(dates), p=[.7, .1, .1, .1])) if rng.random() > 0.02], columns=["station", "date", "prcp_tenths_mm"])
    (folder / "lake/settlement_daily/year=2025").mkdir(parents=True)
    d.to_parquet(folder / "lake/settlement_daily/year=2025/a.parquet")
    r = demo.main(2025, 300)
    assert r["sold"] > 50 and r["first"]["paid"] and r["first"]["refunded"] and r["again"]["due"] == 0
    db = sqlite3.connect(folder / "app.db")
    rows = db.execute("""SELECT p.premium_cents, p.payout_cents, p.threshold_tenths, s.outcome, s.rain_tenths, (SELECT SUM(cents) FROM ledger l WHERE l.policy_id=p.id)
        FROM policies p JOIN settlements s ON s.policy_id=p.id""").fetchall()
    assert len(rows) == r["sold"] and {x[2] for x in rows} == {25, 63, 127}
    for premium, payout, threshold, outcome, rain, balance in rows:
        assert balance == {"paid": premium - payout, "expired": premium, "refunded": 0}[outcome]
        assert outcome == ("refunded" if rain is None else "paid" if rain >= threshold else "expired")
    assert "kept" in demo.main(2025, 300)
    assert demo.main(2025, 200, fresh=True)["sold"] < r["sold"]
    db = sqlite3.connect(folder / "app.db")
    db.execute("UPDATE policies SET demo=0 WHERE id=(SELECT id FROM policies LIMIT 1)")
    db.commit()
    before = db.execute("SELECT COUNT(*) FROM policies").fetchone()
    assert "not made by this script" in demo.main(2025, 300, fresh=True)["kept"]
    assert sqlite3.connect(folder / "app.db").execute("SELECT COUNT(*) FROM policies").fetchone() == before
