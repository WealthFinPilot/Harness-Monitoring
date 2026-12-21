-- Vue d'ensemble : ce qui porte le travail sur TOUTE la période, une ligne par élément. Les types de
-- sous-agents se classent en consommation (M), les skills en appels : l'export ne porte pas de coût
-- par skill. Le classement de la fenêtre active reste dans fait_pareto_fenetre (page Consommation).
with valeurs as (
    select 'Sous-agents' as axe, type_sous_agent as element, sum(cout_m) as valeur, 'M' as unite
    from {{ ref('fait_cout_sous_agents') }}
    group by type_sous_agent
    union all
    select 'Skills', skill, sum(appels), 'appels'
    from {{ ref('fait_skills') }}
    group by skill
)

select
    axe,
    element,
    valeur,
    unite,
    -- À valeur égale, ordre alphabétique : classement stable d'une exécution à l'autre.
    row_number() over (partition by axe order by valeur desc, element) as rang,
    valeur / sum(valeur) over (partition by axe) as part
from valeurs
order by axe, rang
