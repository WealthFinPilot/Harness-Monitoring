-- Dimension projet du schéma en étoile de Power BI : une ligne par pseudonyme de projet ayant au
-- moins une session ou un contrat. Un projet peut n'avoir que des contrats (dossier renommé,
-- aucune session au journal) : sans l'union, ses contrats n'auraient pas de projet à l'écran.
-- Les faits portent `projet` directement, sans passer par la session : un filtre par projet
-- atteint chaque fait par une seule relation, sans flocon.
with projets as (
    select projet, jour from {{ ref('stg_sessions') }}
    union all
    select projet, null as jour from {{ ref('stg_contrats') }}
)

select
    projet,
    projet = 'harness' as est_harness,
    min(jour) as premiere_session
from projets
group by projet
-- Tri explicite : le Parquet est versionné ; sans ordre fixé, chaque exécution
-- réécrirait un fichier au contenu identique mais aux octets différents.
order by projet
