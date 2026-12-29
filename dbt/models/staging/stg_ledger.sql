select policy_id, kind, cast("at" as date) as entered_on, cents from {{ lake('app/ledger') }}
