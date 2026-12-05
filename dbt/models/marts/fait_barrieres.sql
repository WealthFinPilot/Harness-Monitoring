-- Un déclenchement de hook par ligne, pour les décomptes par hook, décision, catégorie, projet et
-- jour. `session_connue` distingue la barrière d'une session absente de la base (session en cours
-- au moment de l'export, ou session non rattachée) : elle est comptée, jamais exclue, et la
-- jointure vers les sessions reste une jointure gauche.
select
    b.evenement,
    b.jour,
    b.semaine_iso,
    b.hook,
    b.decision,
    b.categorie,
    b.outil,
    b.agent,
    b.projet,
    b.session,
    s.session is not null as session_connue
from {{ ref('stg_barrieres') }} as b
left join {{ ref('stg_sessions') }} as s using (session)
-- Tri explicite : le Parquet est versionné ; sans ordre fixé, chaque exécution
-- réécrirait un fichier au contenu identique mais aux octets différents.
order by b.jour, b.hook, b.evenement
