-- Un contrat par ligne, avec ce que la page 2 lit de ses passages : nombre, coût, verdicts du
-- premier et du dernier passage, et l'indicateur « clos par décision ». Toute la page se calcule
-- sur ce fait, au grain du contrat : un taux « au premier passage » a pour effectif des contrats,
-- pas des passages.
with passages as (
    select * from {{ ref('stg_evaluations') }} where contrat is not null
),

par_contrat as (
    select
        contrat,
        count(*) as nb_passages,
        sum(cout_m) as cout_evaluation_m
    from passages
    group by contrat
),

premier as (
    select contrat, verdict as verdict_premier
    from passages
    where passage = 1
),

dernier as (
    -- Dernier passage = rang maximal, jamais dernier jour (même jour fréquent). QUALIFY filtre
    -- sur le résultat de la fonction de fenêtre, comme WHERE sur une colonne : on garde, dans
    -- chaque contrat, la ligne de rang le plus élevé. Les rangs NULL (session disparue de
    -- l'export) sont écartés : leur place dans l'ordre n'est plus connue.
    select contrat, verdict as verdict_dernier
    from passages
    where passage is not null
    qualify row_number() over (partition by contrat order by passage desc) = 1
)

select
    c.contrat,
    c.projet,
    c.ouvert,
    c.statut,
    c.modifications_approx,
    p.contrat is not null as est_evalue,
    -- 0 passage est un vrai zéro (contrat connu, jamais évalué) ; le coût reste NULL : « pas
    -- d'évaluation » n'est pas « évaluation gratuite », et une moyenne ne doit pas l'absorber.
    coalesce(p.nb_passages, 0) as nb_passages,
    p.cout_evaluation_m,
    pr.verdict_premier,
    d.verdict_dernier,
    -- Clos par décision de l'auteur : statut de clôture ET dernier verdict REFUSÉ ; le statut
    -- seul ne le dit pas. « introuvable » et « autre » n'ont pas de statut lisible : exclus.
    coalesce(c.statut in ('accepté', 'refusé', 'abandonné') and d.verdict_dernier = 'REFUSÉ', false)
        as clos_par_decision,
    -- Issue du contrôle de fin de jalon, pour un contrat évalué et non ouvert (NULL sinon) :
    -- source unique de la tuile 2 (fait_synthese) et de la page Contrôle. « indeterminee »
    -- (premier verdict perdu, statut illisible) sort de la base du feu.
    case
        when p.contrat is null or c.statut = 'ouvert' then null
        when pr.verdict_premier = 'ACCEPTÉ' then 'premier_coup'
        when pr.verdict_premier is not null and d.verdict_dernier = 'ACCEPTÉ' then 'apres_correction'
        when d.verdict_dernier <> 'ACCEPTÉ' and c.statut in ('accepté', 'refusé', 'abandonné')
            then 'tranche'
        else 'indeterminee'
    end as issue
from {{ ref('stg_contrats') }} as c
left join par_contrat as p using (contrat)
left join premier as pr using (contrat)
left join dernier as d using (contrat)
-- Tri explicite : le Parquet est versionné ; sans ordre fixé, chaque exécution
-- réécrirait un fichier au contenu identique mais aux octets différents.
order by c.contrat
