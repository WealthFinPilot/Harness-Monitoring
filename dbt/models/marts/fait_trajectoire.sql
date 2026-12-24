-- Trajectoire des jalons de projet terminés (pages comprises) : à la fin de chaque semaine close à
-- partir de S44, combien sont terminés et combien ils ont coûté, en cumul. Une courbe qui
-- s'aplatit dit que chaque jalon coûte plus cher.
with semaines as (
    select distinct debut_semaine, semaine_iso, semaine_courte
    from {{ ref('fait_semaine_poste') }}
    where dans_vues
),

par_semaine as (
    select
        s.debut_semaine,
        s.semaine_iso,
        s.semaine_courte,
        count(c.contrat) as jalons,
        count(c.contrat) filter (where c.est_page) as pages,
        coalesce(sum(c.usd_reparti), 0) as usd
    from semaines as s
    left join {{ ref('fait_contrats') }} as c
        on c.semaine_clos = s.semaine_iso and c.est_jalon_projet and c.cout_complet
    group by all
)

select
    debut_semaine,
    semaine_iso,
    semaine_courte,
    jalons,
    pages,
    usd,
    sum(jalons) over (order by debut_semaine) as jalons_cumules,
    sum(pages) over (order by debut_semaine) as pages_cumulees,
    sum(usd) over (order by debut_semaine) as usd_cumule
from par_semaine
order by debut_semaine
