"""The pricing game: same number same shift, nothing secret leaks, and the balance simulator plays by the real rules."""
import json
import numpy as np, pytest
from fastapi.testclient import TestClient

import raincheck.api as api
from raincheck import game
from raincheck.config import DATA, ROOT

real = pytest.mark.skipif(not (DATA / "sim/game.npz").exists(), reason="needs data/sim/game.npz from scripts/build-game.py")
web = TestClient(api.app)
CARD = {"premium": 1000, "hidden": {"least": 5000, "model": 8000, "wet": [7, 0, 0, 0, 0, 0, 0, 0, 0, 0], "days": [[1] * 7] + [[0] * 7] * 9, "record": 0.1}}


def test_settling_by_hand():
    assert game.settle(CARD, [4000, 6000]) == {"signed": 6000, "you": 4000, "model_signed": 8000, "model": 2000}  # ten premiums less one year of rain
    assert game.settle(CARD, [4000, 4900])["you"] == 0 and game.settle(CARD, [])["signed"] == 0
    assert game.settle(CARD, [5000, 9000])["signed"] == 5000  # the first good offer is taken


def test_secrets_stay_until_the_contract_is_closed():
    assert game.answer(CARD, [4000]) == {"closed": False}
    assert game.answer(CARD, [4000], away=True)["closed"] and game.answer(CARD, [4000, 4500])["least"] == 5000
    assert "hidden" not in game.shown(CARD)


@pytest.mark.parametrize("raw,nice", [("GREYBULL S BIG HORN CO AP", "Greybull South Big Horn"), ("BRONTE 11 NNE", "Bronte"), ("NY CITY CNTRL PARK", "New York Central Park"), ("MCALLEN MILLER INTL AP", "McAllen Miller")])
def test_town_names(raw, nice):
    assert game.town(raw) == nice


@real
def test_shifts():
    assert game.deal(7) == game.deal(7) != game.deal(8)
    for seed in range(150):
        d = game.deal(seed)
        assert len(d) == 10 and len({c["event"] for c in d}) == 10 and len({c["state"] for c in d}) == 10
        for c in d:
            h = c["hidden"]
            assert game.STEP <= c["low"] <= h["least"] <= c["high"] <= game.MOST and len(h["wet"]) == 10 and max(h["wet"]) <= 7 and h["model"] > 0


@real
def test_wet_days_match_the_readings():
    duckdb = pytest.importorskip("duckdb")
    g = game.pool()
    c = game.deal(3)[0]
    at = next(i for i, t in enumerate(g["town"]) if t == c["station"] and str(g["state"][i]) == c["state"])
    cut = {"0.10": 25, "0.25": 63, "0.50": 127}[c["threshold"]]
    got = duckdb.execute(f"""SELECT year(date) y, COUNT(*) FILTER (prcp_tenths_mm >= {cut}) FROM '{DATA}/lake/settlement_daily/**/*.parquet'
        WHERE station = '{g["ids"][at]}' AND dayofyear(date) - CASE WHEN year(date) % 4 = 0 AND month(date) > 2 THEN 1 ELSE 0 END BETWEEN {c["day"] + 1} AND {c["day"] + 7}
        AND NOT (month(date) = 2 AND day(date) = 29) AND year(date) BETWEEN 2015 AND 2024 GROUP BY 1 ORDER BY 1""").fetchall()
    assert [n for _, n in got] == c["hidden"]["wet"]


@real
def test_the_page_sees_no_secret():
    r = web.get("/api/game", params={"shift": 5}).json()
    assert len(r["contracts"]) == 10 and not any(k in json.dumps(r) for k in ('"hidden"', '"least"', '"model"', '"wet"', '"days"', '"record"', '"chance"'))
    say = lambda **k: web.post("/api/game/offer", json={"shift": 5, "contract": 0, **k})
    assert say(offers=[100]).json() == {"closed": False}
    done = say(offers=[100, r["contracts"][0]["high"]]).json()
    assert [sum(y) for y in done["days"]] == done["wet"]
    assert done["closed"] and done["signed"] == r["contracts"][0]["high"] and len(done["wet"]) == 10
    assert web.get("/api/game/record", params={"shift": 5, "contract": 0}).json()["record"] == done["record"]
    for bad in ({"offers": []}, {"offers": [500, 400]}, {"offers": [5]}, {"offers": [100, 200, 300]}):
        assert say(**bad).status_code == 422


def test_without_contracts_it_says_what_to_do(monkeypatch, tmp_path):
    monkeypatch.setattr(game, "DATA", tmp_path)
    game.pool.cache_clear(); api.shift.cache_clear()
    r = web.get("/api/game", params={"shift": 1})
    game.pool.cache_clear()
    assert r.status_code == 503 and "build-game.py" in r.json()["detail"]


@real
def test_the_simulator_plays_by_the_same_rules(monkeypatch):
    """The balance numbers come from its own fast arithmetic, so that must agree with settle()."""
    monkeypatch.setattr("sys.argv", ["x"])
    sim = {}
    exec((ROOT / "scripts/game-balance.py").read_text().split("win = ")[0], sim)
    a, r = sim["table"](0, 30), np.random.default_rng(1)
    offers = np.sort(r.uniform(a["low"] * 0.8, a["high"] * 1.1, (2, 30, 10)), 0)
    you, model, signed = sim["play"](a, offers)
    for seed in range(30):
        done = [game.settle(c, [int(x) // 100 * 100 for x in offers[:, seed, i]]) for i, c in enumerate(game.deal(seed))]
        assert abs(you[seed] - sum(d["you"] for d in done)) < 6 and abs(model[seed] - sum(d["model"] for d in done)) < 6 and signed[seed] == sum(d["signed"] > 0 for d in done)
