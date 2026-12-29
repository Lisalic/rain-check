"""The pricing game. A player and the rain model each work through the same ten customers at their own desk.

A customer pays a fixed premium in each of ten years. The player says how much a rainy day pays, and may raise that once.
The customer takes the first offer that reaches a secret least. The event is on some day of one week, so a year is settled
on the share of wet days in that week. The ten years are 2015 to 2024, with real rain. The model was trained through 2014
and prices with the live formula. A deal follows from its seed, so nothing about a game has to be stored.
How the rules were chosen: docs/decisions/012-pricing-game.md."""
import functools, json, re
import numpy as np

from .config import DATA, ROOT, assumptions
from .pricing import bin_of, price

TH = ("0.10", "0.25", "0.50")
DEALS, MAX_DEALS, YEARS, WEEK, CALLS, TRIES = 10, 12, 10, 7, 3, 2
MONTHS = [0, 31, 59, 90, 120, 151, 181, 212, 243, 273, 304, 334, 365]
SIZE = {"s": 900, "m": 1500, "l": 2500}  # middle premium in dollars a year
STEP, MOST, LAST_SHIFT = 100, 9_999_900, 999_999  # offers are whole hundreds of dollars
REACH = {"0.10": 1.0, "0.25": 0.63, "0.50": 0.35}  # share of the days with 0.10 inch that reach the amount, all stations, 1985 to 2014
FEMALE_FIRST = "Marisol Odette Priya Lupe Gwen Amara Ingrid Beatrix Salma Mei Dolores Clementine Harriet Rosalind Paloma Edith Freya Anika Thandiwe Simone Winifred Constance Pearl Flora Leila Ximena Alma Ines Roxanne Zainab Mabel Tess".split()
MALE_FIRST = "Dev Hank Tobias Rafael Otis Kofi Walter Jasper Bruno Emeka Cyrus Mateo Leroy Gus Ralph Ezra Omar Dmitri Quentin Barnaby Desmond Virgil Arlo Cornelius Ruben".split()
NEUTRAL_FIRST = "Noor Yuki Hiro".split()
FIRST = FEMALE_FIRST + MALE_FIRST + NEUTRAL_FIRST
FEMALE_ROLES = {"Bride", "Grandmother to be", "Queen of the realm", "Duchess of the tea society", "Soprano"}
MALE_ROLES = {"Groom", "Proud father", "Knight"}
LAST = "Vega Okafor Lindqvist Pruitt Nakamura Abernathy Castellanos Boone Whitlock Haddad Ferreira Dunleavy Osei Marchetti Kowalski Tran Beaumont Rosario Finch Halvorsen Iyer Mosley Quigley Santoro Yazzie Bergstrom Cho Delacroix Eastman Fitzgerald Gupta Hollis Ibarra Jankowski Kimura Lovelace McAllister Novak Ortega Pemberton Rasmussen Stokes Thibodeaux Underwood Villanueva Weatherby Xiong Youngblood Zielinski Ashby Crumb Dimmesdale Farquhar Goldfarb Hathaway Jimenez Larkspur Montoya Nwosu Peabody".split()
WORDS = {"FT": "Fort", "ST": "St.", "MT": "Mt.", "LK": "Lake", "SPGS": "Springs", "SPG": "Spring", "RVR": "River", "CTY": "City", "STN": "Station", "IS": "Island", "GRD": "Grand", "PT": "Point", "HTS": "Heights", "VLY": "Valley", "BCH": "Beach", "MTN": "Mountain", "N": "North", "S": "South", "E": "East", "W": "West", "NW": "Northwest", "INT": "International", "UNIV": "University", "NTHRN": "Northern", "ESTRN": "Eastern", "STHRN": "Southern", "CNTRL": "Central", "SW": "Southwest", "SE": "Southeast", "NE": "Northeast", "NATL": "National", "PENINSUL": "Peninsula", "CTR": "Center", "CANYONLAND": "Canyonlands"}
DROP = {"AP", "INTL", "MUNI", "RGNL", "FLD", "ARPT", "MEM", "CO", "AWOS", "ASOS", "EXEC", "METRO", "WSO", "WFO", "WSFO", "WSCMO", "WB", "FAA", "NWS", "PK", "DWTN", "F", "C", "A", "TX", "IND", "AIR", "ATDD", "MBS", "INDUST", "FCWOS", "LCD", "NP", "RCH", "MUNICPAL", "INTNL", "SVC", "MUN", "RS", "I"}
CAMPS = re.compile(r"\b(AFB|AAF|NAS|MCAF|MCAS|NAF|ANGB|NAAS|NALF|AFS|NOLF|USMC|ARB|CGAS|TRUMP)\b")


