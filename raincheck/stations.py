"""Settlement stations: airport-type stations in the contiguous US with enough recent, complete data."""
import duckdb
import pandas as pd

# NOAA's nine climate regions.
REGIONS = {
    "Northeast": "CT DE ME MD MA NH NJ NY PA RI VT DC", "Southeast": "AL FL GA NC SC VA", "Central": "IL IN KY MO OH TN WV",
    "South": "AR KS LA MS OK TX", "Upper Midwest": "IA MI MN WI", "Northern Rockies": "MT NE ND SD WY", "Southwest": "AZ CO NM UT",
    "Northwest": "ID OR WA", "West": "CA NV"}
STATE_REGION = {s: r for r, ss in REGIONS.items() for s in ss.split()}


def read_metadata(path="data/raw/ghcnd-stations.txt") -> pd.DataFrame:
    df = pd.read_fwf(path, colspecs=[(0, 11), (12, 20), (21, 30), (31, 37), (38, 40), (41, 71)],
                     names=["station", "lat", "lon", "elev", "state", "name"], dtype={"state": str})
    df = df[df.station.str.startswith("US")].copy()
    df["region"] = df.state.map(STATE_REGION)
    df.loc[df.elev < -900, "elev"] = 0.0
    return df


def build(lake="data/lake", raw="data/raw", out="data/lake/stations.parquet") -> pd.DataFrame:
    meta = read_metadata(f"{raw}/ghcnd-stations.txt")
    sy = duckdb.sql(f"""SELECT station, min(year)::INT first_year, max(year)::INT last_year, count(*) FILTER (days>=330)::INT full_years,
        sum(morning_days)/greatest(sum(days_with_obs_time),1) AS morning_share
        FROM '{lake}/station_year/*/*.parquet' WHERE station LIKE 'USW%' GROUP BY 1""").df()
    df = meta.merge(sy, on="station")
    # A few airport ids still read their gauge in the morning. Their "May 14" is mostly May 13, so they cannot settle a policy.
    df = df[df.region.notna() & (df.full_years >= 10) & ~(df.morning_share > 0.1)].reset_index(drop=True)
    df.to_parquet(out, index=False)
    return df


def usable(station_year: pd.DataFrame, year: int, window=15, need=10) -> pd.Series:
    """Stations an insurer could have used at the start of `year`: judged only on earlier years, so no survivorship bias."""
    past = station_year[(station_year.year < year) & (station_year.year >= year - window)]
    full = past[past.days >= 330]
    n = full.groupby("station").size()
    active = set(full[full.year == year - 1].station)
    return pd.Series([s for s in n[n >= need].index if s in active], name="station")


if __name__ == "__main__":
    d = build()
    print(len(d), "settlement stations;", int((d.last_year >= 2025).sum()), "still reporting in 2025")
    print("share reporting in the morning (should be near 0):", round(float(d.morning_share.mean()), 4))
