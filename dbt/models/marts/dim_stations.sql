select s.station, s.name, s.state, s.region, s.lat, s.lon, s.elev as elevation_m, s.first_year, s.last_year, s.full_years
from {{ lake('stations') }} s
