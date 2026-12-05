-- Un hook instrumenté par ligne, avec ce que la page 3 lit pour chacun : ses événements, ses
-- sessions exposées et son taux pour 10 sessions. Partir de l'inventaire (et non des barrières)
-- garde un hook qui ne s'est jamais déclenché, avec 0 : un vrai zéro, puisqu'il était journalisé.
--
-- Session exposée : session dont le jour de début est postérieur ou égal au début de
-- journalisation du hook. Une session en cours, absente de la base, ne compte pas : son
-- événement compte au numérateur, pas au dénominateur, ce qui majore légèrement le taux.
with evenements as (
    select hook, count(*) as evenements
    from {{ ref('stg_barrieres') }}
    group by hook
),

exposees as (
    -- Jointure d'inégalité : chaque hook garde les sessions commencées depuis sa collecte.
    select h.hook, count(s.session) as sessions_exposees
    from {{ ref('stg_hooks') }} as h
    left join {{ ref('stg_sessions') }} as s on s.jour >= h.journalise_depuis
    group by h.hook
)

select
    h.hook,
    h.decisions,
    h.journalise_depuis,
    h.actif,
    coalesce(e.evenements, 0) as evenements,
    x.sessions_exposees,
    -- NULL sans session exposée : un taux sur zéro session n'existe pas, il ne vaut pas 0.
    10.0 * coalesce(e.evenements, 0) / nullif(x.sessions_exposees, 0) as taux_pour_10_sessions
from {{ ref('stg_hooks') }} as h
left join evenements as e using (hook)
left join exposees as x using (hook)
-- Tri explicite : le Parquet est versionné ; sans ordre fixé, chaque exécution
-- réécrirait un fichier au contenu identique mais aux octets différents.
order by h.hook
