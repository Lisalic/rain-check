"""python -m raincheck.jobs settle [today] | export"""
import datetime as dt, json, sys
import pandas as pd

from .book import connect, settle
from .config import DATA


def export(db):
    """Copies the policy tables to Parquet, where dbt reads them."""
    out = DATA / "lake/app"
    out.mkdir(parents=True, exist_ok=True)
    for t in ("policies", "settlements", "ledger"):
        d = pd.read_sql(f"SELECT * FROM {t}", db)
        for c in d.columns:
            if c.endswith("_cents") or c in ("cents", "rain_tenths", "threshold_tenths", "demo"):
                d[c] = d[c].astype("Int64")
            elif c != "p":
                d[c] = d[c].astype("string")
        d.to_parquet(out / f"{t}.tmp", index=False)
        (out / f"{t}.tmp").replace(out / f"{t}.parquet")


if __name__ == "__main__":
    db = connect()
    if sys.argv[1] == "settle":
        print(json.dumps(settle(db, dt.date.fromisoformat(sys.argv[2]) if len(sys.argv) > 2 else dt.date.today())))
    export(db)
