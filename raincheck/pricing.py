"""The one place where a price is made. Quotes, the historical replay and the portfolio simulations all call `price`.

price = (expected payout + model uncertainty + distance + capital + crowding) / (1 - expense share)
"""
import numpy as np


def price(cfg, payout, p, se, km, capital_ratio, crowding=0.0) -> dict:
    """All arguments may be numbers or arrays. Money is integer cents. The same inputs always give the same price."""
    c = cfg["pricing"]
    payout = np.asarray(payout, dtype=np.int64)
    expected = payout * p
    uncertainty = payout * (c["uncertainty_z"] * np.asarray(se))
    distance = expected * c["distance_load_per_km"] * np.asarray(km)
    capital = payout * c["capital_cost"] * np.asarray(capital_ratio)
    crowd = expected * np.asarray(crowding)
    net = expected + uncertainty + distance + capital + crowd
    total = np.maximum(net / (1 - c["expense_ratio"]), payout * c["min_price_share"])
    total = np.ceil(np.round(total, 6)).astype(np.int64)
    r = lambda x: np.round(x).astype(np.int64)
    parts = {"expected_payout": r(expected), "model_uncertainty": r(uncertainty), "distance": r(distance), "capital": r(capital), "crowding": r(crowd)}
    parts["expenses"] = total - sum(parts.values())
    return {"price": total, "parts": parts}


def crowding_load(cfg, exposure, payout, limit):
    """Extra load for one limit, and whether the policy fits. Nothing up to `crowding_start`, then a straight line."""
    lim = cfg["limits"]
    use = (np.asarray(exposure) + payout) / limit
    load = np.clip((use - lim["crowding_start"]) / (1 - lim["crowding_start"]), 0, 1) * lim["crowding_max_load"]
    return load, use <= 1


def km_between(lat1, lon1, lat2, lon2):
    r = np.pi / 180
    a = np.sin((lat2 - lat1) * r / 2) ** 2 + np.cos(lat1 * r) * np.cos(lat2 * r) * np.sin((lon2 - lon1) * r / 2) ** 2
    return 2 * 6371.0 * np.arcsin(np.sqrt(a))


def bin_of(day_of_year):
    return np.minimum((np.asarray(day_of_year) - 1) // 5, 72)
