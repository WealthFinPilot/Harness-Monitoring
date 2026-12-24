-- Premier passage du mois en cours, tel que le publie le script (k réussis sur n jalons), jugé
-- contre l'objectif de l'auteur (feu binomial des deux côtés) et comparé au seuil d'alerte du
-- script. `alerte` est une comparaison à un seuil publié, pas la règle R2 : celle-ci dépend aussi
-- du réglage d'effort (hors export) et peut ne rien proposer sous le seuil. Le texte dit donc
-- « sous le seuil du script », jamais que le script alerte. NULL : pas assez de jalons.
with mesure as (
    select
        f.mois,
        f.partiel,
        f.effectif as n,
        cast(round(f.valeur * f.effectif) as bigint) as k
    from {{ ref('dim_maintenant') }} as m
    left join {{ ref('fait_mois') }} as f on f.mois = m.mois_courant and f.mesure = 'premier_passage'
),

jugee as (
    select
        x.*,
        r.cible_premier_coup as cible,
        r.reussites_minimum,
        r.jalons_premier_passage,
        {{ feu_bilateral('x.k', 'x.n', 'r.cible_premier_coup', 'r.alerte_orange', 'r.alerte_rouge') }} as feu,
        case when x.n >= r.jalons_premier_passage then x.k < r.reussites_minimum end as alerte,
        -- Bornes du feu orange à cet effectif : plus grand k trop bas, plus petit k trop haut.
        list_max(list_filter(range(0, x.n + 1), lambda i:
            {{ binomiale_inf('i', 'x.n', 'r.cible_premier_coup') }} < r.alerte_orange)) as borne_basse,
        list_min(list_filter(range(0, x.n + 1), lambda i:
            {{ binomiale_sup('i', 'x.n', 'r.cible_premier_coup') }} < r.alerte_orange)) as borne_haute
    from mesure as x
    cross join {{ ref('dim_regles') }} as r
)

select
    *,
    coalesce(k || ' sur ' || n, '—') as resultat,
    case
        when feu is null then 'Pas encore jugé'
        when feu = 'vert' then 'Compatible avec l''objectif'
        when k < cible * n then 'Sous l''objectif'
        else 'Au-dessus de l''objectif'
    end
    || case alerte when true then ', sous le seuil du script' when false then ', sans alerte' else '' end as verdict
from jugee