def town(name):
    """GREYBULL S BIG HORN CO AP becomes Greybull South Big Horn. BRONTE 11 NNE becomes Bronte."""
    if name.startswith("INTL FALLS"):
        return "International Falls"
    name = re.sub(r"\s*\(.*\)", "", name).replace("NE PHILA", "NORTHEAST PHILADELPHIA").replace("PHILA ", "PHILADELPHIA ").replace("DAL-FTW", "DALLAS-FORT WORTH").replace(" CY ", " CITY ").replace(" CNTRL NE", "").replace("NY CITY", "NEW YORK").replace("JFK", "NEW YORK JFK").replace("LAGUARDIA", "NEW YORK LAGUARDIA")
    name = re.sub(r"\s+\d+\s*[NSEW]{1,3}$", "", name.replace("-", " - "))
    out = " ".join(WORDS.get(w, w.title()) for w in name.split() if w not in DROP).strip(" -").replace(" - ", "-") or name.title()
    out = re.sub(r" State$", "", out)
    out = re.sub(r"\bMc([a-z])", lambda m: "Mc" + m[1].upper(), out)
    return out.replace("Jfk", "JFK").replace("Laguardia", "LaGuardia").replace("Ohare", "O'Hare").replace("/Usc", "/USC").replace(" Of ", " of ").replace(" Or ", " or ")


class Missing(Exception):
    pass


@functools.lru_cache(1)
def pool():
    f = DATA / "sim/game.npz"
    if not f.exists():
        raise Missing("The game has no contracts yet. Run python scripts/build-game.py once.")
    z = np.load(f)
    g = {k: z[k] for k in z.files}
    g["town"] = [town(n) for n in g["name"]]
    g["ok"] = np.array([not CAMPS.search(n) for n in g["name"]])
    week = np.lib.stride_tricks.sliding_window_view
    g["days"] = g["ok"][:, None] & week((g["level"] >= 0).all(1), WEEK, 1).all(2)  # first days of weeks measured in all ten years
    g["near"], g["p"] = week(g["near"], WEEK, 2).mean(3), week(g["p"][:, :, bin_of(np.arange(1, 366))], WEEK, 2).mean(3)  # averages of the week
    cfg = assumptions()
    ratio = json.loads((DATA / "sim/capital_ratio.json").read_text())
    unit = 10**7  # price of ten million cents of cover, so rounding does not matter
    g["rate"] = np.stack([price(cfg, unit, g["p"][t], week(g["se"][t][:, bin_of(np.arange(1, 366))], WEEK, 1).mean(2), 0.0, ratio[TH[t]])["price"] / unit for t in range(3)])
    events = []
    for line in (ROOT / "config/game_events.txt").read_text().splitlines():
        if line.strip() and not line.startswith("#"):
            what, who, scene, months, where, size, says = (x.strip() for x in line.split("|"))
            a, z2 = map(int, months.split("-"))
            at = g["ok"] if where == "*" else g["ok"] & np.isin(g["state"], where.split(","))
            events.append({"what": what, "who": who, "scene": scene, "from": MONTHS[a - 1], "to": MONTHS[z2], "at": np.flatnonzero(at), "size": size, "says": says})
    g["events"] = events
    return g


def nice(x):
    """Rounds money to two leading digits, as people do."""
    k = 10 ** max(np.floor(np.log10(max(x, 1))) - 1, 0)
    return int(max(round(x / k) * k, STEP))


RULES = {"greed": 0.95, "spread": 0.7, "wide": 2.8, "dry": 0.02, "wet": 0.5, "quota": 4}


