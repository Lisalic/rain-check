# Reserves sized on all storms since 1970: the test plan

Written on 27 December 2026, before the test program was run once. Results go below the line at the end, whichever way they come out.

**What is already known.** Reserves sized on 1995 to 2024 survive 98.95% of years drawn from 1970 to 2024 and 97.99% of years drawn from 1970 to 1994, for the insurer with limits. The target is 99.5%. So it is already known that the older storms were worse. No result below has been seen.

## The change
The insurer sizes its reserves on every storm since 1970, not only since 1995. The method stays the same: blocks of 10 days, 20,000 simulated years, the money that covers all but the worst 0.5% of them.

## The test
Testing on the same years that sized the reserves would give about 99.5% whatever the storms are like. So years are left out:

- The 55 years 1970 to 2024 are cut into five parts of 11 years in a row: 1970 to 1980, 1981 to 1991, 1992 to 2002, 2003 to 2013, 2014 to 2024.
- Five times, the reserves are sized on the other 44 years, prices follow from those reserves, and the insurer then meets 20,000 simulated years built only from the 11 years left out.
- 200 portfolios at 0.10 inch, 50 each at 0.25 and 0.50 inch. Customers, limits and seeds as in the earlier stress test.

## How it is judged
- **Main number:** share of simulated years survived, all five parts together, at 0.10 inch, for the insurer with storms and limits, whose reserves set the live prices.
- **The target holds** if that number is at least 99.5%. If not, it is a miss, and will be called one, however close.
- Also reported: each part alone, the insurer without limits, the other two rain amounts, and the old rule tested the same way (sized on those years since 1995 that are not left out).
- The range over portfolios shows only luck with customers. Luck with weather is far larger, because each part has only 11 years. The spread over the five parts shows it.

## Second rule, fixed now
If sizing on all storms misses, one more rule is reported and no other: **the worst period**. The sizing years are taken in their parts of 11 years, reserves are computed for each part alone, and the largest is held. The idea is that the next years may look like the worst stretch on record, not like the average of all of it. It is reported next to the main result with its price. It does not turn a miss of the main rule into a success, and the owner chooses whether to use it.

## A stricter look, also fixed now
The five parts leave storms out of the reserves, but the rain probabilities were learned from all years. So one more test uses only what was known on 1 January 1995: probabilities from the model trained through 1994, reserves sized on 1970 to 1994, tested on 1995 to 2024. It is reported and does not decide.

## Money
Reserves, premiums, policies sold and profit of the new rule sized on all 55 years, against the old rule sized on 1995 to 2024, for the same 200 portfolios.

## After the test
The new rule goes into the engine either way, because the owner chose it. The pages show the number from the years left out, not the one from years already used.

---
# Results

Run once on 27 December 2026, Apple M4, two processes, 36 minutes. Everything is **simulated**, from real weather and invented customers. Raw output: `evidence/left-out-years.txt`. Checksums of this plan and the program, taken before the run: `evidence/left-out-plan-locked.txt` (the plan is everything above the line).

## The target is missed, narrowly
**99.46% of simulated years survived in the years left out, against 99.5%** (range over portfolios 99.44 to 99.48%, 20 million insurer-years). Failures fall from 1.10% to 0.54% of years, so they are 1.1 times the target instead of 2.2 times.

| Years left out | Old rule, storms since 1995 | **All storms** | Worst period |
|---|---|---|---|
| 1970 to 1980 | 98.13% | **98.85%** | 99.24% |
| 1981 to 1991 | 98.77% | **99.35%** | 99.69% |
| 1992 to 2002 | 99.17% | **99.60%** | 99.79% |
| 2003 to 2013 | 99.65% | **99.88%** | 99.93% |
| 2014 to 2024 | 98.80% | **99.62%** | 99.78% |
| **All five** | 98.90% | **99.46%** | 99.69% |

Insurer with storms and limits, 0.10 inch. Without limits the numbers are the same to 0.01 points.

- **Why it misses:** the two oldest parts. Years drawn from the 1970s have larger storm losses than years drawn from the other 44, so reserves sized on those 44 are too small for them.
- At 0.25 and 0.50 inch the rate is 99.50% and 99.51%, with ranges on both sides of the target: on the line, not safely above it. The 1981 to 1991 part falls short at both (99.01% and 99.27%).
- On all 55 years at once the rule gives 99.49%. That number is not evidence, because those years sized the reserves.
- **What was known in 1995** (probabilities trained through 1994, reserves on 1970 to 1994, tested on 1995 to 2024): 99.92%. The later years were kinder than the earlier ones. In the other direction it would not have held.
- Luck with weather is not in the range above. The five parts run from 98.85% to 99.88%, so nobody can say from 55 years whether the true rate is above or below 99.5%.

## What it costs
| Rule, sized on all its years | Reserves | More than before | Policies | Premiums a year | Profit a year |
|---|---|---|---|---|---|
| Storms since 1995 (before) | $568,545 | | 4,401 | $6,558,257 | $330,107 |
| **All storms since 1970 (now)** | **$659,937** | **$91,392 (16%)** | 4,392 | $6,559,116 | $338,738 |
| Worst period (not used) | $746,222 | $177,677 (31%) | 4,382 | $6,560,158 | $347,334 |

Averages of 200 portfolios. Profit rises a little because prices charge for the reserves held; the return wanted on that money is not subtracted.

## Decision
The engine sizes reserves on all storms since 1970 (`storms_since` in `config/assumptions.yaml`). Holding the reserves of the worst period would pass this test at 99.69%, for about $86,000 more. That is the owner's choice. The tests of limits in [note 008](008-planned-tests.md) were made with the old rule and were not repeated.
