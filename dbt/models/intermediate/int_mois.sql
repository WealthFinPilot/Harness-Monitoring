-- Mois en cours et mois précédent côte à côte, une seule ligne, partagée par les cartes et les
-- titres : dépense, part de l'outillage, livrables terminés, exigences par livrable.
with m as (
    select * from {{ ref('dim_maintenant') }}
),

mesures as (
    select
        max(case when f.mois = m.mois_courant and f.mesure = 'outillage' then f.valeur end) as outillage,
        max(case when f.mois = m.mois_clos and f.mesure = 'outillage' then f.valeur end) as outillage_avant,
        max(case when f.mois = m.mois_courant and f.mesure = 'total' then f.valeur end) as total,
        max(case when f.mois = m.mois_clos and f.mesure = 'total' then f.valeur end) as total_avant
    from {{ ref('fait_mois') }} as f
    cross join m
),

-- Les pages du site comptent dans les volumes ; sans exigence écrite, elles n'entrent pas dans la
-- médiane (median ignore les valeurs absentes).
livrables as (
    select
        count(*) filter (where c.mois_clos = m.mois_courant) as livrables,
        count(*) filter (where c.mois_clos = m.mois_clos) as livrables_avant,
        count(*) filter (where c.mois_clos = m.mois_courant and c.est_page) as pages,
        median(c.criteres) filter (where c.mois_clos = m.mois_courant) as exigences,
        median(c.criteres) filter (where c.mois_clos = m.mois_clos) as exigences_avant
    from {{ ref('fait_contrats') }} as c
    cross join m
    where c.statut = 'accepté'
)

select
    m.mois_courant,
    m.mois_clos,
    m.mois_courant_nom,
    m.mois_clos_nom,
    {{ majuscule('m.mois_courant_nom') }} as mois_courant_titre,
    {{ majuscule('m.mois_clos_nom') }} as mois_clos_titre,
    m.fenetre_semaines,
    x.*,
    l.*
from m
cross join mesures as x
cross join livrables as l
