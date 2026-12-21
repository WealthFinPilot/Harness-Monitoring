-- Vue d'ensemble, par semaine ISO : consommation, cumul depuis le premier jour mesuré, pages créées
-- dans la base de connaissances et consultations (lancements du bibliothécaire).
--
-- Rattachement au jour : `genere_le` est un jour local, les jours des CSV sont en UTC. Une session
-- lancée le soir de l'export peut donc porter le lendemain de Maintenant. Elle a bien eu lieu avant
-- l'arrêt des données : elle compte dans la semaine de Maintenant (least), sans quoi le cumul de la
-- dernière semaine serait plus petit que le total.
with m as (
    select * from {{ ref('dim_maintenant') }}
),

semaines as (
    select
        cast(unnest(generate_series(cast(date_trunc('week', m.periode_debut) as date),
                                    cast(date_trunc('week', m.maintenant) as date),
                                    interval 7 day)) as date) as lundi
    from m
),

conso as (
    select date_trunc('week', least(s.jour, m.maintenant)) as lundi, sum(s.cout_total_m) as conso_m,
           count(*) as sessions
    from {{ ref('fait_cout_sessions') }} as s cross join m
    group by 1
),

pages as (
    select date_trunc('week', least(c.jour, m.maintenant)) as lundi, sum(c.notes) as pages
    from {{ ref('stg_connaissances') }} as c cross join m
    group by 1
),

consultations as (
    select date_trunc('week', least(a.jour, m.maintenant)) as lundi, sum(a.lancements) as consultations
    from {{ ref('fait_cout_sous_agents') }} as a cross join m
    where a.type_sous_agent = 'bibliothecaire'
    group by 1
)

select
    strftime(s.lundi, '%G-W%V') as semaine_iso,
    s.lundi as debut_semaine,
    'S' || strftime(s.lundi, '%V') as semaine_courte,
    s.lundi < m.periode_debut or s.lundi + interval 6 day >= m.maintenant as partielle,
    coalesce(k.sessions, 0) as sessions,
    coalesce(k.conso_m, 0) as conso_m,
    sum(coalesce(k.conso_m, 0)) over (order by s.lundi) as cumul_m,
    -- Avant la première page (ou la première consultation), la base n'existait pas : NULL, pas zéro.
    -- Source non lue à l'export (notes NULL) : NULL partout.
    case when e.notes is not null and s.lundi >= (select min(lundi) from pages)
         then cast(coalesce(p.pages, 0) as bigint) end as pages_creees,
    case when s.lundi >= (select min(lundi) from consultations)
         then cast(coalesce(b.consultations, 0) as bigint) end as consultations
from semaines as s
cross join m
cross join {{ ref('stg_export') }} as e
left join conso as k on k.lundi = s.lundi
left join pages as p on p.lundi = s.lundi
left join consultations as b on b.lundi = s.lundi
order by s.lundi
