# Trains on the past, tests on later years, and also on stations held out completely. All three thresholds, one at a time.
# Rscript R/evaluate.R [full|no_season] [train_from train_to test_to]; results go to EVAL_OUT (default data/models).
source("R/lib.R")
a <- commandArgs(TRUE); which <- if (length(a) >= 1) a[1] else "full"
yrs <- if (length(a) >= 4) as.integer(a[2:4]) else c(1985L, 2014L, 2024L)
OUT <- Sys.getenv("EVAL_OUT", "data/models"); dir.create(OUT, showWarnings = FALSE, recursive = TRUE)
st <- load_stations()
train_all <- load_bins(yrs[1], yrs[2]) |> filter(station %in% st$station)
stopifnot(max(train_all$year) <= yrs[2])
test_bins <- load_bins(yrs[2] + 1L, yrs[3]) |> filter(station %in% st$station)

# Actual / expected wet days with a 95% range from resampling blocks of year and region.
ratio_ranges <- function(cells, by) cells |> group_by(method, across(all_of(by)), year, region) |>
  summarise(e = sum(expected), a = sum(actual), .groups = "drop") |> group_by(method, across(all_of(by))) |>
  group_modify(\(d, k) {
    i <- matrix(sample.int(nrow(d), 2000 * nrow(d), replace = TRUE), nrow(d))
    r <- colSums(matrix(d$a[i], nrow(d))) / colSums(matrix(d$e[i], nrow(d)))
    tibble(ratio = sum(d$a) / sum(d$e), ratio_lo = quantile(r, .025, names = FALSE), ratio_hi = quantile(r, .975, names = FALSE), blocks = nrow(d))
  }) |> ungroup()
# Calibration error of a slice, from the same 5-point probability bands as the overall one.
slice_ece <- function(cells, by) cells |> group_by(method, across(all_of(by)), bucket) |>
  summarise(e = sum(expected), a = sum(actual), d = sum(days), .groups = "drop") |> group_by(method, across(all_of(by))) |>
  summarise(ece = sum(abs(e - a)) / sum(d), .groups = "drop")

evaluate <- function(th) {
  wet <- THRESHOLDS[[th]]; suffix <- if (th == "0.10") "" else paste0("_", th)
  set.seed(20261222)                                              # the same stations are hidden for every threshold
  held <- sample(st$station, round(0.15 * nrow(st)))
  train_bins <- train_all |> filter(!(station %in% held))
  t0 <- Sys.time()
  invisible(gc()); m <- fit_rain(training_table(train_bins, st, wet), which)
  fit_s <- as.numeric(Sys.time() - t0, units = "secs")
  test_st <- st |> filter(station %in% unique(test_bins$station))
  model_p <- predict_rain(m, test_st, yrs[2])                     # the trend is held at the last training year
  rm(m); invisible(gc())
  base <- baseline_rain(train_bins, wet)
  enough <- train_bins |> group_by(station) |> summarise(n = sum(n)) |> filter(n >= 3650)
  near <- nearest_station(test_st, st |> filter(station %in% enough$station))
  base_p <- near |> left_join(base, by = c("use" = "station"), relationship = "many-to-many") |> select(station, bin, p)
  obs <- test_bins |> transmute(station, year, bin, n, k = .data[[wet]]) |> left_join(st |> select(station, region), by = "station") |>
    mutate(season = c("winter", "spring", "summer", "autumn")[(((bin * 5 + 3) %/% 30.5 + 1) %% 12) %/% 3 + 1], group = if_else(station %in% held, "unseen stations", "known stations"))
  both <- bind_rows(model = obs |> inner_join(model_p |> select(station, bin, p), by = c("station", "bin")),
                    baseline = obs |> inner_join(base_p, by = c("station", "bin")), .id = "method")
  sc <- function(...) both |> group_by(method, ...) |> group_modify(\(d, k) as_tibble(as.list(score(d)))) |> ungroup()
  overall <- sc(group)
  # Uncertainty from resampling blocks of year and region, because nearby stations and days move together.
  blocks <- both |> group_by(method, group, year, region) |> group_modify(\(d, k) as_tibble(as.list(score(d)))) |> ungroup() |>
    select(method, group, year, region, brier, days) |> pivot_wider(names_from = method, values_from = c(brier, days))
  boot <- blocks |> group_by(group) |> group_modify(\(d, k) {
    r <- replicate(2000, {i <- sample(nrow(d), replace = TRUE); 1 - sum(d$brier_model[i] * d$days_model[i]) / sum(d$brier_baseline[i] * d$days_baseline[i])})
    tibble(improvement = 1 - sum(d$brier_model * d$days_model) / sum(d$brier_baseline * d$days_baseline), lo = quantile(r, .025), hi = quantile(r, .975))
  }) |> ungroup()
  # Skill against always quoting the overall average shows how much of the score is predictable at all.
  clim <- obs |> summarise(p = sum(k) / sum(n)) |> pull(p)
  cal <- both |> group_by(method, group) |> group_modify(\(d, k) calibration(d)) |> ungroup()
  # Calibration by region, season and probability band, each with its range.
  cells <- both |> mutate(bucket = pmin(floor(p * 20) / 20, 0.95)) |> group_by(method, group, year, region, season, bucket) |>
    summarise(expected = sum(n * p), actual = sum(k), days = sum(n), .groups = "drop")
  slice <- function(by) sc(across(all_of(by))) |> inner_join(ratio_ranges(cells, by), by = c("method", by)) |>
    inner_join(slice_ece(cells, by), by = c("method", by))
  cal <- cal |> left_join(ratio_ranges(cells, c("group", "bucket")), by = c("method", "group", "bucket"))
  out <- list(kind = which, threshold = th, train = yrs[1:2], test = c(yrs[2] + 1, yrs[3]), stations_known = length(setdiff(test_st$station, held)), stations_unseen = length(intersect(test_st$station, held)),
    fit_seconds = round(fit_s, 1), climatology_brier = clim * (1 - clim), overall = overall, improvement_over_baseline = boot,
    calibration_error = cal |> group_by(method, group) |> summarise(ece = sum(days * abs(predicted - observed)) / sum(days), .groups = "drop"),
    calibration_ratio = ratio_ranges(cells, "group"),
    by_region = slice("region"), by_season = slice("season"), by_region_season = slice(c("region", "season")))
  write_json(out, file.path(OUT, sprintf("eval_%s%s.json", which, suffix)), auto_unbox = TRUE, digits = 6, pretty = TRUE)
  write_json(cal, file.path(OUT, sprintf("calibration_%s%s.json", which, suffix)), digits = 6)
  cat("\n== threshold", th, "inch ==\n")
  print(as.data.frame(overall)); print(as.data.frame(boot)); print(as.data.frame(out$calibration_error))
  print(as.data.frame(out$calibration_ratio))
  for (x in c("by_region", "by_season")) print(as.data.frame(out[[x]] |> filter(method == "model")))
}
for (th in names(THRESHOLDS)) {evaluate(th); invisible(gc())}
