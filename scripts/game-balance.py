"""Tests the balance of the pricing game with simulated players. See docs/decisions/012-pricing-game.md.
python scripts/game-balance.py [first seed for tuning] [first seed for judging] [key=value of the rules ...]"""
import itertools, sys, time
import numpy as np

sys.path.insert(0, ".")
from raincheck.game import CALLS, DEALS, RULES, WEEK, deal

tune0, judge0 = (int(x) for x in (sys.argv[1:3] or [1_000_000, 2_000_000]))
rules = RULES | {k: float(v) for k, v in (a.split("=") for a in sys.argv[3:])}
print("rules", rules)


def table(first, n):
    keys = ("premium", "low", "high", "day", "threshold", "months")
    rows = [[[c[k] for k in keys] + [c["hidden"][k] for k in ("least", "model", "record")] + [c["hidden"]["wet"]] for c in deal(s, rules)] for s in range(first, first + n)]
    assert all(len(d) == DEALS for d in rows)
    a = {k: np.array([[c[i] for c in d] for d in rows]) for i, k in enumerate(keys + ("least", "model", "record", "wet"))}
    a["threshold"] = a["threshold"].astype(float)
    month = np.searchsorted([31, 59, 90, 120, 151, 181, 212, 243, 273, 304, 334], a["day"] + 3, side="right")
    a["chart"], a["summer"] = np.take_along_axis(a["months"], month[..., None], 2)[..., 0], (month >= 4) & (month <= 8)
    return a


def play(a, offers, wet=None):
    """Profit of the player and of the model in every deal, for two offers a customer (0: none). The same rules as raincheck.game.settle."""
    first, second = (np.floor(np.maximum(x, 0) / 100) * 100 for x in offers)
    wet = a["wet"] if wet is None else wet
    paid = np.where(first >= a["least"], first, np.where(second >= a["least"], second, 0))
    you, model = paid > 0, a["model"] >= a["least"]
    years, n = wet.shape[2], wet.sum(2)
    gain = lambda who, paid: np.where(who, a["premium"] * years - paid * n / WEEK, 0)
    return gain(you, paid).sum(1), gain(model, a["model"]).sum(1), you.sum(1)


win = lambda y, m, n: (y > m) & (y > 0) & (n >= rules["quota"])
beats = lambda y, m, n: float(win(y, m, n).mean())
SCALE = np.array([1, 0.64, 0.36])


def reading(a, error=0.15, calls=CALLS, seed=5):
    """What a clerk believes about the chance of rain."""
    r = np.random.default_rng(seed)
    p = a["chart"] * SCALE[np.searchsorted([0.1, 0.25, 0.5], a["threshold"])] * np.exp(r.normal(0, error, a["chart"].shape))
    return np.maximum(np.where(a["premium"].argsort(1).argsort(1) >= DEALS - calls, a["record"], p), 0.01)


def clerk(a, k, **how):
    """Offers at one place in the range, then a higher one, but never more than a share of the fair payout."""
    fair = a["premium"] / reading(a, **how)
    at = lambda f: a["low"] * (a["high"] / a["low"]) ** f
    return [np.where(a["low"] <= k[2] * fair, np.minimum(at(f), k[2] * fair), 0) for f in k[:2]]


def thinker(a, k, calls):
    """Weighs profit against the chance of a yes for every pair of offers. k: what one more signature is worth, as a share of the premium."""
    fair, best, pick = a["premium"] / reading(a, calls=calls), np.zeros(a["low"].shape), [np.zeros(a["low"].shape)] * 2
    for i, f in enumerate(np.linspace(0, 1, 11)):
        for g in np.linspace(0, 1, 11)[i:]:
            x, y = (a["low"] * (a["high"] / a["low"]) ** v for v in (f, g))
            worth = f * (1 - x / fair + k[0]) + (g - f) * (1 - y / fair + k[0])
            better = worth > best
            best, pick = np.where(better, worth, best), [np.where(better, x, pick[0]), np.where(better, y, pick[1])]
    return pick


