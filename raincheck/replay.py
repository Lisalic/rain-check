"""Replays 1985 to 2025 with real weather. Each year is priced by a model trained only on earlier years.
python -m raincheck.replay [first last]"""
import json, sys, zlib
import numpy as np, pandas as pd

from .config import DATA, assumptions
from .risk import STRATEGIES, History, block_losses, capital_needed, customers, sell, simulate_dependent, tables, walk_file


def ratio_of(capital, book):
    return capital / max(book.payout.sum(), 1)


def run(first=1985, last=2025, hist=None, seed=1, detail=True, threshold="0.10"):
    cfg = assumptions()
    hist = hist or History(threshold=cfg["thresholds_tenths_mm"][threshold])
    region = hist.st.region.to_numpy()
    ratio = {s: cfg["pricing"]["default_capital_ratio"] for s in STRATEGIES}
    years, weeks = [], []
    for y in range(first, last + 1):
        walk = pd.read_parquet(walk_file(threshold, y))
        if int(walk.trained_through.max()) >= y:
            raise AssertionError(f"the model for {y} has seen {int(walk.trained_through.max())}")
        tab, usable = tables(hist, walk)
        rng = np.random.default_rng([seed, y])
        f = customers(rng, cfg, y, usable, hist.st)
        past = list(range(cfg["capital"]["storms_since"], y))  # only years before this one
        for name, s in STRATEGIES.items():
            r = np.random.default_rng([seed, y, zlib.crc32(name.encode())])
            book = sell(cfg, name, f, tab, region, hist.true_p, ratio[name])
            losses = block_losses(book, hist, past, cfg["capital"]["block_days"])
            capital = capital_needed(r, cfg, book, losses, s["dependence"])
            ratio[name] = ratio_of(capital, book)  # next year's prices use this year's own risk estimate
            true_risk = simulate_dependent(np.random.default_rng([seed, y, 9]), losses, 20000)  # the same years for every insurer
            net = book.premium.sum() * (1 - cfg["pricing"]["expense_ratio"])
            w = hist.rain[book.station, hist.start[y] + book.doy]
            paid, refund = np.where(w == 1, book.payout, 0), np.where(w < 0, book.premium, 0)
            # Premiums arrive evenly over the year before events, so all of them are counted on 1 January.
            cash = capital + net - np.cumsum(np.bincount(book.doy, paid + refund, minlength=366))
            years.append({"year": y, "strategy": name, "requests": len(f), "policies": len(book), "exposure": int(book.payout.sum()), "premium": int(book.premium.sum()),
                          "expected": round(float((book.payout * book.p_used).sum())), "paid": int(paid.sum()), "refunded": int(refund.sum()), "missing": int((w < 0).sum()), "capital": round(capital),
                          "end": round(float(cash[-1])), "lowest": round(float(cash.min())), "failed": bool(cash.min() < 0), "trained_through": int(walk.trained_through.max()),
                          "simulated_failure_rate": round(float((true_risk > capital + net).mean()), 5),
                          "worst_day": str(np.datetime64(f"{y}-01-01") + np.timedelta64(int(np.argmax(np.bincount(book.doy, paid, minlength=366))), "D")), "worst_day_paid": int(np.bincount(book.doy, paid, minlength=366).max())})
            if detail:
                weeks.append({"year": y, "strategy": name, "cash": [round(float(v) / 100) for v in cash[6::7]]})
        print(threshold, y, {r["strategy"]: (r["policies"], round(r["paid"] / max(r["premium"], 1), 2), "FAILED" if r["failed"] else "ok") for r in years[-4:]}, flush=True)
    return years, weeks


def summarize(years):
    out = {}
    for s, g in pd.DataFrame(years).groupby("strategy"):
        out[s] = {"label": STRATEGIES[s]["label"], "policies": int(g.policies.sum()), "premium": int(g.premium.sum()), "paid": int(g.paid.sum()), "expected": int(g.expected.sum()),
                  "years_failed": int(g.failed.sum()), "years": len(g), "loss_ratio": round(g.paid.sum() / g.premium.sum(), 4), "mean_simulated_failure_rate": round(float(g.simulated_failure_rate.mean()), 5)}
    return out


if __name__ == "__main__":
    a = [int(x) for x in sys.argv[1:3]] or [1985, 2025]
    res = {}
    for t in assumptions()["thresholds_tenths_mm"]:
        years, weeks = run(*a, threshold=t)
        res[t] = {"summary": summarize(years), "years": years, "weeks": weeks}
        print(t, json.dumps(res[t]["summary"], indent=1))
    (DATA / "sim").mkdir(exist_ok=True)
    tmp = DATA / "sim/replay.json.part"
    tmp.write_text(json.dumps(res.pop("0.10") | {"assumptions": assumptions()["version"], "thresholds": res}))
    tmp.rename(DATA / "sim/replay.json")
