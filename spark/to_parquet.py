"""Raw GHCN-Daily rows -> partitioned Parquet, one partition per year. Overwrites only the years it is given, so reruns are safe.

Rules applied here (see docs/data-quality.md):
  - rainfall arrives in tenths of a millimetre and stays an integer in that unit
  - rows that failed any NOAA quality check are dropped, and counted
  - trace amounts (mflag T) are 0; multi-day totals are a different element (MDPR), so they never enter
"""
import argparse, json, time
from pyspark.sql import SparkSession, functions as F, types as T

SCHEMA = T.StructType([T.StructField(n, t) for n, t in [
    ("station", T.StringType()), ("ymd", T.StringType()), ("element", T.StringType()), ("value", T.IntegerType()),
    ("mflag", T.StringType()), ("qflag", T.StringType()), ("sflag", T.StringType()), ("obs_time", T.StringType())]])


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--raw", default="data/raw")
    p.add_argument("--out", default="data/lake/prcp")
    p.add_argument("--years", default="1970-2025")
    p.add_argument("--stats", default="data/lake/to_parquet_stats.json")
    a = p.parse_args()
    lo, hi = (a.years.split("-") * 2)[:2]
    spark = (SparkSession.builder.appName("raincheck-to-parquet")
             .config("spark.sql.sources.partitionOverwriteMode", "dynamic")
             .config("spark.sql.session.timeZone", "UTC").getOrCreate())
    t0 = time.time()
    files = [f"{a.raw}/us_prcp_{y}.csv.gz" for y in range(int(lo), int(hi) + 1)]
    raw = spark.read.csv(files, schema=SCHEMA)
    rows = raw.withColumn("bad", F.col("qflag").isNotNull())
    clean = (rows.filter(~F.col("bad") & (F.col("value") >= 0))
             .select("station", F.to_date("ymd", "yyyyMMdd").alias("date"),
                     F.when(F.col("mflag") == "T", 0).otherwise(F.col("value")).alias("prcp_tenths_mm"),
                     F.col("obs_time").cast("int").alias("obs_time"), "sflag",
                     F.substring("ymd", 1, 4).cast("int").alias("year")))
    clean.sortWithinPartitions("station", "date").write.mode("overwrite").partitionBy("year").option("compression", "zstd").parquet(a.out)
    agg = raw.agg(F.count("*").alias("rows_in"), F.count("qflag").alias("rows_failed_quality"),
                  F.sum((F.col("mflag") == "T").cast("int")).alias("trace_rows")).first().asDict()
    agg.update(rows_out=spark.read.parquet(a.out).filter(F.col("year").between(int(lo), int(hi))).count(),
               seconds=round(time.time() - t0, 1), years=a.years, master=spark.sparkContext.master)
    json.dump(agg, open(a.stats, "w"), indent=1)
    print(json.dumps(agg))


if __name__ == "__main__":
    main()
