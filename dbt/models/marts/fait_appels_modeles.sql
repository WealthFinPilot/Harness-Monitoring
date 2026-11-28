-- Appels par session, rôle et modèle, avec la famille (Opus, Sonnet, Haiku, autre). En appels et
-- non en coût : l'export v1 ne ventile pas le coût par modèle (demande notée pour l'export v2).
-- Projet et jour recopiés de la session, pour l'étoile.
select
    m.session,
    s.projet,
    s.jour,
    m.role,
    m.famille,
    m.modele,
    m.appels
from {{ ref('stg_modeles') }} as m
inner join {{ ref('stg_sessions') }} as s using (session)
-- Tri explicite : le Parquet est versionné ; sans ordre fixé, chaque exécution
-- réécrirait un fichier au contenu identique mais aux octets différents.
order by m.session, m.role, m.modele
