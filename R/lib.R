# Shared model code. The rain model is a binomial GAM: how many of the days in each 5-day slice of the year were wet.
suppressPackageStartupMessages({library(dplyr); library(tidyr); library(arrow); library(mgcv); library(jsonlite)})

LAKE <- Sys.getenv("LAKE", "data/lake")
BINS <- 0:72
THRESHOLDS <- c("0.10" = "wet10", "0.25" = "wet25", "0.50" = "wet50")

load_stations <- function() read_parquet(file.path(LAKE, "stations.parquet")) |>
  mutate(x = (lon + 96) * cos(38 * pi / 180), y = lat, elev_s = sqrt(pmax(elev, 0)))

load_bins <- function(from, to) open_dataset(file.path(LAKE, "model_bins")) |>
  filter(year >= from, year <= to) |> collect() |> mutate(across(-station, as.integer))

# Counts summed over the training years, in blocks so that the model can also see a slow trend.
training_table <- function(bins, stations, wet, block = 5) {
  bins |> inner_join(stations |> select(station, x, y, elev_s), by = "station") |>
    mutate(block = (year %/% block) * block + block / 2) |>
    group_by(station, x, y, elev_s, bin, block) |>
    summarise(k = sum(.data[[wet]]), n = sum(n), .groups = "drop") |>
    mutate(doy = bin * 5 + 3, station = factor(station))
}

FORMULAS <- list(
  full = cbind(k, n - k) ~ s(doy, bs = "cc", k = 12) + s(x, y, k = 120) +
    ti(x, y, doy, d = c(2, 1), bs = c("tp", "cc"), k = c(40, 8)) + s(elev_s, k = 6) + block + s(station, bs = "re"),
  # Deliberately too simple: no seasonal pattern. It exists to show that the promotion gate says no.
  no_season = cbind(k, n - k) ~ s(x, y, k = 120) + s(elev_s, k = 6) + block + s(station, bs = "re"))

fit_rain <- function(train, which = "full")
  bam(FORMULAS[[which]], family = quasibinomial(), data = train, discrete = TRUE, nthreads = 2,
      knots = list(doy = c(0.5, 365.5)))

# Probabilities for stations by day-of-year bin. A station the model never saw gets no station effect, and its extra
# uncertainty (the spread of station effects) is added to the standard error.
predict_rain <- function(m, stations, at_year) {
  known <- levels(m$model$station)
  g <- crossing(stations |> select(station, x, y, elev_s), bin = BINS) |>
    mutate(doy = bin * 5 + 3, block = at_year, new = !(station %in% known), id = station,
           station = factor(if_else(new, known[1], as.character(station)), levels = known))
  one <- function(d, skip = NULL) {
    if (nrow(d) == 0) return(NULL)
    p <- predict(m, d, se.fit = TRUE, exclude = skip, discrete = FALSE, block.size = 2000)
    d |> mutate(eta = as.numeric(p$fit), se_eta = as.numeric(p$se.fit))
  }
  re_sd <- tryCatch({v <- gam.vcomp(m); if (is.list(v)) v <- v$vc; as.numeric(v["s(station)", 1])}, error = function(e) 0.15)
  bind_rows(one(filter(g, !new)), one(filter(g, new), "s(station)") |> (\(d) if (is.null(d)) d else mutate(d, se_eta = sqrt(se_eta^2 + re_sd^2)))()) |>
    transmute(station = id, bin, p = plogis(eta), se = se_eta * p * (1 - p))
}

# Baseline: how often it was wet within 7 days of the date. Three 5-day bins are exactly those 15 days.
baseline_rain <- function(bins, wet) {
  bins |> group_by(station, bin) |> summarise(k = sum(.data[[wet]]), n = sum(n), .groups = "drop") |>
    complete(station, bin = BINS, fill = list(k = 0, n = 0)) |> arrange(station, bin) |> group_by(station) |>
    mutate(k3 = k + lag(k, default = last(k)) + lead(k, default = first(k)), n3 = n + lag(n, default = last(n)) + lead(n, default = first(n))) |>
    ungroup() |> transmute(station, bin, p = (k3 + 0.5) / (n3 + 1), se = sqrt(p * (1 - p) / pmax(n3, 1)))
}

nearest_station <- function(targets, pool) {
  km <- function(a1, o1, a2, o2) {r <- pi / 180; 2 * 6371 * asin(sqrt(sin((a2 - a1) * r / 2)^2 + cos(a1 * r) * cos(a2 * r) * sin((o2 - o1) * r / 2)^2))}
  d <- lapply(seq_len(nrow(targets)), \(i) {v <- km(targets$lat[i], targets$lon[i], pool$lat, pool$lon); j <- which.min(v); c(j, v[j])})
  tibble(station = targets$station, use = pool$station[sapply(d, `[`, 1)], km = sapply(d, `[`, 2))
}

# Scores from counts: the same numbers as scoring every station-day one by one.
score <- function(d) with(d, {
  p <- pmin(pmax(p, 1e-4), 1 - 1e-4); N <- sum(n)
  c(brier = sum(k * (1 - p)^2 + (n - k) * p^2) / N, log_loss = -sum(k * log(p) + (n - k) * log(1 - p)) / N,
    expected = sum(n * p), actual = sum(k), days = N)
})

calibration <- function(d) d |> mutate(bucket = pmin(floor(p * 20) / 20, 0.95)) |> group_by(bucket) |>
  summarise(predicted = sum(p * n) / sum(n), observed = sum(k) / sum(n), days = sum(n), .groups = "drop")
ece <- function(cal) sum(cal$days * abs(cal$predicted - cal$observed)) / sum(cal$days)
