select p.*, s.outcome, s.settled_on, s.rain_tenths, coalesce(s.amount_cents, 0) as amount_cents, p.payout_cents * p.rain_probability as expected_payout_cents,
       coalesce(l.balance_cents, 0) as ledger_balance_cents
from {{ ref('stg_policies') }} p
left join {{ ref('stg_settlements') }} s on s.policy_id = p.policy_id
left join (select policy_id, sum(cents) as balance_cents from {{ ref('stg_ledger') }} group by 1) l on l.policy_id = p.policy_id
