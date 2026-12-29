select station, cast(year as integer) as year, cast(days as integer) as days, cast(wet_days as integer) as wet_days, max_tenths_mm / 10.0 as max_mm
from {{ lake('station_year', true) }}
