# Tests planned before they were run

Written on 23 December 2026, before any of these runs. Results go below the line at the end, whichever way they come out.

## Books
| Name | Customers | Limits |
|---|---|---|
| today | 6,000 requests a year around 30 cities | as configured |
| crowded | 6,000 requests, all around the cities of the South region (Dallas, Houston, San Antonio, Austin, New Orleans) | as configured |
| large | 60,000 requests around the 30 cities | as configured |
| large, scaled limits | the same 60,000 | all three limits ten times higher |

## Customers
| Name | Meaning |
|---|---|
| base | 15% know the true long-run rain frequency and buy only when the price is below it |
| none_informed, half_informed, all_informed | the same with 0%, 50% and 100% |
| big_tickets | the spread of amounts is 1.2 instead of 0.8, so a few policies are very large |

Runs at 0.10 inch: today with all five kinds of customers; crowded, and large with configured limits, with base and half_informed; large with scaled limits with base. At 0.25 and 0.50 inch: today and crowded with base.
Every run compares the insurers `model` (storms ignored), `storms` (storms counted) and `limits` (storms counted, with limits), and `average` as before.
100 portfolios of 20,000 simulated years each, 40 portfolios for the large books. Seeds are fixed, and in one portfolio every insurer meets the same requests and the same simulated years.

## Measures
1. Survival rate with the capital that the insurer's own method asks for. Target 99.5%.
2. Survival rate when the simulated years come only from storms of 1970 to 1994, which the insurer did not look at.
3. Survival rate with **equal capital**: every insurer gets half of what `storms` asks for in that portfolio.
4. Capital per dollar of premium.
5. The payout on the worst day of a year, median and 99.5th percentile over the simulated years.
6. Premium, profit, and profit per dollar of capital, to show what limits cost.

Ranges are 95% intervals from resampling portfolios.

## What counts as "limits help"
Judged for each book, `limits` against `storms`, at 0.10 inch with base customers. Limits help if **both** hold:
- capital per dollar of premium is at least 10% lower, and the 95% interval of the difference excludes zero;
- survival with own capital is not lower by more than 0.1 percentage points.

A higher survival at equal capital is reported but does not decide, because an insurer that sells less needs less.
The premium and profit given up are always reported next to it. "Limits do not help" is an acceptable result.

## Correction made before the runs
Reading the code showed that a missing station-day counted at its expected value. Weighted by payout, 64% of 1970 to 1994 is missing for a 2025 book (19% of 1995 to 2009, 1% later), because many stations opened late.
Averages have no storms, so these years looked calm: a 10-day block varied half as much as in recent years. From now on a missing day takes the reading of the nearest station within 150 km that did report that day, and only if there is none its expected value.
All survival numbers published before this change are too optimistic and are replaced.

## Rain model
At most two changes to the model are tried. They are chosen only on 1985 to 2009 for training and 2010 to 2014 for scoring. A change is kept only if the 95% interval of its Brier gain over the current model on **unseen** stations excludes zero and the gain is at least 0.1%. The result on 2015 to 2024 is then computed once.

## Thresholds
0.25 and 0.50 inch get the same evaluation and the same 1985 to 2025 replay as 0.10. A threshold whose model does not beat counting past rain on both known and unseen stations is reported as such, and the owner is asked whether to keep offering it.

## Airflow
`backfill` of one year twice gives identical tables. `monthly` runs twice: a sound candidate and one that must be refused. A refused candidate must leave the live model, its files and the evaluation shown in the app unchanged.

---
# Results

Run on 23 December 2026. Everything here is **simulated** unless it says replayed. Raw output: `evidence/simulate-books.txt`, `simulate-portfolios.txt`, `model-evaluation.txt`, `model-improvements.txt`, `replay.txt`.

## Limits, at 0.10 inch with base customers
| Book | Survival: storms ignored | storms counted | with limits | Capital saved per premium dollar (95% range) | Premium given up | Limits help? |
|---|---|---|---|---|---|---|
| today | 91.12% | 98.95% | 98.95% | 0.5% (0.3 to 0.6) | 0.0% | **no** |
| crowded | 69.56% | 99.15% | 99.14% | 17.9% (17.5 to 18.3) | 3.6% | **yes** |
| large | 90.43% | 98.77% | 99.63% | 71.6% (71.2 to 72.0) | 47.0% | **yes** |
| large, limits ten times higher | 90.43% | 98.77% | 98.77% | 0.0% | 0.0% | **no** |

- Limits matter when risk is concentrated or the book outgrows them. In today's book they almost never bind.
- In the large book they help by turning away about half of the policies. That is a smaller company, not a cleverer one.
- In the crowded book profit also rose by 62%. Part of that is the surcharge near a limit, which invented customers accept because of their assumed markups. Do not quote it as a gain.
- With half of the buyers well informed, the crowded book saves only 5.9%, under the bar of 10%: limits do **not** help there. The large book still passes (74.7%).
- At 0.25 and 0.50 inch the crowded book saves 15.9% and 13.7%, today's book under 0.4%.

## The 99.5% target is missed
Counting storms, the insurer survives 98.95% of years in today's book, not 99.5%. It sizes its capital on storms of 1995 to 2024, and the test also draws from 1970 to 1994. On those older storms alone it survives 97.97%. More capital or a longer look back would close the gap. That is a choice for the owner, not something to tune until the number fits.

## Customers
If every buyer knows the true rain frequency, the storm-aware insurer sells little and loses about $6,000 a year on average: the 0.10 inch prices have no margin left against perfect knowledge. With 50% informed, profit falls from $327,000 to $187,000. Survival stays between 98.9% and 99.6% in all five cases.

## Rain model
Neither change was kept. Counting recent years more: -0.04% on unseen stations. A richer mix of place and season: -0.01%, range including zero.

## Thresholds
All three beat counting past rain on known and unseen stations, with ranges above zero, and all three have a replay of 1985 to 2025. All stay on offer.

## Airflow
`backfill` of 2024 twice: identical tables. `monthly`: the sound candidate went live, the refused one changed nothing. These ran in a copy of the project.
