# Where Spark is and is not needed

**Decision and reason.** The archive is 9 GB compressed for 56 years. DuckDB can handle that on one machine, and dbt runs on it locally. Spark is used for the first pass over 245 million rows and for the portfolio simulations, which split perfectly. The benchmark in evidence/ compares it with a plain Python loop.

**Downside.** Starting Spark takes several seconds that the benchmark leaves out, so very small jobs are not worth it.
