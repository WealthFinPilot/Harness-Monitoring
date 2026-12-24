-- Page Détail : montant d'un projet (nom actuel) par mois et part dans le mois. Un mois sans
-- session de ce projet garde sa ligne (« aucune activité »), jamais un zéro muet.
with mois as (
    select distinct mois, partiel, mois_libelle from {{ ref('fait_mois') }}
),

projets as (
    select distinct projet_actuel from {{ ref('dim_projet') }}
),

montants as (
    select projet_actuel, mois, sum(usd_total) as usd
    from {{ ref('fait_sessions') }}
    group by all
),

totaux as (
    select mois, sum(usd) as usd from montants group by mois
)

select
    p.projet_actuel,
    m.mois,
    m.mois_libelle,
    m.partiel,
    x.usd,
    x.usd / nullif(t.usd, 0) as part_du_mois,
    {{ usd('x.usd') }} as usd_texte,
    case when x.usd is null then 'aucune activité'
         else {{ pct('x.usd / nullif(t.usd, 0)', 1) }} || ' du coût du mois' end as detail_texte
from projets as p
cross join mois as m
join totaux as t on t.mois = m.mois
left join montants as x on x.projet_actuel = p.projet_actuel and x.mois = m.mois
order by p.projet_actuel, m.mois
