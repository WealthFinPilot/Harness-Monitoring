-- Le coût réparti sur les contrats et celui des sessions sans jalon font le total des sessions, à
-- 0,01 $ près : aucune session n'est perdue ni comptée deux fois.
with t as (
    select
        (select coalesce(sum(usd_reparti), 0) from {{ ref('fait_contrats') }}) as contrats,
        (select coalesce(sum(usd_total), 0) from {{ ref('fait_sessions') }} where hors_jalon) as hors,
        (select coalesce(sum(usd_total), 0) from {{ ref('fait_sessions') }}) as total
)

select * from t where abs(contrats + hors - total) > 0.01