mult, place, margins = np.geomspace(1.5, 40, 30), np.linspace(0, 1, 9), np.linspace(0.7, 1.2, 11)
pairs = [(x, y) for x in place for y in place if y >= x]
at = lambda a, f: a["low"] * (a["high"] / a["low"]) ** f
cheap = lambda a, f, k: np.where(at(a, f) <= k * a["premium"], at(a, f), 0)
TRICKS = {
    "passer": (lambda a, k: [a["premium"] * 0] * 2, [(0,)]),
    "one rule": (lambda a, k: [a["premium"] * k[0], a["premium"] * k[1]], [(x, y) for x in mult[::2] for y in mult[::2] if y >= x]),
    "range follower": (lambda a, k: [at(a, k[0]), at(a, k[1])], pairs),
    "both": (lambda a, k: [np.where(a["low"] > a["premium"] * k[2], 0, np.minimum(at(a, f), a["premium"] * k[2])) for f in k[:2]], [(*p, m) for p in pairs for m in mult[::2]]),
    "range, only if cheap": (lambda a, k: [cheap(a, k[0], k[2]), cheap(a, k[1], k[2])], [(*p, m) for p in pairs for m in mult[::2]]),
    "range, only if dear": (lambda a, k: [np.where(at(a, f) > k[2] * a["premium"], at(a, f), 0) for f in k[:2]], [(*p, m) for p in pairs for m in mult[::2]]),
    "season rule": (lambda a, k: [cheap(a, f, np.where(a["summer"], k[1], k[2])) for f in (k[0] / 2, k[0])], list(itertools.product((0.25, 0.5, 0.75, 1), mult[::3], mult[::3]))),
}
steps = [(*p, m) for p in pairs for m in margins]
PLAYERS = {
    "careful clerk": lambda a, k: clerk(a, k),
    "clerk without calls": lambda a, k: clerk(a, k, calls=0),
    "sloppy clerk (30% error)": lambda a, k: clerk(a, k, error=0.30),
    "expert, fixed steps": lambda a, k: clerk(a, k, calls=DEALS),
    "careful, best odds": lambda a, k: thinker(a, k, CALLS),
    "expert": lambda a, k: thinker(a, k, DEALS),
}
t = time.time()
tune, judge = table(tune0, 2000), table(judge0, 4000)
print(f"dealt in {time.time() - t:.0f} s. Customers the model does not get: {(judge['model'] < judge['least']).mean():.0%}")
print(f"{'player':26}{'setting':>18}{'beats model':>13}{'profit':>10}{'model':>10}{'customers':>11}")
best, result = None, {}
for name, (f, grid) in {**TRICKS, **{k: (v, steps if "clerk" in k or "fixed" in k else [(x,) for x in np.linspace(0, 0.6, 7)]) for k, v in PLAYERS.items()}}.items():
    k = max(grid, key=lambda k: beats(*play(tune, f(tune, k))))
    y, m, n = play(judge, f(judge, k))
    result[name] = (f, k, y, beats(y, m, n), y.mean(), m.mean())
    print(f"{name:26}{' '.join(f'{v:.2f}' for v in k):>18}{beats(y, m, n):13.1%}{y.mean():10,.0f}{m.mean():10,.0f}{n.mean():11.1f}")
    if name in TRICKS and (best is None or result[name][3] > result[best][3]):
        best = name
c, b = result["careful clerk"], result[best]
over = float((c[2] > b[2]).mean())
one = judge["wet"][:, :, :1]
over1 = float((play(judge, c[0](judge, c[1]), one)[0] > play(judge, b[0](judge, b[1]), one)[0]).mean())
marks = [(f"1 best trick ({best}) beats the model in at most 25%, and earns less: {b[3]:.1%}, {b[4]:,.0f} against {b[5]:,.0f}", b[3] <= 0.25 and b[4] < b[5]),
         (f"2 careful clerk 45 to 65%: {c[3]:.1%}", 0.45 <= c[3] <= 0.65), (f"3 expert at least 65%: {result['expert'][3]:.1%}", result["expert"][3] >= 0.65),
         (f"4 clerk above best trick on the same deals, at least 75%: {over:.1%}", over >= 0.75), (f"5 ten years separate them better than one: {over:.1%} against {over1:.1%}", over > over1)]
for text, ok in marks:
    print("PASS" if ok else "MISS", text)
