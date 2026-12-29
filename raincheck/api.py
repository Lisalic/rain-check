"""The quote service. Quotes are table lookups: no model runs per request.
uvicorn raincheck.api:app --port 8300"""
import datetime as dt, functools, json, os, threading, time
from contextlib import asynccontextmanager

import duckdb
from fastapi import FastAPI, HTTPException, Query
from pydantic import BaseModel, Field

from . import game
from .book import Model, Refused, buy, compute, connect, quote
from .config import DATA, assumptions

state, loading, mine = {}, threading.Lock(), threading.local()


def store():
    """One open connection per thread: closing the last one after every request forced a slow disk flush."""
    f = DATA / "app.db"
    which = (str(f), f.stat().st_ino if f.exists() else 0)
    if getattr(mine, "which", None) != which:  # first use, or the file was replaced
        mine.db = connect()
        mine.which = (str(f), f.stat().st_ino)
    return mine.db


def model() -> Model:
    """A promotion, a rollback, a new capital ratio or a daily load of readings takes effect without a restart."""
    files = [DATA / "models/live.json", DATA / "sim/capital_ratio.json", DATA / "lake/settlement_daily"]
    stamp = [f.stat().st_mtime_ns if f.exists() else 0 for f in files]
    if state.get("stamp") != stamp:
        with loading:
            if state.get("stamp") != stamp:
                state.update(model=Model())
                state.update(stamp=stamp)
    return state["model"]


@functools.lru_cache(4)
def old_model(run_id):
    return Model(run_id)


@asynccontextmanager
async def life(app):
    connect().close()
    if (DATA / "models/live.json").exists():
        model()
    yield


app = FastAPI(title="Rain Check (simulation)", lifespan=life)


class QuoteIn(BaseModel):
    lat: float = Field(ge=24, le=50)
    lon: float = Field(ge=-125, le=-66)
    event_date: str
    payout_cents: int
    threshold: str = "0.10"


class BuyIn(BaseModel):
    quote_id: str


def read(path, default=None):
    f = DATA / path
    return json.loads(f.read_text()) if f.exists() else default


@app.post("/api/quote")
def post_quote(q: QuoteIn):
    db = store()
    try:
        t = time.perf_counter()
        r = quote(db, model(), **q.model_dump())
        r["ms"] = round((time.perf_counter() - t) * 1000, 2)
        return r
    except Refused as e:
        raise HTTPException(422, str(e))


@app.post("/api/buy")
def post_buy(b: BuyIn):
    db = store()
    try:
        return {"policy_id": buy(db, b.quote_id)}
    except Refused as e:
        raise HTTPException(409, str(e))


@app.get("/api/quote/{qid}/check")
def check(qid: str):
    """Recomputes a stored quote from its inputs and versions."""
    db = store()
    r = db.execute("SELECT * FROM quotes WHERE id=?", (qid,)).fetchone()
    if not r:
        raise HTTPException(404, "unknown quote")
    i = json.loads(r["inputs"])
    try:
        again = compute(i, model() if i["model"] == model().run_id else old_model(i["model"]), assumptions(i["assumptions"]))
    except (KeyError, FileNotFoundError):
        raise HTTPException(409, f"model {i['model']} or assumptions {i['assumptions']} are no longer kept")
    return {"stored": r["price_cents"], "recomputed": again["price_cents"], "same": r["price_cents"] == again["price_cents"] and json.loads(r["result"]) == again}


