"""Buying at the same moment, reproducing old quotes, and what every quote has to say."""
import json, threading
import pandas as pd, pytest
from fastapi.testclient import TestClient

import raincheck.api as api
import raincheck.book as book
from raincheck.config import assumptions

DAY = str((pd.Timestamp.today() + pd.Timedelta(days=60)).date())
ASK = {"lat": 40.05, "lon": -90.0, "event_date": DAY, "payout_cents": 4000000, "threshold": "0.25"}


def add_model(folder, run, p):
    d = folder / "models" / run
    d.mkdir(parents=True)
    pd.DataFrame([(s, b, t, p, 0.01) for s in ("USW00000001", "USW00000002") for b in range(73) for t in ("0.10", "0.25", "0.50")], columns=["station", "bin", "threshold", "p", "se"]).to_parquet(d / "probs.parquet")
    pd.DataFrame([(40.0, -90.0, b, p, 0.01) for b in range(73)], columns=["lat", "lon", "bin", "p", "se"]).to_parquet(d / "grid.parquet")


def go_live(folder, run):
    (folder / "models/live.json").write_text(json.dumps({"run_id": run}))


@pytest.fixture
def web(tmp_path, monkeypatch):
    for m in (api, book):
        monkeypatch.setattr(m, "DATA", tmp_path)
    monkeypatch.setattr(api, "state", {})
    api.old_model.cache_clear()
    (tmp_path / "lake").mkdir()
    (tmp_path / "sim").mkdir()
    pd.DataFrame({"station": ["USW00000001", "USW00000002"], "lat": [40.0, 40.5], "lon": [-90.0, -90.0], "state": "IL", "name": ["ONE", "TWO"], "region": "Central"}).to_parquet(tmp_path / "lake/stations.parquet")
    add_model(tmp_path, "m1", 0.3)
    go_live(tmp_path, "m1")
    with TestClient(api.app) as c:
        yield c, tmp_path


def test_every_quote_says_what_it_is(web):
    q = web[0].post("/api/quote", json=ASK).json()
    assert "simulation" in q["notice"] and "not an offer" in q["notice"]
    assert q["station_name"] == "One" and f"{q['km']:.0f} km" in q["basis_risk"] and "not on the station" in q["basis_risk"]


@pytest.mark.parametrize("change,code,why", [({"lat": 46}, 422, "too far"), ({"lat": 10}, 422, None), ({"event_date": str(pd.Timestamp.today().date())}, 422, "14 days"), ({"event_date": "soon"}, 422, "not valid"),
                                             ({"payout_cents": 1}, 422, "between"), ({"threshold": "0.75"}, 422, "not offered")])
def test_refusals_reach_the_page(web, change, code, why):
    r = web[0].post("/api/quote", json=ASK | change)
    assert r.status_code == code and (why is None or why in r.json()["detail"])


def test_only_one_of_many_buyers_gets_the_last_place(web):
    c, _ = web
    room = assumptions()["limits"]["station_day"] // ASK["payout_cents"]
    ask = lambda: c.post("/api/quote", json=ASK).json()["id"]
    for _ in range(room - 1):
        assert c.post("/api/buy", json={"quote_id": ask()}).status_code == 200
    quotes, got, start = [ask() for _ in range(10)], [], threading.Barrier(10)

    def go(q):
        start.wait()
        got.append(c.post("/api/buy", json={"quote_id": q}).status_code)
    t = [threading.Thread(target=go, args=(q,)) for q in quotes]
    [x.start() for x in t], [x.join() for x in t]
    assert sorted(got) == [200] + [409] * (len(t) - 1)


def test_one_quote_bought_by_many_callers_is_one_policy(web):
    c, _ = web
    q, ids = c.post("/api/quote", json=ASK).json()["id"], []
    t = [threading.Thread(target=lambda: ids.append(c.post("/api/buy", json={"quote_id": q}).json()["policy_id"])) for _ in range(10)]
    [x.start() for x in t], [x.join() for x in t]
    assert len(ids) == 10 and len(set(ids)) == 1


def test_old_quotes_reproduce_after_model_assumptions_and_capital_change(web, monkeypatch):
    c, folder = web
    q = c.post("/api/quote", json=ASK).json()
    add_model(folder, "m2", 0.4)
    go_live(folder, "m2")
    (folder / "sim/capital_ratio.json").write_text(json.dumps({"all": 0.02, "0.10": 0.02, "0.25": 0.09}))
    new = c.post("/api/quote", json=ASK).json()
    assert new["model"] == "m2" and new["capital_ratio"] == 0.09 and new["price_cents"] != q["price_cents"]
    later = {**assumptions(), "version": "later", "hash": "x", "pricing": {**assumptions()["pricing"], "expense_ratio": 0.5}}
    real = assumptions
    monkeypatch.setattr(api, "assumptions", lambda stored=None: real(stored) if stored else later)
    r = c.get(f"/api/quote/{q['id']}/check").json()
    assert r["same"] and r["stored"] == q["price_cents"]


def test_todays_assumptions_are_archived():
    a = assumptions()
    assert assumptions(f"{a['version']}/{a['hash']}") == a, "copy config/assumptions.yaml to config/archive/<version>-<hash>.yaml"


def test_replay_by_threshold(web):
    c, folder = web
    assert c.get("/api/replay").json()["years"] == []
    one = lambda n: {"summary": {}, "years": [{"year": n}], "weeks": []}
    (folder / "sim/replay.json").write_text(json.dumps(one(1) | {"assumptions": "x", "thresholds": {"0.50": one(3)}}))
    assert c.get("/api/replay").json()["years"] == [{"year": 1}] and c.get("/api/replay?threshold=0.50").json()["years"] == [{"year": 3}]
    assert c.get("/api/replay?threshold=0.25").status_code == 404
