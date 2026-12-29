"""Many simulated insurers, each with its own invented customers, tested against many simulated years.

Spark splits the portfolios over cores or machines. The real rain history is broadcast once to every worker.
The same function runs in a plain loop with --engine single, so the two can be compared fairly.

spark-submit spark/simulate.py --portfolios 200 --years 20000 [--threshold 0.10] [--engine spark|single] [--out data/sim/survival.json]
spark-submit spark/simulate.py --plan     every run in config/books.yaml into data/sim/books.json; finished runs are skipped
"""
import argparse, json, os, sys, time
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
import pandas as pd
import yaml
from raincheck.config import DATA, ROOT, assumptions
from raincheck.portfolio import COLS, Slim, portfolio, summarize, variant
from raincheck.risk import STRATEGIES, History, walk_file


def simulate(engine, portfolios, years, threshold, cfg, h):
    walk = pd.read_parquet(walk_file(threshold, 2025))
    t0 = time.time()
    if engine == "single":
        rows = [r for s in range(portfolios) for r in portfolio(s, years, h, walk, cfg)]
    else:
        from pyspark.sql import SparkSession
        sc = SparkSession.builder.appName("raincheck-simulate").getOrCreate().sparkContext
        shared = sc.broadcast((h, walk, cfg))
        t0 = time.time()

        def work(it):
            hh, ww, cc = shared.value
            for s in it:
                yield from portfolio(s, years, hh, ww, cc)
        rows = sc.parallelize(range(portfolios), min(portfolios, sc.defaultParallelism * 4)).mapPartitions(work).collect()
        shared.destroy()
    return pd.DataFrame(rows, columns=COLS), time.time() - t0


def result(d, secs, engine, portfolios, years, threshold):
    return {"engine": engine, "cores": int(os.environ.get("CORES", 2)) if engine == "spark" else 1, "threshold": threshold, "portfolios": portfolios, "years_each": years,
            "simulated_years": portfolios * years * len(STRATEGIES), "seconds": round(secs, 1), **summarize(d)}


def save(path, value):
    with open(f"{path}.part", "w") as f:
        json.dump(value, f, indent=1)
    os.replace(f"{path}.part", path)


def main():
    a = argparse.ArgumentParser()
    a.add_argument("--portfolios", type=int, default=100)
    a.add_argument("--years", type=int, default=10000)
    a.add_argument("--threshold", default="0.10")
    a.add_argument("--engine", default="spark")
    a.add_argument("--out")
    a.add_argument("--plan", action="store_true")
    a.add_argument("--runs", type=int, default=99, help="with --plan: stop after this many new runs")
    a = a.parse_args()
    cfg, loaded = assumptions(), {}

    def rain(t):
        if t not in loaded:
            loaded.clear()
            loaded[t] = Slim(History(threshold=cfg["thresholds_tenths_mm"][t]))
        return loaded[t]
    if a.plan:
        out = DATA / "sim/books.json"
        done = json.loads(out.read_text()) if out.exists() else []
        for book, buyers, t, scale, n in yaml.safe_load((ROOT / "config/books.yaml").read_text())["runs"]:
            key = {"book": book, "customers": buyers, "limits_scale": scale}
            if any(all(r[k] == v for k, v in key.items()) and r["threshold"] == t for r in done):
                continue
            if a.runs == 0:
                print("MORE")
                return
            a.runs -= 1
            d, secs = simulate(a.engine, n, a.years, t, variant(cfg, book, buyers, scale), rain(t))
            done.append(key | result(d, secs, a.engine, n, a.years, t))
            print(json.dumps(done[-1]), flush=True)
            save(out, done)
        print("PLAN COMPLETE")
        return
    d, secs = simulate(a.engine, a.portfolios, a.years, a.threshold, cfg, rain(a.threshold))
    res = result(d, secs, a.engine, a.portfolios, a.years, a.threshold)
    print(json.dumps(res, indent=1))
    if a.out:
        save(a.out, res)
        # Capital per dollar insured under the storm-aware strategy: this is what live quotes charge for.
        g = d[d.strategy == "limits"]
        f = DATA / "sim/capital_ratio.json"
        ratios = json.loads(f.read_text()) if f.exists() else {}
        ratios[a.threshold] = round(float((g.capital / g.exposure).mean()), 5)
        if a.threshold == "0.10":
            ratios["all"] = ratios["0.10"]
        save(f, ratios)


if __name__ == "__main__":
    main()
