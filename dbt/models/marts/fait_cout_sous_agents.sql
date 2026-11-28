-- Coût par session et type de sous-agent. Projet et jour recopiés de la session : le fait se
-- relie directement aux dimensions projet et calendrier (étoile), sans relation vers
-- fait_cout_sessions, qui ferait un flocon entre deux faits.
select
    sa.session,
    s.projet,
    s.jour,
    sa.type_sous_agent,
    sa.lancements,
    sa.cout_m
from {{ ref('stg_sous_agents') }} as sa
inner join {{ ref('stg_sessions') }} as s using (session)
-- Tri explicite : le Parquet est versionné ; sans ordre fixé, chaque exécution
-- réécrirait un fichier au contenu identique mais aux octets différents.
order by sa.session, sa.type_sous_agent
