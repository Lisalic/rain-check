-- How often it rained on insured days against what the price assumed, by model and probability band.
select model, floor(rain_probability * 10) / 10 as band, count(*) as policies, avg(rain_probability) as predicted, avg(case when outcome = 'paid' then 1e0 else 0e0 end) as observed,
       avg((rain_probability - case when outcome = 'paid' then 1e0 else 0e0 end) * (rain_probability - case when outcome = 'paid' then 1e0 else 0e0 end)) as brier
from {{ ref('fct_policies') }} where outcome in ('paid', 'expired') group by 1, 2
