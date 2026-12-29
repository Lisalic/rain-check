# How a new model goes live

**Decision and reason.** Each monthly candidate is trained and evaluated in its own folders, named after the date. It must pass the same checks at all three rain amounts. Only then are the evaluation files the app shows replaced, and `live.json` last, by rename. A refused or interrupted candidate therefore changes nothing. The first version trained into the live model's own folder and replaced the shown evaluation before the check.

**What is checked (extended 24 December 2026).** The evaluation judges the recipe on models of its own, trained to 2014. It cannot see a mistake in the candidate itself: a review set all its probabilities to 0.1% and it was approved. Now the candidate's own tables are also scored on the time after its training. They must be complete, beat a constant average, be within 0.8 to 1.25 times the real rain, and not be worse than the live tables on the same days. `python -m raincheck.registry check <model>` shows the scores.

**Old quotes.** Each quote stores its model and its assumptions. Models are never overwritten, and every version of the assumptions is kept in `config/archive/`, so an old quote can be recomputed exactly. A test fails if today's assumptions are not archived.

**Downside.** Old models take disk space (about 60 MB each with their MLflow copy) and nothing removes them.
