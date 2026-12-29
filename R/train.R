# Fits the production model for every threshold and writes the probability tables that quotes are read from.
# Rscript R/train.R <run_id> <train_from> <train_to> [full|no_season]
# Written to <run_id>.part and renamed when complete. A finished model is never overwritten.
source("R/lib.R")
a <- commandArgs(TRUE); run <- a[1]; from <- as.integer(a[2]); to <- as.integer(a[3]); which <- if (length(a) >= 4) a[4] else "full"
done <- file.path("data/models", run)
if (file.exists(file.path(done, "info.json"))) {cat(run, "is already trained, nothing to do\n"); quit(status = 0)}
dir <- paste0(done, ".part"); unlink(dir, recursive = TRUE); dir.create(dir, recursive = TRUE)
st <- load_stations(); bins <- load_bins(from, to) |> filter(station %in% st$station)
active <- st |> filter(last_year >= to)
grid <- crossing(lon = seq(-124.5, -67, 0.75), lat = seq(25, 49, 0.75))
usa <- maps::map.where("usa", grid$lon, grid$lat); grid <- grid[!is.na(usa), ]
near <- nearest_station(grid |> mutate(station = as.character(row_number())), st)
grid <- grid |> mutate(station = paste0("g", row_number()), x = (lon + 96) * cos(38 * pi / 180), y = lat, elev_s = st$elev_s[match(near$use, st$station)])
probs <- list(); maps_out <- list(); info <- list()
for (th in names(THRESHOLDS)) {
  t0 <- Sys.time(); tt <- training_table(bins, st, THRESHOLDS[[th]])
  m <- fit_rain(tt, which)
  probs[[th]] <- predict_rain(m, active, to) |> mutate(threshold = th)
  if (th == "0.10") {
    maps_out <- predict_rain(m, grid, to) |> inner_join(grid |> select(station, lat, lon), by = "station") |> select(lat, lon, bin, p, se)
    saveRDS(m, file.path(dir, "model.rds"), compress = "xz")
    info$summary <- capture.output(summary(m, re.test = FALSE))
  }
  info[[paste0("deviance_explained_", th)]] <- summary(m, re.test = FALSE)$dev.expl
  cat(th, nrow(tt), "rows,", round(as.numeric(Sys.time() - t0, units = "secs")), "s\n"); rm(m, tt); gc(verbose = FALSE)
}
write_parquet(bind_rows(probs), file.path(dir, "probs.parquet")); write_parquet(maps_out, file.path(dir, "grid.parquet"))

# Rain amount on wet days: a gamma for ordinary days and a generalised Pareto for the top 2%, by region and season.
d <- open_dataset(file.path(LAKE, "settlement_daily")) |> filter(year >= from, year <= to, prcp_tenths_mm >= 25) |>
  select(station, date, prcp_tenths_mm) |> collect() |> inner_join(st |> select(station, region), by = "station") |>
  mutate(mm = prcp_tenths_mm / 10, warm = as.integer(format(date, "%m")) %in% 4:9)
amount <- d |> group_by(region, warm) |> group_modify(\(g, k) {
  u <- quantile(g$mm, .98); body <- g$mm[g$mm <= u] - 2.4; tail <- g$mm[g$mm > u]
  f <- evd::fpot(tail, threshold = u, std.err = FALSE); s <- f$estimate
  mu <- mean(body); v <- var(body)
  tibble(wet_days = nrow(g), gamma_shape = mu^2 / v, gamma_rate = mu / v, tail_from_mm = u, gpd_scale = s[["scale"]], gpd_shape = s[["shape"]],
    mm_1_in_1000 = evd::qgpd(1 - 0.001 / 0.02, loc = u, scale = s[["scale"]], shape = s[["shape"]]), observed_1_in_1000 = quantile(g$mm, .999))
}) |> ungroup()
write_parquet(amount, file.path(dir, "amount.parquet"))
write_json(c(list(run_id = run, kind = which, train_from = from, trained_through = max(bins$year), stations = nrow(active), rows = sum(bins$n), made_at = format(Sys.time(), tz = "UTC")), info),
  file.path(dir, "info.json"), auto_unbox = TRUE, digits = 6, pretty = TRUE)
unlink(done, recursive = TRUE)                     # only ever an unfinished folder, see above
stopifnot(file.rename(dir, done))
