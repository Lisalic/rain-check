"""Load test of a running quote service. Uses a database it may fill, so start the service in a copy of the project.
python scripts/load-quotes.py [url] [seconds per step]"""
import datetime as dt, http.client, json, random, statistics, sys, threading, time, urllib.parse

URL = urllib.parse.urlparse(sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8300")
SECONDS = float(sys.argv[2]) if len(sys.argv) > 2 else 15
PLACES = [(30.27, -97.74), (40.71, -74.0), (34.05, -118.24), (41.88, -87.63), (25.76, -80.19), (47.61, -122.33), (39.74, -104.99), (33.75, -84.39), (42.36, -71.06), (36.16, -86.78), (33.45, -112.07), (44.98, -93.27)]


def post(con, path, body):
    t = time.perf_counter()
    con.request("POST", path, json.dumps(body), {"Content-Type": "application/json"})
    r = con.getresponse()
    out = json.loads(r.read())
    return r.status, out, (time.perf_counter() - t) * 1000


def caller(seed, until, log):
    rng, con = random.Random(seed), http.client.HTTPConnection(URL.hostname, URL.port, timeout=30)
    while time.time() < until:
        lat, lon = rng.choice(PLACES)
        day = dt.date.today() + dt.timedelta(days=rng.randint(20, 500))
        try:
            code, q, ms = post(con, "/api/quote", {"lat": lat, "lon": lon, "event_date": str(day), "payout_cents": rng.randint(100, 5000) * 100, "threshold": rng.choice(["0.10", "0.25", "0.50"])})
            log.append(("quote", code, ms))
            if code == 200 and rng.random() < 0.2:  # one quote in five is bought
                code, _, ms = post(con, "/api/buy", {"quote_id": q["id"]})
                log.append(("buy", code, ms))
        except Exception as e:
            log.append(("quote", type(e).__name__, 0.0))
            con = http.client.HTTPConnection(URL.hostname, URL.port, timeout=30)


def last_place(con):
    """Fills a station's day up to one last place, then lets ten buyers go for it at once."""
    day = str(dt.date.today() + dt.timedelta(days=530))
    ask = {"lat": 44.98, "lon": -93.27, "event_date": day, "payout_cents": 5000000}

    def quote():
        code, q, _ = post(con, "/api/quote", ask)
        assert code == 200, q
        return q["id"]
    assert post(con, "/api/buy", {"quote_id": quote()})[0] == 200
    ids = [quote() for _ in range(10)]  # asked after the first sale, so that all ten carry today's surcharge
    got, gate = [], threading.Barrier(10)

    def go(i):
        c = http.client.HTTPConnection(URL.hostname, URL.port, timeout=30)
        gate.wait()
        got.append(post(c, "/api/buy", {"quote_id": i})[0])
    t = [threading.Thread(target=go, args=(i,)) for i in ids]
    [x.start() for x in t], [x.join() for x in t]
    return sorted(got)


con = http.client.HTTPConnection(URL.hostname, URL.port, timeout=30)
for i in range(50):  # warm up
    post(con, "/api/quote", {"lat": 40.71, "lon": -74.0, "event_date": str(dt.date.today() + dt.timedelta(days=30 + i)), "payout_cents": 100000})
bad = 0
print("callers  kind   requests  per second  median ms  p95 ms  p99 ms  refused (limits)  errors")
for n in (1, 10, 50):
    log, until = [], time.time() + SECONDS
    t = [threading.Thread(target=caller, args=(1000 * n + i, until, log)) for i in range(n)]
    [x.start() for x in t], [x.join() for x in t]
    for kind in ("quote", "buy"):
        rows = [r for r in log if r[0] == kind]
        ms = sorted(r[2] for r in rows if isinstance(r[1], int))
        refused = sum(r[1] in (409, 422) for r in rows)
        errors = sum(r[1] not in (200, 409, 422) for r in rows)
        bad += errors
        q = lambda p: ms[min(int(p * len(ms)), len(ms) - 1)]
        print(f"{n:7}  {kind:5}  {len(rows):8}  {len(rows) / SECONDS:10.1f}  {statistics.median(ms):9.1f}  {q(.95):6.1f}  {q(.99):6.1f}  {refused:16}  {errors:6}")
got = last_place(http.client.HTTPConnection(URL.hostname, URL.port, timeout=30))
print("ten buyers for the last place:", got)
sys.exit(bool(bad) or got != [200] + [409] * 9)
