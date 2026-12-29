# Likely questions, answered from the code

**What is the main result?** An insurer that treats policies as independent holds too little capital. In 4 million simulated years it survived 91.1% of years. The same insurer counting storms, with reserves sized on all storms since 1970, survives 99.46% of simulated years built from years left out of the sizing. The target was 99.5%, so even the better one just misses it.

**Is that whole gap storms?** No. About 2 of the 8 points come from the model's probabilities being a little low. The other 6 are storms hitting many policies at once.

**Why does it miss?** First it sized its reserves on storms since 1995 and survived 98.90% of the years left out. Sizing on all storms since 1970 costs 16% more reserves and gives 99.46%. The two oldest parts, 1970 to 1980 and 1981 to 1991, had worse storms than the rest. I wrote the test down before running it, called the result a miss, and did not tune it away. A second rule, also fixed before the run, holds the reserves of the worst 11-year period: 99.69%, for 31% more reserves than at first.

**Is it circular to test on resampled history?** Partly. That is why the reserves are tested on years left out of the sizing, and a replay of the one real history, 1985 to 2025. There the storm-blind insurer ran out of money in 5 of 41 years and the storm-aware one in none. One history cannot give a percentage.

**What mistake did you find in your own work?** Missing station days counted as average days. Weighted by payout, 64% of 1970 to 1994 was missing, because many stations opened later. Averages contain no storms, so survival looked like 99.82%. Filling gaps from the nearest reporting station brought it down to 98.95%.

**Your model improves the Brier score by only 0.2%. Is it worth it?** At stations with long records, hardly: most of the error is unpredictable weather. At stations it had never seen the gain is 0.8 to 1.1%, and it gives an uncertainty for the price.

**Where is the model weak?** It rained 5 to 7% more often than predicted in 2015 to 2024, most in the South in spring (25% more at 0.10 inch). It overstates summer rain in the Northwest by about 40%. The trend is held at the last training year on purpose. I tried weighting recent years more, on earlier data only, and it did not help.

**How do you know there is no leakage in the replay?** Each yearly model stores its last training year, the R script stops if that year is not earlier, the replay refuses such a file, and a test changes the priced year's data and checks that the predictions stay the same.

**What do limits add?** Nothing in today's book. If all customers sit in one storm-prone region, they cut the capital needed per premium dollar by 18%. In a book ten times larger they cut it by 72%, but by turning away half the policies. The rule for "help" was written down before the runs.

**What was the nastiest data problem?** 0.10 inch is stored as 25 tenths of a millimetre. Comparing with the exact 25.4 would have refused valid claims.

**What happens if a pipeline dies halfway?** Files are replaced by rename, Spark swaps partitions only at the end, and settlement has one row per policy as its key. Tests kill jobs between steps, cut off downloads and swap columns. Each stops before prices or payouts change, and a rerun repairs it.

**Why Spark?** For the simulations, which split perfectly. DuckDB could read the archive alone. On two cores it is 1.4 to 1.8 times faster than one process. The gain on a cluster has not been measured.
