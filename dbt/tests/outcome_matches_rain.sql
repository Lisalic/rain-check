select * from {{ ref('fct_policies') }}
where (outcome = 'paid' and (rain_tenths is null or rain_tenths < threshold_tenths or amount_cents <> payout_cents))
   or (outcome = 'expired' and (rain_tenths is null or rain_tenths >= threshold_tenths))
   or (outcome = 'refunded' and amount_cents <> premium_cents)
