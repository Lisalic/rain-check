"""Station-day features from the Parquet lake.

outputs (all under data/lake/):
  station_year/      completeness, wet days and observation hour for every US station and year
  settlement_daily/  daily rain at airport-type stations (ids USW...), whose day runs midnight to midnight
  model_bins/        wet-day counts per settlement station, year and day-of-year bin, the input of the R models
"""
import json, time
from pyspark.sql import SparkSession, functions as F

# 0.10 inch is 2.54 mm, but NOAA stores tenths of a millimetre, so a day of exactly 0.10 inch is stored as 25.
# Comparing with 25.4 would silently drop those days.
THRESHOLDS = {"wet10": 25, "wet25": 63, "wet50": 127}
BIN_DAYS = 5

import argparse
ap = argparse.ArgumentParser()
ap.add_argument("--lake", default="data/lake")
ap.add_argument("--years", default="1970-2026")  # only these partitions are replaced, so the daily job touches one year
a = ap.parse_args()
lo, hi = (a.years.split("-") * 2)[:2]
lake = a.lake
spark = (SparkSession.builder.appName("raincheck-features").config("spark.sql.session.timeZone", "UTC")
         .config("spark.sql.sources.partitionOverwriteMode", "dynamic").getOrCreate())
t0 = time.time()


def save(df, name, files=1):
    df.repartition(files * (int(hi) - int(lo) + 1) if lo != hi else files, "year").sortWithinPartitions("year", "station") \
        .write.mode("overwrite").partitionBy("year").parquet(f"{lake}/{name}")


d = spark.read.parquet(f"{lake}/prcp").filter(F.col("year").between(int(lo), int(hi)))
morning = F.col("obs_time").between(400, 1200).cast("int")
wet = {k: (F.col("prcp_tenths_mm") >= v).cast("int") for k, v in THRESHOLDS.items()}
save(d.groupBy("station", "year").agg(
    F.count("*").alias("days"), F.sum(wet["wet10"]).alias("wet_days"), F.max("prcp_tenths_mm").alias("max_tenths_mm"),
    F.sum(morning).alias("morning_days"), F.count("obs_time").alias("days_with_obs_time")), "station_year")
s = d.filter(F.col("station").startswith("USW")).select("station", "date", "prcp_tenths_mm", "obs_time", "year")
save(s, "settlement_daily")
s = spark.read.parquet(f"{lake}/settlement_daily").filter(F.col("year").between(int(lo), int(hi)))
save(s.withColumn("bin", F.least(F.floor((F.dayofyear("date") - 1) / BIN_DAYS), F.lit(72)).cast("int"))
     .groupBy("station", "year", "bin").agg(F.count("*").alias("n"), *[F.sum(c).alias(k) for k, c in wet.items()]), "model_bins")
print(json.dumps({"years": a.years, "station_years": spark.read.parquet(f"{lake}/station_year").count(), "settlement_rows": s.count(),
                  "bins": spark.read.parquet(f"{lake}/model_bins").count(), "seconds": round(time.time() - t0, 1)}))
