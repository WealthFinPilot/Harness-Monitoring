-- Les trois postes des semaines closes font le montant des sessions de ces semaines, à 0,01 $
-- près : chaque dollar a un poste et un seul.
with t as (
    select
        (select coalesce(sum(usd), 0) from {{ ref('fait_semaine_poste') }}) as postes,
        (select coalesce(sum(s.usd_total), 0) from {{ ref('fait_sessions') }} as s
         cross join {{ ref('dim_maintenant') }} as m where s.jour <= m.fenetre_fin) as sessions
)

select * from t where abs(postes - sessions) > 0.01