def deal(seed: int, rules=RULES, count: int = DEALS):
    """Contracts with their hidden sides. The same seed and count always give the same deal."""
    g, r = pool(), np.random.default_rng([412, int(seed)])
    order, states, out = r.permutation(len(g["events"])), set(), []
    # Every deal mixes dry, middling and wet: one target chance of rain for each contract
    spread = np.array([np.sqrt(rules["dry"] * rules["wet"])]) if count == 1 else np.geomspace(rules["dry"], rules["wet"], count)
    targets = r.permutation(spread * np.exp(r.normal(0, 0.12, count)))
    for e in (g["events"][i] for i in order):
        if len(out) == count:
            break
        want, best = targets[len(out)], None
        for _ in range(60):
            s, d, t = int(r.choice(e["at"])), int(r.integers(e["from"], min(e["to"], 365 - WEEK + 1))), int(r.choice(3, p=[0.45, 0.33, 0.22]))
            if not g["days"][s, d] or g["state"][s] in states:
                continue
            miss = abs(np.log(g["near"][t, s, d] + 1e-3) - np.log(want))
            if best is None or miss < best[0]:
                best = (miss, s, d, t)
            if miss < 0.15:
                break
        if best is None or best[0] > 0.6:  # this event cannot fill the slot, take the next one
            continue
        _, s, d, t = best
        states.add(g["state"][s])
        premium = nice(SIZE[e["size"]] * np.exp(r.normal(0, 0.3)))
        model = int(premium / g["rate"][t, s, d] // STEP * STEP)
        # The least they take. They judge the weather themselves, and often badly: some want far too much, some too little.
        fair = premium / max(float(g["near"][t, s, d]), 0.01)
        least = nice(fair * rules["greed"] * np.exp(r.normal(0, rules["spread"])))
        where = r.random()  # where the secret least sits inside the range they admit to
        low, high = nice(least / rules["wide"] ** where), nice(least * rules["wide"] ** (1 - where))
        least = min(max(least, low), high)
        days = (g["level"][s, :, d:d + WEEK] > t).astype(int)  # the week in each year, 1 for a wet day
        first_pool = FEMALE_FIRST if e["who"] in FEMALE_ROLES else MALE_FIRST if e["who"] in MALE_ROLES else FIRST
        out.append({"event": e["what"], "who": e["who"], "scene": e["scene"], "says": e["says"], "customer": f"{r.choice(first_pool)} {r.choice(LAST)}",
                    "station": g["town"][s], "state": str(g["state"][s]), "lat": round(float(g["lat"][s]), 3), "lon": round(float(g["lon"][s]), 3),
                    "day": d, "threshold": TH[t], "premium": premium, "low": low, "high": high, "months": [round(float(x), 3) for x in g["monthly"][s]],
                    "hidden": {"least": least, "model": model, "wet": days.sum(1).tolist(), "days": days.tolist(), "chance": float(g["p"][t, s, d]), "record": float(g["near"][t, s, d])}})
    return out


def settle(c, offers):
    """What the player's offers lead to: up to two, the second higher. An empty list sends the customer away.

    The customer takes the first offer that reaches their secret least. The model deals with the same customer at its own desk."""
    h = c["hidden"]
    profit = lambda paid: round(c["premium"] * YEARS - paid * sum(h["wet"]) / WEEK) if paid else 0
    signed = next((x for x in offers[:TRIES] if x >= h["least"]), 0)
    model = h["model"] if h["model"] >= h["least"] else 0
    return {"signed": signed, "you": profit(signed), "model_signed": model, "model": profit(model)}


def shown(c):
    """What the player may see before the contract is closed."""
    return {k: v for k, v in c.items() if k != "hidden"}


def answer(c, offers, away=False):
    """The customer's reply. The hidden side comes out only when the contract is closed."""
    r = settle(c, offers)
    if not r["signed"] and not away and len(offers) < TRIES:
        return {"closed": False}
    h = c["hidden"]
    return {"closed": True, **r, "least": h["least"], "offer": h["model"], "wet": h["wet"], "days": h["days"], "record": round(h["record"] * WEEK * YEARS, 1)}
