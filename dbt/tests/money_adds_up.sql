-- Premiums in, minus payouts and refunds, must equal the ledger, policy by policy.
select * from {{ ref('fct_policies') }}
where ledger_balance_cents <> premium_cents - (case when outcome in ('paid', 'refunded') then amount_cents else 0 end)
