"""Builds data/sim/game.npz: everything the pricing game needs, so that the API never reads the lake during a game.
python scripts/build-game.py      (about 15 seconds)

Clues come from 1985 to 2014. The rival is the model trained through 2014. Contracts settle on 2015 to 2024, which neither has seen."""
import sys

import duckdb, numpy as np, pandas as pd

sys.path.insert(0, ".")
from raincheck.config import DATA, assumptions

CLUES, SETTLE, TH = (1985, 2014), (2015, 2024), ["0.10", "0.25", "0.50"]
cuts = [assumptions()["thresholds_tenths_mm"][t] for t in TH]
con = duckdb.connect()
walk = {}
for t in TH:
    w = pd.read_parquet(DATA / f"models/walk{'' if t == '0.10' else '_' + t}/2015.parquet")
    assert int(w.trained_through.max()) <= CLUES[1], "the rival has seen the years that settle the contracts"
    walk[t] = w
rain = con.execute(f"""SELECT station, year, month(date) m, day(date) d, prcp_tenths_mm r FROM '{DATA}/lake/settlement_daily/*/*.parquet'
    WHERE year BETWEEN {CLUES[0]} AND {SETTLE[1]} AND NOT (month(date)=2 AND day(date)=29)""").df()
rain["doy"] = (pd.to_datetime(dict(year=2001, month=rain.m, day=rain.d)).dt.dayofyear - 1).astype(np.int16)
stations = pd.read_parquet(DATA / "lake/stations.parquet").set_index("station")
ids = sorted(set(stations.index) & set.intersection(*(set(w.station) for w in walk.values())) & set(rain.station))
rain = rain[rain.station.isin(ids)]
s = pd.Categorical(rain.station, categories=ids).codes
cube = np.full((len(ids), SETTLE[1] - CLUES[0] + 1, 365), -1, np.int16)
cube[s, rain.year - CLUES[0], rain.doy] = np.minimum(rain.r, 32000)
split = CLUES[1] - CLUES[0] + 1
old, new = cube[:, :split], cube[:, split:]
# Only stations with 15 good years of clues and nearly complete settlement years
good = ((old >= 0).sum(2) >= 330).sum(1) >= 15
good &= (new >= 0).mean((1, 2)) >= 0.97
ids, old, new = np.array(ids)[good], old[good], new[good]
month = pd.date_range("2001-01-01", periods=365).month.to_numpy() - 1
share = lambda wet, seen: wet.sum() / max(seen.sum(), 1)
monthly = np.array([[share((o[:, month == m] >= cuts[0]), (o[:, month == m] >= 0)) for m in range(12)] for o in old], np.float32)
near = np.zeros((3, len(ids), 365), np.float32)  # wet share within 7 days of the date: what a call to the weather office reveals
for k, c in enumerate(cuts):
    wet, seen = (old >= c).sum(1).astype(float), (old >= 0).sum(1).astype(float)
    roll = lambda a: sum(np.roll(a, i, 1) for i in range(-7, 8))
    near[k] = roll(wet) / np.maximum(roll(seen), 1)
p, se = (np.stack([walk[t].pivot_table(index="station", columns="bin", values=v).loc[ids].to_numpy(np.float32) for t in TH]) for v in ("p", "se"))
level = np.where(new < 0, -1, sum((new >= c).astype(np.int8) for c in cuts)).astype(np.int8)
st = stations.loc[ids]
out = DATA / "sim/game.npz"
np.savez_compressed(out, ids=ids, name=st.name.to_numpy(str), state=st.state.to_numpy(str), region=st.region.to_numpy(str), lat=st.lat, lon=st.lon, monthly=monthly, near=near, p=p, se=se, level=level)
print(len(ids), "stations,", int((level >= 0).all(1).sum()), "station dates with all ten years,", round(out.stat().st_size / 1e6, 1), "MB")
print("wet share of 2015-2024 at 0.10/0.25/0.50:", [round(float((level > k).sum() / (level >= 0).sum()), 4) for k in range(3)], "model said", p.mean((1, 2)).round(4))
