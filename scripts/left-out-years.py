"""Do reserves sized on all storms since 1970 hold in years that were left out of the sizing? Plan: docs/decisions/011-reserves-on-all-storms.md
python scripts/left-out-years.py [portfolios at 0.10 inch] [portfolios at 0.25 and 0.50] [simulated years]     CORES=2"""
import json, multiprocessing as mp, os, sys, time
for k in ("OPENBLAS_NUM_THREADS", "VECLIB_MAXIMUM_THREADS", "OMP_NUM_THREADS"):
    os.environ.setdefault(k, "1")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import numpy as np, pandas as pd

from raincheck.config import DATA, assumptions
from raincheck.portfolio import Slim
from raincheck.risk import STRATEGIES, History, block_losses, capital_needed, customers, day_losses, sell, simulate_dependent, tables, walk_file

ALL = np.arange(1970, 2025)
PARTS = [ALL[i:i + 11] for i in range(0, 55, 11)]
COLS = ["threshold", "test", "rule", "strategy", "portfolio", "policies", "exposure", "premium", "capital", "years", "failures", "profit"]


def insurer(seed, name, cfg, h, tab, f, groups, tests, n):
    """Sells, sizes reserves on `groups` of years (the largest demand counts), and lives through each of `tests`."""
    rng, ratio, block = np.random.default_rng([seed, 1]), cfg["pricing"]["default_capital_ratio"], cfg["capital"]["block_days"]
    for _ in range(2):  # price, measure the risk of the resulting book, price again with that capital
        book = sell(cfg, name, f, tab, h.st.region.to_numpy(), h.true_p, ratio)
        losses = block_losses(book, h, None, block, day_losses(book, h, ALL))
        capital = max(capital_needed(rng, cfg, book, losses[:, np.asarray(g) - 1970], STRATEGIES[name]["dependence"]) for g in groups)
        ratio = capital / max(book.payout.sum(), 1)
    net = book.premium.sum() * (1 - cfg["pricing"]["expense_ratio"])
    for test in tests:
        truth = simulate_dependent(np.random.default_rng([seed, 99]), losses[:, np.asarray(test) - 1970], n)
        yield [len(book), float(book.payout.sum()), float(book.premium.sum()), float(capital), n, int((truth > capital + net).sum()), float(net - truth.mean())]


def work(job):
    threshold, seed, n = job
    cfg, h, now, then = shared
    out = []

    def add(test, rule, who, groups, tests, t, f):
        for name in who:
            for years, r in zip(tests, insurer(seed, name, cfg, h, t, f, groups, tests, n)):
                out.append([threshold, test if isinstance(test, str) else f"{years[0]}-{years[-1]}", rule, name, seed, *r])
    tab, usable = now
    f = customers(np.random.default_rng([seed, 77]), cfg, 2025, usable, h.st)
    f = f[f.doy < 365]
    for left in PARTS:
        rest = [p for p in PARTS if p is not left]
        add(None, "all storms", ("storms", "limits"), [np.concatenate(rest)], [left], tab, f)
        add(None, "worst period", ("storms", "limits"), rest, [left], tab, f)
        add(None, "since 1995", ("storms", "limits"), [np.setdiff1d(np.arange(1995, 2025), left)], [left], tab, f)
    # Money, and survival in years that the reserves have already seen.
    for rule, groups in (("since 1995", [np.arange(1995, 2025)]), ("all storms", [ALL]), ("worst period", PARTS)):
        add("nothing left out", rule, ("storms", "limits"), groups, [ALL], tab, f)
    if threshold == "0.10":
        tab, usable = then
        f = customers(np.random.default_rng([seed, 77]), cfg, 2025, usable, h.st)
        add("known in 1995", "all storms", ("storms", "limits"), [np.arange(1970, 1995)], [np.arange(1995, 2025)], tab, f[f.doy < 365])
    return out


def begin(threshold):
    global shared
    h = History(threshold=assumptions()["thresholds_tenths_mm"][threshold])
    old = pd.read_parquet(walk_file(threshold, 1995))
    assert int(old.trained_through.max()) == 1994
    shared = assumptions(), Slim(h), tables(h, pd.read_parquet(walk_file(threshold, 2025))), tables(h, old)


def table(d):
    """Rates with 95% ranges from resampling portfolios. All parts of a portfolio move together."""
    pick, rows = np.random.default_rng(0), []
    d = pd.concat([d, d[d.test.str.match(r"\d{4}-")].assign(test="all five parts")])
    for key, g in d.groupby(["threshold", "strategy", "rule", "test"], sort=False):
        p = g.groupby("portfolio")[["failures", "years", "policies", "exposure", "premium", "capital", "profit"]].sum().to_numpy(float)
        k = len(g) / len(p)
        i = pick.integers(0, len(p), (2000, len(p)))
        low, high = np.quantile(1 - p[i, 0].sum(1) / p[i, 1].sum(1), [.025, .975])
        m = p.mean(0) / k
        rows.append(dict(zip(("threshold", "strategy", "rule", "test"), key)) | {"survival": round(1 - p[:, 0].sum() / p[:, 1].sum(), 5), "low": round(low, 5), "high": round(high, 5), "simulated_years": int(p[:, 1].sum()),
                    "worst_portfolio": round(1 - (p[:, 0] / p[:, 1]).max(), 5), "policies": round(m[2]), "premium_dollars": round(m[4] / 100), "capital_dollars": round(m[5] / 100), "profit_dollars": round(m[6] / 100),
                    "capital_per_insured": round(p[:, 5].sum() / p[:, 3].sum(), 5)})
    return pd.DataFrame(rows)


if __name__ == "__main__":
    a = [int(x) for x in sys.argv[1:4]] + [200, 50, 20000][len(sys.argv) - 1:]
    t0, rows = time.time(), []
    for threshold in assumptions()["thresholds_tenths_mm"]:
        n = a[0] if threshold == "0.10" else a[1]
        with mp.get_context("spawn").Pool(int(os.environ.get("CORES", 2)), begin, (threshold,)) as pool:
            for r in pool.imap(work, [(threshold, s, a[2]) for s in range(n)]):
                rows += r
        print(f"{threshold} done after {time.time() - t0:.0f} s", flush=True)
    t = table(pd.DataFrame(rows, columns=COLS))
    print(t.to_string(index=False))
    out = {"portfolios": a[0], "years_each": a[2], "parts": [f"{p[0]}-{p[-1]}" for p in PARTS], "assumptions": assumptions()["version"], "rows": t.to_dict("records")}
    if a == [200, 50, 20000]:
        (DATA / "sim/left_out.json").write_text(json.dumps(out, indent=1))
