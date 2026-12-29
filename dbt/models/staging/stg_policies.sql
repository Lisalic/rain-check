select id as policy_id, cast(bought as date) as bought_on, cast(event_date as date) as event_on, station, region, threshold_tenths, payout_cents, premium_cents,
       p as rain_probability, model, assumptions, demo = 1 as is_demo
from {{ lake('app/policies') }}
