"""Export compact static assets for the GitHub Pages build (no backend required).

Outputs into web/public/static/:
- dashboard.json       summary for Stress test and Example model run tabs
- replay-{t}.json      1985-2025 historical replay per threshold (limits strategy)
- model.json           evaluation and calibration data for Model accuracy tab
- map-grid.json/.bin   73-bin US rain probability grid (Uint16 scaled by 10,000)
- quote-meta.json      reporting stations, pricing config, limits, capital ratios
- quote-probs.bin      [threshold][station][bin] Uint16 pairs (p * 50000, se * 1000000)
- game-shifts.json     pre-dealt 12-contract shifts produced by raincheck.game.deal

Run once from the repo root (via ~/w/rain-check symlink):
    ~/.venvs/rain-check/bin/python scripts/export-pages-data.py
"""
import json
import pathlib

import duckdb
import numpy as np

from raincheck import api, game
from raincheck.config import DATA, assumptions

OUT = pathlib.Path(__file__).resolve().parent.parent / "web" / "public" / "static"
TH = ("0.10", "0.25", "0.50")
MAP_P_SCALE = 10000
P_SCALE = 50000
SE_SCALE = 1000000
SHIFT_COUNT = 100


def write_json(name: str, obj: object) -> None:
    path = OUT / name
    path.write_text(json.dumps(obj, separators=(",", ":")))


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    m = api.model()
    cfg = assumptions()

    # 1. Dashboard (trim unused books array; keep only limits/0.10/all storms in left_out)
    dash = api.dashboard()
    lo = dash.get("left_out")
    if lo:
        dash["left_out"] = {
            "parts": lo["parts"],
            "rows": [
                r for r in lo["rows"]
                if r["threshold"] == "0.10" and r["strategy"] == "limits" and r["rule"] == "all storms"
            ],
        }
    dash["books"] = []
    write_json("dashboard.json", dash)

    # 2. Replay (drop unused weeks array and non-limits strategies)
    for t in TH:
        rep = api.replay(t)
        rep["years"] = [y for y in rep["years"] if y["strategy"] == "limits"]
        rep["weeks"] = []
        write_json(f"replay-{t}.json", rep)

    # 3. Model accuracy (drop unused version history and local date noise)
    mod = api.model_page()
    mod.pop("versions", None)
    write_json("model.json", mod)

    # 4. Map grid (coords stored once, p quantized as Uint16 per bin)
    grid_path = DATA / "models" / m.run_id / "grid.parquet"
    con = duckdb.connect()
    rows = con.execute(
        f"SELECT bin, lat, lon, p FROM '{grid_path}' ORDER BY bin, lat, lon"
    ).fetchall()
    by_bin: dict[int, list[tuple[float, float, float]]] = {}
    for b, lat, lon, p in rows:
        by_bin.setdefault(int(b), []).append((float(lat), float(lon), float(p)))
    coords0 = [[lat, lon] for lat, lon, _ in by_bin[0]]
    n_cells = len(coords0)
    grid_bin = np.zeros((73, n_cells), dtype=np.uint16)
    for b in range(73):
        pts = by_bin[b]
        assert [[lat, lon] for lat, lon, _ in pts] == coords0, f"coord mismatch in bin {b}"
        grid_bin[b] = np.clip(np.round(np.array([p for _, _, p in pts]) * MAP_P_SCALE), 0, 65535).astype(np.uint16)
    write_json("map-grid.json", {"step": 0.75, "p_scale": MAP_P_SCALE, "coords": coords0})
    (OUT / "map-grid.bin").write_bytes(grid_bin.tobytes())

    # 5. Quote metadata + probs binary (reporting stations only)
    rep_idx = np.flatnonzero(m.reporting)
    stations = []
    for i in rep_idx:
        row = m.stations.iloc[i]
        sid = str(m.stations.index[i])
        stations.append([
            sid,
            str(row["name"]).title(),
            str(row["state"]),
            str(row["region"]),
            round(float(row["lat"]), 4),
            round(float(row["lon"]), 4),
        ])
    n_st = len(rep_idx)
    probs = np.zeros((len(TH), n_st, 73, 2), dtype=np.uint16)
    for ti, t in enumerate(TH):
        p_arr = m.p[t][rep_idx]
        se_arr = m.se[t][rep_idx]
        assert p_arr.max() * P_SCALE <= 65535, f"p overflow for {t}: {p_arr.max()}"
        assert se_arr.max() * SE_SCALE <= 65535, f"se overflow for {t}: {se_arr.max()}"
        probs[ti, :, :, 0] = np.round(p_arr * P_SCALE).astype(np.uint16)
        probs[ti, :, :, 1] = np.round(se_arr * SE_SCALE).astype(np.uint16)
    (OUT / "quote-probs.bin").write_bytes(probs.tobytes())
    write_json(
        "quote-meta.json",
        {
            "model": m.run_id,
            "thresholds": list(TH),
            "p_scale": P_SCALE,
            "se_scale": SE_SCALE,
            "rules": cfg["rules"],
            "pricing": cfg["pricing"],
            "limits": cfg["limits"],
            "capital": {t: m.capital.get(t, m.capital.get("all", cfg["pricing"]["default_capital_ratio"])) for t in TH},
            "stations": stations,
        },
    )

    # 6. Game shifts (compact, exact output of raincheck.game.deal)
    shifts = []
    for seed in range(SHIFT_COUNT):
        deals = game.deal(seed, count=game.MAX_DEALS)
        compact = []
        for c in deals:
            h = c["hidden"]
            compact.append({
                "event": c["event"],
                "who": c["who"],
                "scene": c["scene"],
                "says": c["says"],
                "customer": c["customer"],
                "station": c["station"],
                "state": c["state"],
                "lat": c["lat"],
                "lon": c["lon"],
                "day": c["day"],
                "threshold": c["threshold"],
                "premium": c["premium"],
                "low": c["low"],
                "high": c["high"],
                "months": c["months"],
                "h": {
                    "least": h["least"],
                    "model": h["model"],
                    "wet": h["wet"],
                    "days": h["days"],
                    "record": round(h["record"] * game.WEEK * game.YEARS, 1),
                },
            })
        shifts.append({"shift": seed, "contracts": compact})
    write_json(
        "game-shifts.json",
        {
            "quota": game.RULES["quota"],
            "calls": game.CALLS,
            "tries": game.TRIES,
            "reach": game.REACH,
            "years": game.YEARS,
            "week": game.WEEK,
            "shifts": shifts,
        },
    )

    total = 0
    for f in sorted(OUT.iterdir()):
        sz = f.stat().st_size
        total += sz
        print(f"{f.name:20s} {sz:>10,d} bytes")
    print(f"{'TOTAL':20s} {total:>10,d} bytes  (reporting stations: {n_st}, grid cells/bin: {n_cells}, shifts: {SHIFT_COUNT})")


if __name__ == "__main__":
    main()
