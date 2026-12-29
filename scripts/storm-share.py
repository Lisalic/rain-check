"""How much of the storm-blind insurer's failures comes from ignoring storms, and how much from rain probabilities that are too low?
Three ways to size the capital of the same policies, tested on the same simulated years:
independent coins with the model's probabilities, independent coins with the frequencies of 1995 to 2024, and whole storms of 1995 to 2024.
python scripts/storm-share.py [portfolios]"""
import sys
import numpy as np, pandas as pd

from raincheck.config import assumptions
from raincheck.risk import History, block_losses, capital_needed, customers, day_losses, sell, simulate_dependent, tables, walk_file

n, years = int(sys.argv[1]) if len(sys.argv) > 1 else 40, 20000
cfg, h = assumptions(), History(threshold=25)
tab, usable = tables(h, pd.read_parquet(walk_file("0.10", 2025)))
region, block, out = h.st.region.to_numpy(), cfg["capital"]["block_days"], []
for seed in range(n):
    f = customers(np.random.default_rng([seed, 77]), cfg, 2025, usable, h.st)
    f = f[f.doy < 365]
    rng, ratio = np.random.default_rng([seed, 1]), cfg["pricing"]["default_capital_ratio"]
    for _ in range(2):  # prices depend on the capital held, and the other way round
        b = sell(cfg, "model", f, tab, region, h.true_p, ratio)
        days = day_losses(b, h, range(1970, 2025))
        recent = block_losses(b, h, None, block, days[:, 25:])
        ratio = capital_needed(rng, cfg, b, recent, False) / b.payout.sum()
    stn, doy = b.station.to_numpy(), b.doy.to_numpy()
    seen = np.stack([h.filled[stn, h.start[y] + doy + k] for y in range(1995, 2025) for k in range(-5, 5)])
    counted = b.assign(p_used=np.where(seen >= 0, seen, 0).sum(0) / np.maximum((seen >= 0).sum(0), 1))
    truth = simulate_dependent(np.random.default_rng([seed, 99]), block_losses(b, h, None, block, days), years)
    net = b.premium.sum() * (1 - cfg["pricing"]["expense_ratio"])
    for name, book, dependent in (("coins, model's probabilities", b, False), ("coins, counted frequencies", counted, False), ("whole storms", b, True)):
        cap = capital_needed(np.random.default_rng([seed, 2]), cfg, book, recent, dependent)
        out.append((name, (truth <= cap + net).mean(), cap / 100))
r = pd.DataFrame(out, columns=["capital sized with", "survival", "capital"])
r["portfolio"] = np.arange(len(r)) // 3
pick = [r[r.portfolio.isin(np.random.default_rng(i).integers(0, n, n))].groupby("capital sized with").survival.mean() for i in range(1000)]
t = r.groupby("capital sized with", sort=False)[["survival", "capital"]].mean()
q = pd.DataFrame(pick).quantile([.025, .975]).T
t["low"], t["high"] = q[.025], q[.975]
print(f"{n} simulated portfolios, {years} simulated years each")
print(t.round(4).to_string())
