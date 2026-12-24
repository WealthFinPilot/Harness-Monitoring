-- Une seule ligne : les seuils des règles, lus dans export.json, et les objectifs de l'auteur, lus
-- dans le seed. Aucun seuil ni objectif n'est écrit ailleurs.
with reglage as (
    select
        max(case when cle = 'controle_cible_sans_arbitrage' then valeur end) as cible_sans_arbitrage,
        max(case when cle = 'plancher_jalons_projet' then valeur end) as plancher_jalons,
        max(case when cle = 'alerte_orange' then valeur end) as alerte_orange,
        max(case when cle = 'alerte_rouge' then valeur end) as alerte_rouge,
        max(case when cle = 'pareto_repere' then valeur end) as pareto_repere,
        max(case when cle = 'pareto_barres' then valeur end) as pareto_barres,
        max(case when cle = 'niveau_intervalle' then valeur end) as niveau_intervalle
    from {{ ref('reglage_feux') }}
)

select
    e.materialite,
    e.plafond_outillage,
    e.plafond_boucle_pct / 100 as plafond_entretien,
    e.demandes_sans_refus,
    e.jalons_indice_minimum,
    r.*
from {{ ref('stg_export') }} as e
cross join reglage as r
