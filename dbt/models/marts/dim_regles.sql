-- Une seule ligne : les seuils des règles, lus dans export.json, et les objectifs de l'auteur, lus
-- dans le seed. Aucun seuil ni objectif n'est écrit ailleurs.
with reglage as (
    select
        max(case when cle = 'controle_cible_premier_coup' then valeur end) as cible_premier_coup,
        max(case when cle = 'plancher_jalons_projet' then valeur end) as plancher_jalons,
        max(case when cle = 'refus_part_corrigee' then valeur end) as refus_part_corrigee,
        max(case when cle = 'alerte_orange' then valeur end) as alerte_orange,
        max(case when cle = 'alerte_rouge' then valeur end) as alerte_rouge,
        max(case when cle = 'pareto_repere' then valeur end) as pareto_repere,
        max(case when cle = 'pareto_barres' then valeur end) as pareto_barres,
        max(case when cle = 'niveau_intervalle' then valeur end) as niveau_intervalle,
        max(case when cle = 'baisse_detectable' then valeur end) as baisse_detectable
    from {{ ref('reglage_feux') }}
)

select
    e.materialite,
    e.plafond_outillage,
    e.plafond_boucle_pct / 100 as plafond_entretien,
    e.jalons_premier_passage,
    e.reussites_minimum,
    e.demandes_sans_refus,
    e.decisions_max,
    e.jalons_indice_minimum,
    r.*
from {{ ref('stg_export') }} as e
cross join reglage as r
