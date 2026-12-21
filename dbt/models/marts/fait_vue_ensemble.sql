-- Vue d'ensemble : une seule ligne, les nombres des cartes et la phrase de titre. La page décrit,
-- elle ne juge pas : ni feu, ni cible.
--
-- Médianes calculées ici, jamais en DAX : elles ne réagissent à aucun filtre du rapport. La
-- distribution des sessions est asymétrique (quelques très grosses sessions), donc la moyenne
-- dépasse la session courante ; elle est donnée à côté pour montrer l'écart.
with sessions as (
    select
        count(*) as sessions,
        coalesce(sum(cout_total_m), 0) as conso_cumulee_m,
        median(cout_total_m) as mediane_session_m,
        avg(cout_total_m) as moyenne_session_m,
        coalesce(sum(cout_sous_agents_m), 0) as conso_sous_agents_m
    from {{ ref('fait_cout_sessions') }}
),

semaines as (
    -- Semaines closes et entièrement couvertes : une semaine partielle tirerait la médiane vers le bas.
    select count(*) as semaines_closes, median(conso_m) as mediane_semaine_m
    from {{ ref('fait_vue_semaine') }}
    where not partielle
),

attribution as (
    -- Part de la consommation de la période hors des projets qui ont livré un jalon accepté :
    -- affichée à côté du coût par jalon, qui ne la divise pas.
    select sum(jalons_acceptes) as jalons_acceptes,
           sum(conso_m) - sum(conso_attribuee_m) as conso_non_attribuee_m
    from {{ ref('fait_vue_semaine') }}
),

biblio as (
    select cast(coalesce(sum(lancements), 0) as bigint) as consultations, coalesce(sum(cout_m), 0) as conso_bibliothecaire_m
    from {{ ref('fait_cout_sous_agents') }}
    where type_sous_agent = 'bibliothecaire'
)

select
    m.periode_debut,
    m.maintenant,
    s.sessions,
    s.conso_cumulee_m,
    s.mediane_session_m,
    s.moyenne_session_m,
    w.semaines_closes,
    w.mediane_semaine_m,
    s.conso_sous_agents_m,
    b.consultations,
    b.conso_bibliothecaire_m,
    b.conso_bibliothecaire_m / nullif(s.conso_sous_agents_m, 0) as part_bibliothecaire,
    -- NULL quand l'historique de la base n'a pas été lu à l'export : la carte le dit, sans zéro.
    e.notes as pages_creees,
    cast(a.jalons_acceptes as bigint) as jalons_acceptes,
    a.conso_non_attribuee_m,
    a.conso_non_attribuee_m / nullif(s.conso_cumulee_m, 0) as part_non_attribuee,
    'Le harness a consommé ' || {{ fr('s.conso_cumulee_m', 1) }} || ' M en ' || s.sessions || ' sessions : '
        || {{ fr('s.mediane_session_m', 1) }} || ' M pour une session typique'
        || case when w.mediane_semaine_m is null then '.'
                else ', ' || {{ fr('w.mediane_semaine_m', 1) }} || ' M pour une semaine typique.' end as phrase
from sessions as s
cross join semaines as w
cross join biblio as b
cross join attribution as a
cross join {{ ref('dim_maintenant') }} as m
cross join {{ ref('stg_export') }} as e
