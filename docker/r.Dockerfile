# R environment for exploration, models and the report. r2u gives binary CRAN packages.
FROM rocker/r2u:24.04 AS build
RUN install.r mgcv dplyr tidyr readr ggplot2 scales maps arrow duckdb DBI jsonlite evd knitr rmarkdown quarto patchwork testthat httr2
RUN apt-get update -qq && apt-get install -y -qq curl && \
    curl -sLo /tmp/q.deb "https://github.com/quarto-dev/quarto-cli/releases/download/v1.6.42/quarto-1.6.42-linux-$(dpkg --print-architecture).deb" && \
    dpkg -i /tmp/q.deb && rm /tmp/q.deb && rm -rf /var/lib/apt/lists/*
# The reference BLAS made predictions with standard errors about ten times slower.
RUN apt-get update -qq && apt-get install -y -qq libopenblas0-pthread && rm -rf /var/lib/apt/lists/*
# Compilers, static libraries, manuals, a second pandoc and packages that no script loads.
RUN cd /usr/lib/*-linux-gnu && rm -rf ./*.a lapack perl libasan* libtsan* libhwasan* liblsan* libubsan* && \
    ln -sf /opt/quarto/bin/tools/*/pandoc /usr/bin/pandoc && \
    rm -rf /usr/bin/*-linux-gnu-* /usr/lib/gcc /usr/libexec/gcc /usr/include /usr/share/perl /usr/share/doc /usr/share/man /usr/share/i18n /usr/share/info \
      /opt/quarto/bin/tools/*/typst /var/lib/apt /var/lib/dpkg /var/cache/* && \
    rm -rf /usr/lib/R/site-library/duckdb /usr/lib/R/site-library/httr2 /usr/lib/R/site-library/BH /usr/lib/R/site-library/*/help /usr/lib/R/site-library/*/doc /usr/lib/R/site-library/*/html /usr/lib/R/site-library/*/include

# One flat layer, so that what was deleted above really takes no space.
FROM scratch
COPY --from=build / /
ENV LC_ALL=en_US.UTF-8 LANG=en_US.UTF-8 TZ=UTC OPENBLAS_NUM_THREADS=2 OMP_NUM_THREADS=2 HOME=/tmp
WORKDIR /work
