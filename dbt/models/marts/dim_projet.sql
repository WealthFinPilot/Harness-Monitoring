-- Dimension projet du schéma en étoile de Power BI : une ligne par pseudonyme de projet ayant au
-- moins une session. Les faits portent `projet` directement, sans passer par la session : un
-- filtre par projet atteint chaque fait par une seule relation, sans flocon.
select
    projet,
    projet = 'harness' as est_harness,
    min(jour) as premiere_session
from {{ ref('stg_sessions') }}
group by projet
-- Tri explicite : le Parquet est versionné ; sans ordre fixé, chaque exécution
-- réécrirait un fichier au contenu identique mais aux octets différents.
order by projet
