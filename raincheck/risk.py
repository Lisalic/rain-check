"""Customers, storms and capital. One storm can trigger hundreds of policies, so losses are resampled from whole blocks
of real days across all stations together. The independent version, kept for comparison, ignores that."""
import duckdb, numpy as np, pandas as pd

from .config import DATA
from .pricing import bin_of, crowding_load, km_between, price

# Invented demand: events happen where people live. Rough metro populations in millions.
METROS = """New York,40.7,-74.0,19.5;Los Angeles,34.05,-118.2,12.9;Chicago,41.9,-87.6,9.3;Dallas,32.8,-96.8,7.9;Houston,29.8,-95.4,7.3;Washington,38.9,-77.0,6.3;Philadelphia,39.95,-75.2,6.2;Atlanta,33.75,-84.4,6.2;Miami,25.8,-80.2,6.1;Phoenix,33.45,-112.1,5.0;Boston,42.4,-71.1,4.9;San Francisco,37.8,-122.4,4.6;Detroit,42.3,-83.0,4.3;Seattle,47.6,-122.3,4.0;Minneapolis,45.0,-93.3,3.7;Tampa,27.95,-82.5,3.3;San Diego,32.7,-117.2,3.3;Denver,39.7,-105.0,3.0;Baltimore,39.3,-76.6,2.8;St Louis,38.6,-90.2,2.8;Orlando,28.5,-81.4,2.8;Charlotte,35.2,-80.8,2.8;San Antonio,29.4,-98.5,2.7;Portland,45.5,-122.7,2.5;Austin,30.3,-97.7,2.4;Kansas City,39.1,-94.6,2.2;Columbus,40.0,-83.0,2.2;Nashville,36.2,-86.8,2.1;New Orleans,30.0,-90.1,1.0;Salt Lake City,40.8,-111.9,1.3"""
CITIES = [m.split(",")[0] for m in METROS.split(";")]
METRO = np.array([[float(x) for x in m.split(",")[1:]] for m in METROS.split(";")])

EPOCH = np.datetime64("1970-01-01")
FILL_KM, FILL_FROM = 150, 20


def walk_file(threshold, year):
    return DATA / ("models/walk" if threshold == "0.10" else f"models/walk_{threshold}") / f"{year}.parquet"


def fill_missing(rain, st):
    """A missing day takes the reading of the nearest station that did report. Leaving it out, or counting an average
    day instead, would hide the storms of the years in which many of today's stations did not exist yet."""
    out = rain.copy()
    lat, lon = st.lat.to_numpy(), st.lon.to_numpy()
    for i in range(len(st)):
        km = km_between(lat[i], lon[i], lat, lon)
        for j in np.argsort(km, kind="stable")[1:FILL_FROM + 1]:
            gaps = out[i] < 0
            if km[j] > FILL_KM or not gaps.any():
                break
            out[i, gaps] = rain[j, gaps]
    return out


class History:
    """Real wet and dry days: rain[station, day] is 1, 0 or -1 for missing, from 1 January 1970."""

    def __init__(self, lake=None, threshold=25):
        lake = lake or DATA / "lake"
        self.st = pd.read_parquet(f"{lake}/stations.parquet").reset_index(drop=True)
        ix = pd.DataFrame({"station": self.st.station, "i": np.arange(len(self.st))})
        con = duckdb.connect()
        con.execute("SET memory_limit='500MB'; SET threads=2")
        con.register("ix", ix)
        d = con.execute(f"SELECT i, (date - DATE '1970-01-01')::INT AS t, (prcp_tenths_mm >= {threshold})::TINYINT AS w FROM '{lake}/settlement_daily/*/*.parquet' JOIN ix USING(station)").fetchnumpy()
        self.rain = np.full((len(self.st), int(d["t"].max()) + 1), -1, dtype=np.int8)
        self.rain[d["i"], d["t"]] = d["w"]
        years = np.arange(1970, 2027)
        self.start = {int(y): int((np.datetime64(f"{y}-01-01") - EPOCH).astype(int)) for y in years}
        self.true_p = self._climate(1970, 2025)
        self.filled = fill_missing(self.rain, self.st)  # for storms only: policies settle on real readings

    def _climate(self, a, b):
        """Hindsight rain frequency per station and 5-day bin over all years. Only the informed customers may see it."""
        lo, hi = self.start[a], min(self.start[b + 1], self.rain.shape[1])
        doy = (np.arange(lo, hi) - np.array([self.start[int(y)] for y in (EPOCH + np.arange(lo, hi)).astype("datetime64[Y]").astype(int) + 1970])) + 1
        b_ = bin_of(doy)
        out = np.empty((len(self.st), 73))
        for k in range(73):
            c = [(k - 1) % 73, k, (k + 1) % 73]
            x = self.rain[:, lo:hi][:, np.isin(b_, c)]
            out[:, k] = ((x == 1).sum(1) + 0.5) / ((x >= 0).sum(1) + 1)
        return out


