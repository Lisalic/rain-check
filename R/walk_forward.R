# One model per replay year and threshold, each trained only on earlier years. Resumable: finished files are skipped.
# Rscript R/walk_forward.R <from> <to> [thresholds, for example 0.25,0.50]
source("R/lib.R")
a <- commandArgs(TRUE); st <- load_stations()
ths <- if (length(a) >= 3) strsplit(a[3], ",")[[1]] else names(THRESHOLDS)
stopifnot(all(ths %in% names(THRESHOLDS)))
dirs <- setNames(file.path("data/models", ifelse(ths == "0.10", "walk", paste0("walk_", ths))), ths)
for (d in dirs) dir.create(d, recursive = TRUE, showWarnings = FALSE)
for (Y in as.integer(a[1]):as.integer(a[2])) {
  files <- setNames(file.path(dirs, sprintf("%d.parquet", Y)), ths)
  todo <- ths[!file.exists(files)]; if (!length(todo)) next
  bins <- load_bins(max(1970L, Y - 30L), Y - 1L) |> filter(station %in% st$station)
  stopifnot(max(bins$year) < Y)
  # Stations as they looked at the start of year Y.
  full <- bins |> filter(year >= Y - 15L) |> group_by(station, year) |> summarise(d = sum(n), .groups = "drop") |> filter(d >= 330)
  ok <- full |> group_by(station) |> summarise(k = n(), last = max(year)) |> filter(k >= 10, last == Y - 1L)
  use <- st |> filter(station %in% ok$station)
  for (th in todo) {
    t0 <- Sys.time(); wet <- THRESHOLDS[[th]]; f <- files[[th]]
    m <- fit_rain(training_table(bins |> filter(station %in% full$station), st, wet))
    p <- predict_rain(m, use, Y - 1L)
    b <- baseline_rain(bins |> filter(station %in% use$station), wet) |> rename(p_base = p, se_base = se)
    p |> inner_join(b, by = c("station", "bin")) |> mutate(year = Y, trained_through = max(bins$year)) |> write_parquet(paste0(f, ".part"))
    file.rename(paste0(f, ".part"), f)
    cat(Y, th, nrow(use), "stations", round(as.numeric(Sys.time() - t0, units = "secs")), "s\n"); rm(m, p, b); invisible(gc())
  }
  rm(bins); invisible(gc())
}
