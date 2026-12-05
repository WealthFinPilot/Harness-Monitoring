-- Une ligne par hook et par semaine ISO de collecte, pour l'évolution hebdomadaire de la page 3.
-- La grille part des jours de collecte (du début de journalisation du hook à la fin de la
-- période de l'export), pas des événements. Une semaine de collecte sans déclenchement vaut donc
-- 0, et une semaine d'avant la collecte n'a pas de ligne : elle ne peut pas se lire comme un zéro.
-- `semaine_partielle` marque une semaine dont la collecte ne couvre pas les 7 jours (première
-- semaine d'un hook, semaine de fin d'export) : à ne pas comparer seule à une semaine pleine.
with jours as (
    -- generate_series sur des dates rend des TIMESTAMP : retour au type DATE.
    select h.hook, cast(unnest(generate_series(h.journalise_depuis, e.periode_fin, interval 1 day)) as date) as jour
    from {{ ref('stg_hooks') }} as h
    cross join {{ ref('stg_export') }} as e
),

grille as (
    select
        hook,
        strftime(jour, '%G-W%V') as semaine_iso,
        cast(date_trunc('week', jour) as date) as debut_semaine,
        count(*) as jours_collectes
    from jours
    group by all
),

evenements as (
    select hook, semaine_iso, count(*) as evenements
    from {{ ref('stg_barrieres') }}
    group by all
)

select
    g.hook,
    g.semaine_iso,
    g.debut_semaine,
    g.jours_collectes,
    g.jours_collectes < 7 as semaine_partielle,
    coalesce(e.evenements, 0) as evenements
from grille as g
left join evenements as e using (hook, semaine_iso)
-- Tri explicite : le Parquet est versionné ; sans ordre fixé, chaque exécution
-- réécrirait un fichier au contenu identique mais aux octets différents.
order by g.hook, g.debut_semaine
