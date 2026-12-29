-- Completeness per settlement station and year. Missing is never treated as dry.
select y.station, y.year, y.days, y.wet_days, y.wet_days * 1e0 / y.days as wet_share,
       1 - y.days * 1e0 / (case when (y.year % 4 = 0 and y.year % 100 <> 0) or y.year % 400 = 0 then 366 else 365 end) as missing_share
from {{ ref('stg_station_year') }} y join {{ ref('dim_stations') }} s on s.station = y.station
