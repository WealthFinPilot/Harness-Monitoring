-- Pareto de la fenêtre active (les N dernières semaines closes), sur trois axes : projets et types
-- de sous-agents en dollars, skills en appels (l'export ne porte pas leur coût). Rang par valeur
-- puis nom ; au-delà de `pareto_barres` + 1 éléments, le reste est regroupé en « Autres (n) ».
with fenetre as (
    select fenetre_debut, fenetre_fin from {{ ref('dim_maintenant') }}
),

sessions as (
    select s.session, s.projet_actuel, s.usd_total
    from {{ ref('fait_sessions') }} as s, fenetre as f
    where s.jour between f.fenetre_debut and f.fenetre_fin
),

valeurs as (
    -- Un projet renommé se cumule sous son nom actuel. Les sommes restent en décimal exact là où
    -- la source l'est, pour qu'un classement à égalité ne dépende pas d'un arrondi.
    select 'Projets' as axe, projet_actuel as element, cast(sum(usd_total) as double) as valeur
    from sessions
    group by projet_actuel

    union all

    select 'Sous-agents', a.type_sous_agent, cast(sum(a.usd) as double)
    from {{ ref('stg_sous_agents') }} as a
    join sessions as s on s.session = a.session
    group by a.type_sous_agent

    union all

    select 'Skills', k.skill, cast(sum(k.appels) as double)
    from {{ ref('stg_skills') }} as k
    join sessions as s on s.session = k.session
    group by k.skill
),

classes as (
    select
        *,
        row_number() over (partition by axe order by round(valeur, 6) desc, element) as rang_complet,
        count(*) over (partition by axe) as elements
    from valeurs
),

affiches as (
    select
        c.axe,
        case when c.elements > r.pareto_barres + 1 and c.rang_complet > r.pareto_barres
             then r.pareto_barres + 1 else c.rang_complet end as rang,
        case when c.elements > r.pareto_barres + 1 and c.rang_complet > r.pareto_barres
             then 'Autres (' || cast(c.elements - r.pareto_barres as bigint) || ')'
             else c.element end as element,
        c.valeur,
        c.elements
    from classes as c
    cross join {{ ref('dim_regles') }} as r
),

barres as (
    select axe, rang, element, sum(valeur) as valeur, any_value(elements) as elements
    from affiches
    group by axe, rang, element
),

cumuls as (
    select
        *,
        valeur / nullif(sum(valeur) over (partition by axe), 0) as part,
        sum(valeur) over (partition by axe order by rang)
            / nullif(sum(valeur) over (partition by axe), 0) as part_cumulee
    from barres
)

select
    c.axe,
    c.rang,
    c.element,
    -- Libellé court sous la barre : sans préfixe de plugin, coupé à 17 caractères.
    case when length(split_part(c.element, ':', -1)) <= 17 then split_part(c.element, ':', -1)
         else substr(split_part(c.element, ':', -1), 1, 16) || '…' end as libelle,
    -- Projet à extraire par clic droit (axe Projets seulement, hors « Autres »).
    case when c.axe = 'Projets' and p.projet is not null then c.element end as projet,
    c.valeur,
    case c.axe when 'Skills' then 'appels' else '$' end as unite,
    case when c.axe = 'Skills' then {{ fr('c.valeur') }} || ' appel' || case when c.valeur > 1 then 's' else '' end
         else {{ usd('c.valeur') }} end as valeur_texte,
    c.part,
    c.part_cumulee,
    -- Fait partie des 80 % : la part cumulée AVANT lui est encore sous le repère.
    c.part_cumulee - c.part < r.pareto_repere - 1e-9 as dans_80,
    c.axe = 'Projets' and coalesce(p.est_outillage, false) as est_outillage,
    r.pareto_repere as repere,
    c.elements
from cumuls as c
cross join {{ ref('dim_regles') }} as r
left join {{ ref('dim_projet') }} as p on c.axe = 'Projets' and p.projet = c.element
order by c.axe, c.rang
