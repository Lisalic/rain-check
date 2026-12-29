select * from {{ ref('fct_policies') }} where event_on < bought_on + interval '14' day
