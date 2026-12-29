# Storm dependence by resampling history

**Decision and reason.** Losses are drawn from whole 10-day blocks of real days across all stations together. This keeps real storm patterns without a spatial model. The independent version is kept as a comparison, because the difference is the point of the project.

**Missing days (corrected 23 December 2026).** Many stations opened after 1995. Their missing days first counted at the expected value, which has no storms, so old years looked calm and survival was overstated (99.82% instead of 98.95%). Now a missing day takes the reading of the nearest station within 150 km that reported it. Policies still settle only on real readings of their own station or its backup.

**How much is really storms?** On 40 simulated portfolios, sizing capital with the model's probabilities and no storms survives 90.9% of years. Using the frequencies counted in 1995 to 2024 instead gives 92.8%, and whole storms give 98.9%. So about 2 of the 8 points come from probabilities that are too low, and about 6 from storms (`evidence/storm-share.txt`).

**Downside.** A storm worse than any in the record cannot appear. Filled days make neighbouring stations agree a little too often.
