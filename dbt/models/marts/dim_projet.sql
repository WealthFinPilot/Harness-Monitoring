-- Dimension projet du schéma en étoile de Power BI : une ligne par pseudonyme de projet ayant au
-- moins une session, un contrat ou une barrière. Un projet peut n'avoir que des contrats (dossier
-- renommé, aucune session au journal) ou que des barrières (session en cours) : sans l'union,
-- ces lignes n'auraient pas de projet à l'écran.
-- Les faits portent `projet` directement, sans passer par la session : un filtre par projet
-- atteint chaque fait par une seule relation, sans flocon.
with projets as (
    select projet, jour from {{ ref('stg_sessions') }}
    union all
    select projet, null as jour from {{ ref('stg_contrats') }}
    union all
    select projet, null as jour from {{ ref('stg_barrieres') }}
)

select
    p.projet,
    -- Nom sous lequel le projet est regroupé et affiché : son nom actuel s'il a été renommé, son
    -- propre pseudonyme sinon. `projet` garde le pseudonyme de l'export : c'est la clé des faits.
    coalesce(any_value(r.projet_actuel), p.projet) as projet_actuel,
    p.projet = 'harness' as est_harness,
    min(p.jour) as premiere_session
from projets as p
left join {{ ref('stg_projets_renommes') }} as r on r.projet = p.projet
group by p.projet
-- Tri explicite : le Parquet est versionné ; sans ordre fixé, chaque exécution
-- réécrirait un fichier au contenu identique mais aux octets différents.
order by p.projet
