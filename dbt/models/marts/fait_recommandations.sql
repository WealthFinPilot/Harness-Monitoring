-- Recommandations de l'auteur (seed recommandations, écrites à la main) et le chiffre qui situe
-- chacune : la part de l'élément visé dans son axe du Pareto, ou l'outillage mois contre mois. Le
-- texte ne change que dans le seed ; le chiffre suit les données.
select
    s.rang,
    s.texte,
    case
        when s.axe is null
            then 'Outillage' || chr(160) || ': ' || {{ pct('c.outillage') }} || ' du coût en ' || c.mois_courant_nom || ', '
                 || {{ pct('c.outillage_avant') }} || ' en ' || c.mois_clos_nom
        when p.part is null then 'Hors des premiers postes sur ' || c.fenetre_semaines || ' semaines'
        else {{ pct('p.part') }}
             || case s.axe when 'Projets' then ' de la dépense'
                           when 'Sous-agents' then ' du coût des sous-agents'
                           else ' des utilisations de skills' end
             || ', ' || c.fenetre_semaines || ' dernières semaines'
    end as repere
from {{ ref('recommandations') }} as s
cross join {{ ref('int_mois') }} as c
left join {{ ref('fait_pareto') }} as p on p.axe = s.axe and p.element = s.element
order by s.rang
