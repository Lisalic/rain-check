# Rain Check: handoff (28 December 2026)

A simulated insurer that prices, sells and automatically settles rain cover for events.

**State:** all local work is built, tested and measured. AWS has never been applied, so the project is not complete. The owner accepted the survival result of 99.46% (target 99.5%), and on 29 December 2026 asked to drop `Target 99.5%, missed` and the old-strategy/daily-limits clutter from the pages. Results, known limits and the owner's open decisions are in `STATUS.md`. On the Mac, `Open Demo.command` starts it and the environment is `~/.venvs/rain-check`. The first page is a pricing game since 28 December 2026: rules and draw in `raincheck/game.py`, page in `web/app/page.tsx`, drawings in `web/components/scenes.tsx`, customers in `config/game_events.txt`. `data/` can be rebuilt from NOAA with the commands in `README.md`.

**Read first:** `../NEW_PROJECTS_DEC23.md`: all of Part A, then project 5, then Part C. That is the full specification.

**Purpose:** build this to earn resume bullets backed by measured results. Show full data science: exploration, modeling, large simulations, pipelines and a finished product.

**Technologies it must demonstrate:** R, Spark, AWS, Airflow, dbt, MLflow, Terraform, Next.js

**Must keep:**
- R must be central.
- Present it as a pricing and risk engine that was built, not a question answered with data.
- Simulation only: no real policies or payments.

**Pages:** three tabs, Play (1–12 clients slider, default 4), Map (`Rain coverage calculator`, with draggable pin and price), and Data (four chart tabs: Stress test, 1985–2025 replay, Example model run, Model accuracy). `/info` redirects to `/data` and `/model` to `/data#odds`. A static GitHub Pages build (`PAGES=1`, `NEXT_PUBLIC_STATIC_MODE=1`, `.github/workflows/pages.yml`) runs all three tabs from precomputed assets in `web/public/static/` via `web/components/static-api.ts` (regenerate with `scripts/export-pages-data.py` after updating `data/` or `config/game_events.txt`). The owner wants concise user-facing text with no internal R&D jargon. One idea, a ticket whose barcode is rain. Colours and layout are in `web/app/globals.css`, charts and the barcode in `web/components/lib.tsx`, the map in `rain-map.tsx`, form controls in `controls.tsx`. No new packages, no requests to other servers. After a change, run `web/scripts/walk.mjs` (usage at its top) against an API with a copy of the data, because every price shown stores a quote.

**Changing the game:** `RULES` in `raincheck/game.py` decides the balance. After any change there run `scripts/game-balance.py` (about 30 seconds) and compare with the marks in `docs/decisions/012-pricing-game.md`. After a new model or new weather data run `scripts/build-game.py`. The rival must never see 2015 to 2024.

**First milestone:** Weather sample for one state, data quality rules and an R exploration report (section 5.10).

**Show the owner:** After milestone 2: baseline and main rain models compared on later years and unseen stations.

