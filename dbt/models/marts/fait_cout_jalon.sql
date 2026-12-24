-- Coût médian d'un jalon de projet sous contrat (pages exclues : pas de contrat), sur N semaines
-- glissantes. Le premier point est la N-ième semaine des vues. Le nombre de jalons accompagne
-- chaque point. Sous `jalons_indice_minimum`, pas de médiane, comme la carte : le dernier point et
-- la carte « coût médian » disent la même chose.
with semaines as (
    select
        debut_semaine,
        semaine_iso,
        semaine_courte,
        row_number() over (order by debut_semaine) as rang
    from {{ ref('fait_trajectoire') }}
)

select
    s.debut_semaine,
    s.semaine_iso,
    s.semaine_courte,
    count(c.contrat) as jalons,
    case when count(c.contrat) >= any_value(r.jalons_indice_minimum) then median(c.usd_reparti) end
        as mediane
from semaines as s
cross join {{ ref('dim_maintenant') }} as m
cross join {{ ref('dim_regles') }} as r
left join {{ ref('fait_contrats') }} as c
    on c.clos between s.debut_semaine - (7 * (m.fenetre_semaines - 1)) * interval 1 day
                  and s.debut_semaine + interval 6 day
   and c.est_jalon_projet and not c.est_page and c.cout_complet
where s.rang >= m.fenetre_semaines
group by s.debut_semaine, s.semaine_iso, s.semaine_courte
order by s.debut_semaine
