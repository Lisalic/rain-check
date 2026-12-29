select policy_id, cast(settled as date) as settled_on, outcome, station_used, rain_tenths, source_version, amount_cents from {{ lake('app/settlements') }}