def customers(rng, cfg, year, usable_idx, st):
    """One year of invented events around large cities, settled at the nearest station that was usable that year."""
    c = cfg["customers"]
    n = rng.poisson(c["per_year"])
    people = METRO[:, 2] * (np.isin(CITIES, c["cities"]) if c.get("cities") else 1)
    m = rng.choice(len(METRO), n, p=people / people.sum())
    lat, lon = METRO[m, 0] + rng.normal(0, 0.35, n), METRO[m, 1] + rng.normal(0, 0.4, n)
    days = pd.date_range(f"{year}-01-01", f"{year}-12-31")
    w = 1 + (c["summer_peak"] - 1) * np.sin(np.pi * np.clip((days.dayofyear.to_numpy() - 80) / 200, 0, 1))
    wk = days.dayofweek.to_numpy() >= 5
    w = w * np.where(wk, c["weekend_share"] / wk.mean(), (1 - c["weekend_share"]) / (1 - wk.mean()))
    doy = rng.choice(len(days), n, p=w / w.sum())
    la, lo = st.lat.to_numpy()[usable_idx], st.lon.to_numpy()[usable_idx]
    km = np.empty(n)
    s = np.empty(n, dtype=int)
    for k in range(0, n, 500):
        d = km_between(lat[k:k + 500, None], lon[k:k + 500, None], la[None], lo[None])
        j = d.argmin(1)
        km[k:k + 500], s[k:k + 500] = d[np.arange(len(j)), j], usable_idx[j]
    pay = np.clip(rng.lognormal(c["payout_log_mean"], c["payout_log_sd"], n).astype(np.int64), cfg["rules"]["min_payout_cents"], cfg["rules"]["max_payout_cents"])
    ok = km <= cfg["rules"]["max_station_km"]
    f = pd.DataFrame({"station": s, "km": km, "doy": doy, "payout": pay, "informed": rng.random(n) < c["informed_share"], "markup": rng.uniform(c["markup_min"], c["markup_max"], n)})[ok]
    return f.sort_values("doy", kind="stable").reset_index(drop=True)


STRATEGIES = {
    "average": {"label": "Historical average, storms ignored", "p": "p_base", "dependence": False, "limits": False},
    "model": {"label": "Rain model, storms ignored", "p": "p", "dependence": False, "limits": False},
    "storms": {"label": "Rain model, storms counted", "p": "p", "dependence": True, "limits": False},
    "limits": {"label": "Rain model, storms counted, limits", "p": "p", "dependence": True, "limits": True},
}


