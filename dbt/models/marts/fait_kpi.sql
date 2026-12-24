-- Les quatre indicateurs de la Vue d'ensemble, sur la dernière fenêtre de N semaines closes
-- (`apres`) et la précédente (`avant`), une ligne par fenêtre. Une fenêtre qui commence avant le
-- premier jour mesuré n'est pas couverte : ses valeurs sont vides, jamais calculées sur moins.
with fenetres as (
    select 'apres' as fenetre, fenetre_debut as debut, fenetre_fin as fin, fenetre_semaines,
           periode_debut
    from {{ ref('dim_maintenant') }}
    union all
    select 'avant', precedente_debut, precedente_fin, fenetre_semaines, periode_debut
    from {{ ref('dim_maintenant') }}
),

depense as (
    select
        f.fenetre,
        sum(s.usd) as total,
        coalesce(sum(s.usd) filter (where s.poste = 'jalons'), 0) as jalons,
        sum(s.usd_pages) as pages,
        coalesce(sum(s.usd) filter (where s.poste = 'outillage'), 0) as outillage,
        coalesce(sum(s.usd) filter (where s.poste = 'sans'), 0) as sans
    from fenetres as f
    join {{ ref('fait_semaine_poste') }} as s on s.debut_semaine between f.debut and f.fin
    group by f.fenetre
),

-- Jalons de projet sous contrat (pages exclues) clos dans la fenêtre, coût entièrement mesuré.
jalons as (
    select f.fenetre, count(c.contrat) as n, median(c.usd_reparti) as mediane
    from fenetres as f
    left join {{ ref('fait_contrats') }} as c
        on c.clos between f.debut and f.fin and c.est_jalon_projet and not c.est_page and c.cout_complet
    group by f.fenetre
)

select
    f.fenetre,
    'S' || strftime(f.debut, '%V') as semaine_debut,
    'S' || strftime(f.fin, '%V') as semaine_fin,
    f.debut >= f.periode_debut as couverte,
    case when couverte then d.total / f.fenetre_semaines end as usd_semaine,
    case when couverte then d.jalons / nullif(d.total, 0) end as part_jalons,
    case when couverte then (d.jalons - d.pages) / nullif(d.total, 0) end as part_jalons_sans_pages,
    case when couverte then d.outillage / nullif(d.total, 0) end as part_outillage,
    case when couverte then d.sans / nullif(d.total, 0) end as part_sans_contrat,
    case when couverte and j.n >= r.jalons_indice_minimum then j.mediane end as mediane_jalon,
    case when couverte then j.n end as jalons
from fenetres as f
cross join {{ ref('dim_regles') }} as r
left join depense as d on d.fenetre = f.fenetre
left join jalons as j on j.fenetre = f.fenetre
order by f.fenetre
