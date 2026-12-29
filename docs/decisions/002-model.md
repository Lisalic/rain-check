# A binomial GAM in R

**Decision and reason.** mgcv::bam models the number of wet days per 5-day slice with a yearly cycle, a smooth map, their interaction, height, a slow trend and a random effect per station. It gives uncertainty, handles stations with little data and can be explained. Data is binned first, which loses nothing for a yes-or-no question.

**Downside.** It smooths over sharp local effects such as single mountains.
