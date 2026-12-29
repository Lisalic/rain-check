# Status, 28 December 2026

**Not complete: nothing has run on AWS.** Everything local is built.

| Milestone (brief 5.10) | State |
|---|---|
| 1 Data rules and R report | Done, for the whole contiguous US |
| 2 Baseline and main model | Done at all three rain amounts: later years, unseen stations, block bootstrap, calibration |
| 3 Pricing, settlement, quote page | Done, with a load test |
| 4 Full US through Spark and dbt | Done |
| 5 Simulator with storms, capital, limits | Done. **Survival target just missed: 99.46% against 99.5%**, on years left out of the reserves. The owner accepted this miss on 27 December 2026. The pages still show it |
| 6 Replay and dashboard | Done at all three rain amounts |
| 7 Airflow and MLflow, with a rejected model | All four pipelines ran in Airflow, in a copy of the project |
| 8 AWS | Terraform validates and passes mocked tests. **Never applied.** Athena and EMR are untested |

## 27 December 2026, on the Mac
- **Reserves are now sized on all storms since 1970**, not only since 1995. The test was written down first ([note 011](docs/decisions/011-reserves-on-all-storms.md)). In years left out of the sizing the insurer survives 99.46% of simulated years (old rule: 98.90%), so the target of 99.5% is missed. It takes $91,392 more reserves for an average book (16%). The miss comes from 1970 to 1980 (98.85%) and 1981 to 1991 (99.35%).
- The simulations at all rain amounts, the live prices' share for reserves and the replay were rerun with the new rule. The tests of limits (note 008) and `storm-share` were not.
- `Open Demo.command` starts everything on this Mac. The Python environment is `~/.venvs/rain-check`. `scripts/spark.sh` and `dbt.sh` still expect the Linux setup.

## Four tabs and less text (28 December 2026)
- The owner liked the game and found the other pages cluttered. There are now four tabs: Play, Map, Data, Info. Old addresses lead to the new ones.
- **Map** joins the old quote and map pages: the pin and the day set both the picture and the price. The picture always shows 0.10 inch, because the model's map grid exists only for that amount. The price uses the amount chosen.
- **Data** shows one chart at a time: storms, 41 years, one year, rain odds. The 41-year chart now shows the lowest cash of each year. That is below zero in exactly the years recorded as failed, at all three rain amounts.
- **Info** has the steps, the replay in short, and where the model was off.
- **In the game a counter goes up with every wet day.** The panel turns red when it passes the number the signed payout can take. The wet days are now the real ones in order; before, their place inside a week was arbitrary.
- On 29 December 2026, `/info` and `/data` were merged into three tabs (`Play`, `Map`, `Data`), with `/info` redirecting to `/data` and `/model` to `/data#odds`. `How it works` was subsequently dropped from `/data` at the owner's request, and `Actual rain vs. predicted` lives in `Model accuracy`. Play's slider selects 1–12 `Clients` (default 4), with `Play again` and `Home` on the end screen. `/map` is titled `Rain coverage calculator`.
- Legacy `scripts/walk-pages.*` and 5 unreferenced Dec 27 screenshots in `docs/images/` were removed on 29 December 2026, and `.gitignore` was updated to exclude `.DS_Store`, `*.tsbuildinfo`, `.pytest_cache/`, and `.ruff_cache/`.
- At the owner's request the pages have labels instead of explanations. Method and caveats are in this file, the README and `docs/decisions/`. On 29 December 2026 the owner removed the header notice (`Simulation only. Not insurance.`), Play's `Settlement` disclosure, the `Target 99.5%, missed` label, the `Storms ignored` comparison, `Daily limits`/`All 14 tests`, and `Model versions`; simplified Play's win rule to out-earning the model only (`docs/decisions/012-pricing-game.md` and `scripts/game-balance.py` still reflect the earlier rules).
- Checked: 152 checks in `web/scripts/walk.mjs` passed on the production build (`evidence/web-walk.txt`), 89 Python tests passed, 3 skipped.
- The code before this is in `.snapshots/20261228-before-four-tabs/`.

## The pricing game (28 December 2026)
- The owner found the redesigned app dull: "just a few sliders". The first page is now a game. The visitor is a clerk, prices ten contracts and competes with the rain model, on the real rain of 2015 to 2024.
- 120 invented events at 693 stations give 32.8 million possible contracts. Customers have a secret minimum inside a range they admit to.
- **Balance was simulated, with pass marks written down first** ([note 012](docs/decisions/012-pricing-game.md)). Four designs failed. The fifth passes all five marks on 4,000 deals never used before: the best of seven tricks beats the model in 24.6% of shifts, a careful clerk in 58.2%, an expert in 66.9%. These are simulated players. No person's games have been measured.
- The three calls to the weather office matter little: 58.2% with them, 56.9% without.
- A shift follows from its number, so nothing about a game is stored on the server. Anybody who reads the API can find the answers: that is fine for a game against oneself, not for a public ranking.
- Not tested: Safari, Firefox, a real phone, a screen reader, forced colours, and the Docker image.
- The state before this is in `.snapshots/20261228-before-game/`.

