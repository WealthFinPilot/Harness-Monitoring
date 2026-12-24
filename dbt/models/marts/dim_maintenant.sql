-- Une seule ligne, seule référence de temps du projet : la date d'arrêt des données (genere_le).
-- Aucun modèle ni aucune mesure ne lit la date du jour : un rapport ouvert un mois après l'export
-- dit la même chose que le jour de l'export.
--
-- Semaine close : semaine ISO dont le dimanche précède l'arrêt. Ce dimanche s'obtient en reculant
-- d'autant de jours que le rang ISO du jour (lundi = 1 … dimanche = 7). Mois clos : le mois civil
-- qui précède celui de l'arrêt.
with reglage as (
    select cast(valeur as integer) as n
    from {{ ref('reglage_feux') }}
    where cle = 'fenetre_semaines'
),

base as (
    select
        e.genere_le as maintenant,
        e.periode_debut,
        e.barrieres_depuis,
        cast(e.genere_le - isodow(e.genere_le) * interval 1 day as date) as derniere_close_fin,
        strftime(e.genere_le, '%Y-%m') as mois_courant,
        strftime(date_trunc('month', e.genere_le) - interval 1 day, '%Y-%m') as mois_clos,
        r.n as fenetre_semaines
    from {{ ref('stg_export') }} as e
    cross join reglage as r
)

select
    maintenant,
    'données arrêtées au ' || strftime(maintenant, '%Y-%m-%d') as arret_texte,
    mois_courant,
    {{ nom_mois('mois_courant') }} as mois_courant_nom,
    mois_clos,
    {{ nom_mois('mois_clos') }} as mois_clos_nom,
    derniere_close_fin,
    -- Fenêtre active : les N dernières semaines closes, du lundi de la plus ancienne au dimanche
    -- de la plus récente ; fenêtre précédente : les N d'avant.
    cast(derniere_close_fin - (7 * fenetre_semaines - 1) * interval 1 day as date) as fenetre_debut,
    derniere_close_fin as fenetre_fin,
    cast(derniere_close_fin - (14 * fenetre_semaines - 1) * interval 1 day as date) as precedente_debut,
    cast(derniere_close_fin - (7 * fenetre_semaines) * interval 1 day as date) as precedente_fin,
    fenetre_semaines,
    periode_debut,
    barrieres_depuis
from base
