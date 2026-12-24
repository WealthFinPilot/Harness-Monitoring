-- Comptes partagés par les cartes et les titres, une seule ligne : mois en cours et mois clos,
-- jalons suivis en défauts, refus corrigés et tranchés depuis le début.
with m as (
    select * from {{ ref('dim_maintenant') }}
),

mesures as (
    select
        max(case when f.mois = m.mois_courant and f.mesure = 'outillage' then f.valeur end) as outillage,
        max(case when f.mois = m.mois_courant and f.mesure = 'defauts_echappes' then f.valeur end) as defauts,
        max(case when f.mois = m.mois_courant and f.mesure = 'defauts_echappes' then f.effectif end) as clos,
        max(case when f.mois = m.mois_courant and f.mesure = 'interventions' then f.valeur end) as interventions,
        max(case when f.mois = m.mois_clos and f.mesure = 'interventions' then f.valeur end) as interventions_clos,
        max(case when f.mois = m.mois_courant and f.mesure = 'total' then f.valeur end) as total,
        max(case when f.mois = m.mois_clos and f.mesure = 'total' then f.valeur end) as total_clos,
        max(case when f.mois = m.mois_courant and f.mesure = 'indice' then f.effectif end) as indice_n,
        max(case when f.mois = m.mois_clos and f.mesure = 'indice' then f.effectif end) as indice_n_clos,
        coalesce(bool_or(f.partiel) filter (where f.mois = m.mois_courant), true) as partiel
    from {{ ref('fait_mois') }} as f
    cross join m
),

suivis as (
    select count(c.contrat) as n
    from m
    left join {{ ref('fait_contrats') }} as c
        on c.mois_clos = m.mois_courant and c.statut = 'accepté' and not c.est_page
        and c.defauts_echappes is not null
),

issues as (
    select
        count(*) filter (where issue = 'apres_correction') as corriges,
        count(*) filter (where issue = 'tranche') as tranches
    from {{ ref('fait_contrats') }}
),

decisions as (
    select
        count(*) filter (where d.mois = m.mois_clos) as closes,
        count(*) filter (where d.mois = m.mois_courant) as courantes
    from {{ ref('stg_decisions') }} as d
    cross join m
),

attente as (
    select
        coalesce(max(case when f.mois = m.mois_clos then f.valeur end), 0) as close,
        coalesce(max(case when f.mois = m.mois_courant then f.valeur end), 0) as courante
    from {{ ref('fait_mois') }} as f
    cross join m
    where f.mesure = 'decisions_en_attente'
)

select
    m.mois_courant_nom,
    m.mois_clos_nom,
    {{ majuscule('m.mois_courant_nom') }} as mois_courant_titre,
    {{ majuscule('m.mois_clos_nom') }} as mois_clos_titre,
    {{ mois_court('m.mois_courant') }} || case when x.partiel then ' (partiel)' else '' end as mois_courant_court,
    case when x.partiel then ', partiel' else '' end as mention_partiel,
    m.fenetre_semaines,
    x.* exclude (partiel),
    s.n as suivis,
    case when s.n = 0 then 'Aucun livrable suivi' when s.n < x.clos then 'Trop peu de recul'
         else 'Déclaré, sans seuil' end as defauts_verdict,
    i.corriges,
    i.tranches,
    d.closes as decisions_closes,
    d.courantes as decisions_courantes,
    cast(a.close as bigint) as attente_close,
    cast(a.courante as bigint) as attente_courante
from m
cross join mesures as x
cross join suivis as s
cross join issues as i
cross join decisions as d
cross join attente as a