## Pages redesigned (27 December 2026)
- All pages share one idea: a ticket whose barcode is rain. Each bar is a day or a year, and the long ones are the wet or failed ones. Model, prices, simulations and API are unchanged.
- The map page prices an example on opening and again after every change. **So every visit and every change stores a quote in `data/app.db`.** Before, only the button did.
- The map has state borders, city names and smooth colours, blended between the model's points 0.75 degrees apart. The model does not become finer by that.
- Font and map shapes are bundled, with licences in `web/licenses/`. The pages ask no other server for anything.
- `scripts/walk-pages.*` were removed on 29 December 2026; `web/scripts/walk.mjs` replaces them.
- The source before this is in `.snapshots/20261227-before-redesign/`, pictures of both in `.snapshots/20261227-before-and-after/`.

## Corrected since the first build
The first build reported 99.82% survival. That was wrong: missing station days counted as average days, which contain no storms. They now take the reading of the nearest reporting station, and survival is 98.95% ([note 003](docs/decisions/003-storms.md)).

## Fixed after an independent review (24 December 2026)
A fresh reviewer reproduced the headline numbers and found these faults. Each fix has a test.
- Model approval never looked at the candidate's own probabilities. It now scores them on the time after training ([note 009](docs/decisions/009-model-switch.md)).
- The backup station could decide before a late reading of the named station, old data could cause refunds, two quotes taken together avoided the busy-day surcharge, and 6 silent stations were still sold ([note 010](docs/decisions/010-settlement-and-price.md)).
- "16 million years" was the total of four insurers. Each was tested on 4 million.
- About 2 of the 8 points between the insurers come from low rain probabilities, not storms.
- The pages did not say that the target is missed or where the model is weak.

## Known limits
- The 7 days that settlement waits for the named station are a choice, not a measurement.
- `backfill` last ran before these fixes. It uses none of the changed code.
- The approved monthly candidate had the same training years as the live model, so it shows the switch, not a better model.
- A build from nothing was not repeated: the 9 GB download, the R image and fresh package installs were skipped in the review.
- The model predicts too little rain: 5 to 7% overall in 2015 to 2024, more in the South in spring.
- Counting past rain gets the overall level closer than the model does. The model wins on the Brier score.
- Limits help only for a concentrated or much larger book, and in the large book they work by turning away half the policies.
- In early January `daily` stops safely until NOAA publishes the new year's file. Prices and payouts do not change meanwhile.
- The replay does not use backup stations.
- The amount model (gamma and generalised Pareto) is fitted and checked but not used, because payouts are fixed.
- MLflow shows the live model's scores for 0.10 inch only.

- **GitHub Pages:** static export configured via `.github/workflows/pages.yml` (`https://lisalic.github.io/rain-check/`), using `web/components/static-api.ts` and precomputed assets in `web/public/static/` (2.05 MB raw, 100 pre-dealt game shifts, 1,013 reporting stations, 73 map bins; regenerated via `scripts/export-pages-data.py`).

## Decisions for the owner
1. **AWS.** Estimated under $5 for one EMR Serverless run of 2,000 portfolios. It needs an account, a budget and a higher vCPU quota. Steps: `docs/aws-runbook.md`.
2. **Repository.** Published to `https://github.com/Lisalic/rain-check`. `data/` stays out.
3. **Tiered payouts.** Not built. Recommended: leave them out.
4. **The game.** Play a few shifts and say whether it is fun. The simulation cannot tell.
5. **Old page test.** Done (deleted on 29 December 2026; `web/scripts/walk.mjs` is the active page walker).

Decided: 99.46% survival is accepted (27 December 2026). The alternative was the reserves of the worst 11-year period: 99.69% in the same test, for about $86,000 more. 55 years are too few to tell 99.46% from 99.5%.

## Draft bullets that the evidence supports today
- Built a parametric rain insurance engine in R and Spark that prices cover across the contiguous US from 246 million weather records.
- Improved the rain probability Brier score by 0.8 to 1.1% over historical averages at stations and in years the model had never seen (0.2 to 0.3% at known stations).
- Simulated over 20 million insurer-years with correlated storms, showing that an insurer that ignores storm dependence survives 91.1% of years and one that prices and holds capital for it 99.46%, on years left out when its reserves were sized (target 99.5%, missed).
- Automated ingestion, testing, settlement and model approval with Airflow, dbt and MLflow, with reruns that change nothing and failed models that never go live.
