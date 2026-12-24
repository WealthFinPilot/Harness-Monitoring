-- Une ligne par pseudonyme de projet ayant au moins une session, un contrat ou une barrière. Un
-- projet peut n'avoir que des contrats (dossier renommé) ou que des barrières (session en cours) :
-- sans l'union, ces lignes n'auraient pas de projet à l'écran.
with projets as (
    select projet from {{ ref('stg_sessions') }}
    union
    select projet from {{ ref('stg_contrats') }}
    union
    select projet from {{ ref('stg_barrieres') }}
)

select
    p.projet,
    -- Nom sous lequel le projet est regroupé et affiché : son nom actuel s'il a été renommé.
    coalesce(r.projet_actuel, p.projet) as projet_actuel,
    p.projet in ('{{ var("projets_outillage") | join("', '") }}') as est_outillage
from projets as p
left join {{ ref('stg_projets_renommes') }} as r on r.projet = p.projet
-- Tri explicite : le Parquet est versionné ; sans ordre fixé, chaque exécution réécrirait un
-- fichier au contenu identique mais aux octets différents.
order by p.projet
