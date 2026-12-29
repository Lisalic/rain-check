# Data rules

| Rule | Why |
|---|---|
| Rows with any NOAA quality flag are dropped (209,087 of 245.7 million) | They failed NOAA's own checks |
| Trace amounts are 0 | Too little to measure, always below any threshold |
| Multi-day totals never enter | They are a different element (MDPR). We read only PRCP |
| 0.10 inch means a stored value of 25 or more | NOAA stores tenths of a millimetre, so exactly 0.10 inch appears as 25, not 25.4 |
| Only airport-type stations (USW...) in the contiguous US settle policies, and only if at most 10% of their readings are taken in the morning | Their day runs from midnight to midnight |
| A station counts as usable in year Y if it had at least 330 days in 10 of the 15 earlier years and in year Y-1 | Uses only what was known then, so closed stations are included in the replay |
| A missing day is never treated as dry | Settlement waits 7 days for the named station, then uses the backup, and refunds after 30 days. Simulations take the nearest station within 150 km that reported that day, else the expected value |
| The version (ETag) of the NOAA file is stored with each settlement | Values can be corrected later |
