select region, cast(date_trunc('month', event_on) as date) as month, count(*) as policies, sum(premium_cents) as premium_cents, sum(expected_payout_cents) as expected_cents,
       sum(case when outcome = 'paid' then amount_cents else 0 end) as paid_cents, sum(case when outcome = 'refunded' then amount_cents else 0 end) as refunded_cents
from {{ ref('fct_policies') }} group by 1, 2
