-- Pareto de la fenêtre active (les N dernières semaines closes, bornes lues dans dim_maintenant),
-- sur trois axes au choix : projets et types de sous-agents en consommation (M), skills en
-- appels. Le classement ne porte jamais sur toute la période : un projet clos ne reste pas en
-- tête parce qu'il a beaucoup consommé autrefois.
--
-- Une ligne par axe et élément. `projet` n'est renseigné que sur l'axe Projets : c'est la clé
-- par laquelle le rapport extrait le détail d'un projet.
with fenetre as (
    select fenetre_debut, fenetre_fin from {{ ref('dim_maintenant') }}
),

valeurs as (
    -- Un projet renommé se cumule sous son nom actuel (dim_projet.projet_actuel).
    select 'Projets' as axe, d.projet_actuel as element, d.projet_actuel as projet,
           sum(s.cout_total_m) as valeur, 'M' as unite
    from fenetre as f, {{ ref('fait_cout_sessions') }} as s
    inner join {{ ref('dim_projet') }} as d on d.projet = s.projet
    where s.jour between f.fenetre_debut and f.fenetre_fin
    group by d.projet_actuel

    union all

    select 'Types de sous-agents', a.type_sous_agent, null, sum(a.cout_m), 'M'
    from {{ ref('fait_cout_sous_agents') }} as a, fenetre as f
    where a.jour between f.fenetre_debut and f.fenetre_fin
    group by a.type_sous_agent

    union all

    select 'Skills', k.skill, null, sum(k.appels), 'appels'
    from {{ ref('fait_skills') }} as k, fenetre as f
    where k.jour between f.fenetre_debut and f.fenetre_fin
    group by k.skill
),

classes as (
    -- Rang par valeur décroissante ; à valeur égale, ordre alphabétique, pour un classement
    -- stable d'une exécution à l'autre. La part cumulée inclut l'élément lui-même.
    select
        *,
        row_number() over (partition by axe order by valeur desc, element) as rang,
        valeur / sum(valeur) over (partition by axe) as part,
        sum(valeur) over (partition by axe order by valeur desc, element
                          rows between unbounded preceding and current row)
            / sum(valeur) over (partition by axe) as part_cumulee
    from valeurs
)

select
    axe,
    element,
    projet,
    valeur,
    unite,
    rang,
    part,
    part_cumulee,
    -- « Fait partie des 80 % » : l'élément est nécessaire pour atteindre 80 %, c'est-à-dire que
    -- la part cumulée AVANT lui est encore sous 80 %.
    part_cumulee - part < 0.8 as dans_80
from classes
order by axe, rang
