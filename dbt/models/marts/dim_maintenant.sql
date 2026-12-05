-- « Maintenant » : la date d'arrêt des données (genere_le de l'export), une seule ligne. C'est la
-- seule référence de temps du projet : aucun modèle ni aucune mesure ne lit la date du jour, si
-- bien qu'un rapport ouvert un mois après l'export rend les mêmes feux que le jour de l'export.
--
-- Semaine close : semaine ISO dont le dimanche précède Maintenant. La semaine de Maintenant n'est
-- jamais close (l'export a pu partir en cours de journée). Le dimanche qui précède Maintenant
-- s'obtient en reculant d'autant de jours que le rang ISO du jour (lundi = 1 … dimanche = 7).
with reglage as (
    select cast(valeur as integer) as fenetre_semaines
    from {{ ref('reglage_feux') }}
    where cle = 'fenetre_semaines'
),

base as (
    select
        e.genere_le as maintenant,
        e.periode_debut,
        e.barrieres_depuis,
        cast(e.genere_le - isodow(e.genere_le) * interval 1 day as date) as derniere_close_fin,
        r.fenetre_semaines
    from {{ ref('stg_export') }} as e
    cross join reglage as r
)

select
    maintenant,
    strftime(maintenant, '%G-W%V') as semaine_maintenant,
    strftime(derniere_close_fin, '%G-W%V') as derniere_semaine_close,
    cast(derniere_close_fin - interval 6 day as date) as derniere_close_debut,
    derniere_close_fin,
    -- Fenêtre active : les N dernières semaines closes (N lu dans le réglage), du lundi de la
    -- plus ancienne au dimanche de la plus récente.
    cast(derniere_close_fin - (7 * fenetre_semaines - 1) * interval 1 day as date) as fenetre_debut,
    derniere_close_fin as fenetre_fin,
    fenetre_semaines,
    periode_debut,
    barrieres_depuis
from base
