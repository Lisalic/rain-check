# The two model changes tried under docs/decisions/008: trained on 1985-2009, scored on 2010-2014, 0.10 inch.
# A change is kept only if the 95% range of its Brier gain on unseen stations excludes zero and the gain is at least 0.1%.
# Rscript R/improve.R; writes EVAL_OUT/improvements.json. Nothing from 2015 on is read.
source("R/lib.R")
OUT <- Sys.getenv("EVAL_OUT", "data/models"); dir.create(OUT, showWarnings = FALSE, recursive = TRUE)
st <- load_stations(); set.seed(20261222)
held <- sample(st$station, round(0.15 * nrow(st)))
train_bins <- load_bins(1985L, 2009L) |> filter(!(station %in% held), station %in% st$station)
test_bins <- load_bins(2010L, 2014L) |> filter(station %in% st$station)
test_st <- st |> filter(station %in% unique(test_bins$station))
obs <- test_bins |> transmute(station, year, bin, n, k = wet10) |> inner_join(st |> select(station, region), by = "station")

blocks <- function(tt, formula) {
  m <- bam(formula, family = quasibinomial(), data = tt, weights = w, discrete = TRUE, nthreads = 2, knots = list(doy = c(0.5, 365.5)))
  p <- predict_rain(m, test_st, 2009L); rm(m); invisible(gc())
  obs |> inner_join(p |> select(station, bin, p), by = c("station", "bin")) |> mutate(p = pmin(pmax(p, 1e-4), 1 - 1e-4), unseen = station %in% held) |>
    group_by(unseen, year, region) |> summarise(err = sum(k * (1 - p)^2 + (n - k) * p^2), days = sum(n), expected = sum(n * p), actual = sum(k), .groups = "drop")
}
tt <- training_table(train_bins, st, "wet10") |> mutate(w = 1)
candidates <- list(
  # 1. A trend that differs by place and recent years counting for more (weight halves every 10 years back).
  recent_years = list(tt = tt |> mutate(w = 0.5^((2007.5 - block) / 10), w = w / mean(w)), formula = FORMULAS$full),
  # 2. A richer interaction of place and season.
  richer_space_season = list(tt = tt, formula = update(FORMULAS$full, . ~ . - ti(x, y, doy, d = c(2, 1), bs = c("tp", "cc"), k = c(40, 8)) +
    ti(x, y, doy, d = c(2, 1), bs = c("tp", "cc"), k = c(80, 10)))))
current <- blocks(tt, FORMULAS$full)
result <- lapply(names(candidates), \(name) {
  new <- blocks(candidates[[name]]$tt, candidates[[name]]$formula)
  d <- inner_join(current, new, by = c("unseen", "year", "region", "days", "actual"), suffix = c("_now", "_new"))
  bind_rows(lapply(c(TRUE, FALSE), \(u) {
    g <- d |> filter(unseen == u); r <- replicate(2000, {i <- sample(nrow(g), replace = TRUE); 1 - sum(g$err_new[i]) / sum(g$err_now[i])})
    tibble(change = name, stations = if (u) "unseen" else "known", gain = 1 - sum(g$err_new) / sum(g$err_now), lo = quantile(r, .025), hi = quantile(r, .975),
      ratio_now = sum(g$actual) / sum(g$expected_now), ratio_new = sum(g$actual) / sum(g$expected_new))
  }))
}) |> bind_rows() |> mutate(keep = stations == "unseen" & lo > 0 & gain >= 0.001)
write_json(result, file.path(OUT, "improvements.json"), auto_unbox = TRUE, digits = 6, pretty = TRUE)
print(as.data.frame(result))
