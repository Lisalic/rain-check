"""One simulated insurer. Lives in the package so that Spark workers can import it."""
import copy
import numpy as np, pandas as pd, yaml

from .config import ROOT
from .risk import STRATEGIES, block_losses, capital_needed, customers, day_losses, sell, simulate_dependent, simulate_worst_day, tables

COLS = ["portfolio", "strategy", "policies", "exposure", "premium", "capital", "years", "failures", "failures_old_storms", "failures_equal_capital", "mean_profit", "worst_day_median", "worst_day_995"]


class Slim:
    """The parts of History that workers need, small enough to broadcast."""
    def __init__(self, h):
        self.st, self.filled, self.start, self.true_p = h.st[["station", "lat", "lon", "region"]], h.filled, h.start, h.true_p


def variant(cfg, book="today", buyers="base", limits_scale=1):
    """The assumptions with one book and one kind of customers from config/books.yaml put in."""
    plan, cfg = yaml.safe_load((ROOT / "config/books.yaml").read_text()), copy.deepcopy(cfg)
    cfg["customers"] |= plan["books"][book] | plan["customers"][buyers]
    for k in ("station_day", "region_day", "total_day"):
        cfg["limits"][k] *= limits_scale
    return cfg


def portfolio(seed, n_years, h, walk, cfg):
    """Every insurer meets the same requests and the same simulated years, so differences come from the rules."""
    tab, usable = tables(h, walk)
    region, block = h.st.region.to_numpy(), cfg["capital"]["block_days"]
    f = customers(np.random.default_rng([seed, 77]), cfg, 2025, usable, h.st)
    f = f[f.doy < 365]
    out = []
    for name, s in STRATEGIES.items():
        rng = np.random.default_rng([seed, 1])
        ratio = cfg["pricing"]["default_capital_ratio"]
        for _ in range(2):  # price, measure the risk of the resulting book, price again with that capital
            book = sell(cfg, name, f, tab, region, h.true_p, ratio)
            days = day_losses(book, h, range(1970, 2025))
            capital = capital_needed(rng, cfg, book, block_losses(book, h, None, block, days[:, cfg["capital"]["storms_since"] - 1970:]), s["dependence"])
            ratio = capital / max(book.payout.sum(), 1)
        # These are the storms that also sized the reserves. The fair test, on years left out, is scripts/left-out-years.py.
        truth = simulate_dependent(np.random.default_rng([seed, 99]), block_losses(book, h, None, block, days), n_years)
        old = simulate_dependent(np.random.default_rng([seed, 98]), block_losses(book, h, None, block, days[:, :25]), n_years)
        worst = simulate_worst_day(np.random.default_rng([seed, 99]), block_losses(book, h, None, block, days, np.maximum), n_years)
        net = book.premium.sum() * (1 - cfg["pricing"]["expense_ratio"])
        out.append([seed, name, len(book), float(book.payout.sum()), float(book.premium.sum()), float(capital), n_years, int((truth > capital + net).sum()), int((old > capital + net).sum()),
                    (truth, net), float(net - truth.mean()), float(np.median(worst)), float(np.quantile(worst, 0.995))])
    half = next(r[5] for r in out if r[1] == "storms") / 2
    for r in out:
        truth, net = r[9]
        r[9] = int((truth > half + net).sum())
    return [tuple(r) for r in out]


def summarize(d: pd.DataFrame) -> dict:
    """Rates and dollars per insurer, with 95% ranges from resampling portfolios, and limits compared with no limits."""
    ids = np.sort(d.portfolio.unique())
    pick = np.random.default_rng(0).integers(0, len(ids), (2000, len(ids)))
    by = {s: g.set_index("portfolio").loc[ids] for s, g in d.groupby("strategy")}

    def ratio(g, top, bottom, i=None):
        a, b = g[top].to_numpy(dtype=float), g[bottom].to_numpy(dtype=float)
        return a.sum() / b.sum() if i is None else a[i].sum(1) / b[i].sum(1)
    span = lambda x: [round(float(v), 5) for v in np.quantile(x, [0.025, 0.975])]
    out = {}
    for s, g in by.items():
        r = {"label": STRATEGIES[s]["label"], "mean_policies": round(g.policies.mean()), "worst_portfolio_failure_rate": round(float((g.failures / g.years).max()), 5)}
        for key, col in (("survival_rate", "failures"), ("survival_old_storms", "failures_old_storms"), ("survival_equal_capital", "failures_equal_capital")):
            r[key], r[key + "_range"] = round(1 - ratio(g, col, "years"), 5), span(1 - ratio(g, col, "years", pick))
        for key, a, b in (("capital_per_premium", "capital", "premium"), ("profit_per_capital", "mean_profit", "capital")):
            r[key], r[key + "_range"] = round(ratio(g, a, b), 5), span(ratio(g, a, b, pick))
        r |= {f"mean_{k}_dollars": round(g[c].mean() / 100) for k, c in (("capital", "capital"), ("premium", "premium"), ("profit", "mean_profit"), ("exposure", "exposure"), ("worst_day_median", "worst_day_median"), ("worst_day_995", "worst_day_995"))}
        out[s] = r
    a, b = by["limits"], by["storms"]
    saving = 1 - ratio(a, "capital", "premium") / ratio(b, "capital", "premium")
    saving_range = span(1 - ratio(a, "capital", "premium", pick) / ratio(b, "capital", "premium", pick))
    lost = out["storms"]["survival_rate"] - out["limits"]["survival_rate"]
    return {"strategies": out, "limits_against_storms": {"capital_per_premium_saving": round(saving, 5), "range": saving_range, "survival_lost": round(lost, 5),
            "premium_given_up": round(1 - a.premium.sum() / b.premium.sum(), 5), "profit_given_up": round(1 - a.mean_profit.sum() / b.mean_profit.sum(), 5),
            "limits_help": bool(saving >= 0.10 and saving_range[0] > 0 and lost <= 0.001)}}