def sell(cfg, strategy, f, tab, st_region, true_p, ratio):
    """Prices every request in order and keeps the ones that both sides accept. `tab` holds p and se by station and bin."""
    s = STRATEGIES[strategy]
    b = bin_of(f.doy.to_numpy() + 1)
    stn, pay = f.station.to_numpy(), f.payout.to_numpy()
    p = tab[s["p"]][stn, b]
    se = tab["se"][stn, b] if s["p"] == "p" else np.zeros(len(f))
    believed = np.where(f.informed, true_p[stn, b], tab["p_base"][stn, b])
    most = pay * believed * np.where(f.informed, 1.0, 1 + f.markup)
    q = price(cfg, pay, p, se, f.km.to_numpy(), ratio)["price"]
    take = q <= most
    if s["limits"]:
        lim, used = cfg["limits"], {}
        reg = st_region[stn]
        for i in np.flatnonzero(take):
            keys = (("station_day", stn[i]), ("region_day", reg[i]), ("total_day", 0))
            load, fits = 0.0, True
            for key, who in keys:
                x, ok = crowding_load(cfg, used.get((f.doy[i], key, who), 0), pay[i], lim[key])
                load, fits = max(load, x), fits and ok
            if fits and load > 0:
                q[i] = price(cfg, pay[i], p[i], se[i], f.km[i], ratio, load)["price"]
                fits = q[i] <= most[i]
            take[i] = fits
            if fits:
                for key, who in keys:
                    used[(f.doy[i], key, who)] = used.get((f.doy[i], key, who), 0) + pay[i]
    out = f[take].copy()
    out["premium"], out["p_used"] = q[take], p[take]
    return out.reset_index(drop=True)


def day_losses(book, hist, years):
    """losses[day of year, past year]: what this book would have paid on each day if the weather had been that year's."""
    out = np.zeros((366, len(years)))
    stn, doy, pay, p = book.station.to_numpy(), book.doy.to_numpy(), book.payout.to_numpy(), book.p_used.to_numpy()
    for j, y in enumerate(years):
        t = np.minimum(hist.start[y] + doy, hist.filled.shape[1] - 1)
        w = hist.filled[stn, t]
        out[:, j] = np.bincount(doy, pay * np.where(w >= 0, w, p), minlength=366)  # no station near enough: expected value
    return out


def block_losses(book, hist, years, block, days=None, how=np.add):
    """The same per block of days. With how=np.maximum it is the worst day of each block."""
    days = day_losses(book, hist, years) if days is None else days
    return how.reduceat(days, np.arange(0, 366, block), axis=0)


def simulate_dependent(rng, losses, n):
    nb, ny = losses.shape
    return losses[np.arange(nb)[None], rng.integers(0, ny, (n, nb))].sum(1)


def simulate_worst_day(rng, worst, n):
    """The worst day of each simulated year. The same generator as for the losses gives the same years."""
    nb, ny = worst.shape
    return worst[np.arange(nb)[None], rng.integers(0, ny, (n, nb))].max(1)


def simulate_independent(rng, book, n):
    """Every policy tosses its own coin. Sums of many coins are normal enough, but small books are drawn one by one."""
    pay, p = book.payout.to_numpy(dtype=float), book.p_used.to_numpy()
    if len(book) < 200:
        return (rng.random((n, len(book))) < p) @ pay
    return rng.normal((pay * p).sum(), np.sqrt((pay**2 * p * (1 - p)).sum()), n)


def capital_needed(rng, cfg, book, losses, dependent, n=20000):
    """Money that must be on hand on 1 January, on top of premiums, to survive all but the worst 0.5% of years."""
    if len(book) == 0:
        return 0.0
    sim = simulate_dependent(rng, losses, n) if dependent else simulate_independent(rng, book, n)
    net = book.premium.sum() * (1 - cfg["pricing"]["expense_ratio"])
    return max(float(np.quantile(sim, cfg["capital"]["confidence"]) - net), 0.02 * net)


def tables(hist, walk):
    """Probability tables of one walk-forward model as arrays over all stations, plus which stations were usable."""
    ix = {s: i for i, s in enumerate(hist.st.station)}
    i, b = walk.station.map(ix).to_numpy(), walk.bin.to_numpy()
    out = {}
    for k in ("p", "se", "p_base"):
        a = np.full((len(ix), 73), np.nan)
        a[i, b] = walk[k]
        out[k] = a
    return out, np.unique(i)