@app.get("/api/map")
def rain_map(day: int = Query(ge=1, le=366)):
    b = min((day - 1) // 5, 72)
    rows = duckdb.connect().execute(f"SELECT lat, lon, p, se FROM '{DATA}/models/{model().run_id}/grid.parquet' WHERE bin=?", [b]).fetchall()
    return {"day": day, "step": 0.75, "cells": [[a, o, round(p, 4), round(s, 4)] for a, o, p, s in rows]}


@app.get("/api/dashboard")
def dashboard():
    db = store()
    one = lambda q: dict(db.execute(q).fetchone())
    many = lambda q: [dict(r) for r in db.execute(q)]
    return {
        "totals": one("""SELECT (SELECT COUNT(*) FROM policies) policies, (SELECT COALESCE(SUM(cents),0) FROM ledger WHERE kind='premium') premiums,
            (SELECT -COALESCE(SUM(cents),0) FROM ledger WHERE kind='payout') payouts, (SELECT COALESCE(SUM(cents),0) FROM ledger) balance,
            (SELECT COUNT(*) FROM policies WHERE id NOT IN (SELECT policy_id FROM settlements)) open"""),
        "expected_payouts": one("SELECT COALESCE(SUM(p.payout_cents*p.p),0) cents FROM policies p JOIN settlements s ON s.policy_id=p.id WHERE s.outcome!='refunded'")["cents"],
        "outcomes": many("SELECT outcome, COUNT(*) n, SUM(amount_cents) cents FROM settlements GROUP BY 1"),
        "regions": many("""SELECT p.region, COUNT(*) policies, SUM(p.payout_cents) exposure, SUM(p.premium_cents) premiums,
            COALESCE(SUM(CASE WHEN s.outcome='paid' THEN s.amount_cents END),0) paid FROM policies p LEFT JOIN settlements s ON s.policy_id=p.id GROUP BY 1 ORDER BY exposure DESC"""),
        "by_month": many("""SELECT substr(p.event_date,1,7) AS month, SUM(p.premium_cents) premiums, COALESCE(SUM(CASE WHEN s.outcome='paid' THEN s.amount_cents END),0) paid
            FROM policies p LEFT JOIN settlements s ON s.policy_id=p.id GROUP BY 1 ORDER BY 1"""),
        "worst_days": many("SELECT p.event_date, COUNT(*) policies, SUM(s.amount_cents) paid FROM settlements s JOIN policies p ON p.id=s.policy_id WHERE s.outcome='paid' GROUP BY 1 ORDER BY paid DESC LIMIT 5"),
        "limits": assumptions()["limits"], "stress": read("sim/survival.json"), "books": read("sim/books.json", []), "left_out": read("sim/left_out.json"), "demo": one("SELECT COALESCE(SUM(demo),0) n FROM policies")["n"]}


@app.get("/api/replay")
def replay(threshold: str = "0.10"):
    r = read("sim/replay.json") or {}
    r = {**r, **r.get("thresholds", {}).get(threshold, {})} if threshold != "0.10" else r
    if threshold != "0.10" and threshold not in r.get("thresholds", {}):
        raise HTTPException(404, "no replay for that rain amount")
    return {"threshold": threshold, "offered": ["0.10", *r.get("thresholds", {})], **{k: r.get(k, d) for k, d in (("summary", {}), ("years", []), ("weeks", []))}}


@app.get("/api/model")
def model_page():
    from .registry import history
    f = DATA / "lake/freshness.json"
    m = model()
    return {"live": m.live, "info": read(f"models/{m.run_id}/info.json"), "evaluation": read("models/eval_full.json"), "calibration": read("models/calibration_full.json"),
            "others": {t: read(f"models/eval_full_{t}.json") for t in ("0.25", "0.50") if (DATA / f"models/eval_full_{t}.json").exists()},
            "versions": history(), "freshness": json.loads(f.read_text()) if f.exists() else None, "stations": int(m.reporting.sum()), "today": dt.date.today().isoformat()}


class OfferIn(BaseModel):
    shift: int = Field(ge=0, le=game.LAST_SHIFT)
    contract: int = Field(ge=0, lt=game.MAX_DEALS)
    offers: list[int] = Field(max_length=game.TRIES)
    away: bool = False
    count: int = Field(default=game.DEALS, ge=1, le=game.MAX_DEALS)


@functools.lru_cache(256)
def shift(seed, count=game.DEALS):
    try:
        return game.deal(seed, count=count)
    except game.Missing as e:
        raise HTTPException(503, str(e))


@app.get("/api/game")
def game_shift(shift_no: int = Query(alias="shift", ge=0, le=game.LAST_SHIFT), count: int = Query(default=game.DEALS, ge=1, le=game.MAX_DEALS)):
    """Contracts of the pricing game. Nothing is stored: the shift number and count are the whole game."""
    return {"shift": shift_no, "contracts": [game.shown(c) for c in shift(shift_no, count)], "quota": game.RULES["quota"], "calls": game.CALLS, "tries": game.TRIES, "reach": game.REACH}


@app.get("/api/game/record")
def game_record(shift_no: int = Query(alias="shift", ge=0, le=game.LAST_SHIFT), contract: int = Query(ge=0, lt=game.MAX_DEALS), count: int = Query(default=game.DEALS, ge=1, le=game.MAX_DEALS)):
    """The weather office: how many of 70 days around this date were wet enough in 1985 to 2014."""
    if contract >= count:
        raise HTTPException(422, "Unknown contract.")
    return {"record": round(shift(shift_no, count)[contract]["hidden"]["record"] * game.WEEK * game.YEARS, 1)}


@app.post("/api/game/offer")
def game_offer(o: OfferIn):
    if o.contract >= o.count:
        raise HTTPException(422, "Unknown contract.")
    if any(not game.STEP <= x <= game.MOST for x in o.offers) or o.offers != sorted(set(o.offers)) or not (o.offers or o.away):
        raise HTTPException(422, f"An offer is between ${game.STEP} and ${game.MOST:,}, and a second one must be higher.")
    return game.answer(shift(o.shift, o.count)[o.contract], o.offers, o.away)


@app.get("/api/health")
def health():
    return {"ok": True, "model": state.get("model").run_id if state.get("model") else None, "pid": os.getpid()}
