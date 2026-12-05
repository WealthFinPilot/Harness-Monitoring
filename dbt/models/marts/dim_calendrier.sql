-- Dimension calendrier : un jour par ligne, du premier jour mesuré (var debut_mesure) au dernier
-- jour de session, de passage de l'évaluateur ou de barrière (un passage ou une barrière peut
-- tomber après le début de sa session, ou appartenir à une session encore absente de l'export). Bornée à gauche par la règle « rien avant le 2026-10-17 » : l'axe ne montre
-- pas de semaines vides avant la mesure, qui se liraient comme un coût nul.
with bornes as (
    select cast('{{ var("debut_mesure") }}' as date) as debut, max(jour) as fin
    from (
        select jour from {{ ref('stg_sessions') }}
        union all
        select jour from {{ ref('stg_evaluations') }}
        union all
        select jour from {{ ref('stg_barrieres') }}
    )
),

jours as (
    -- generate_series sur des dates rend des TIMESTAMP : retour au type DATE.
    select cast(unnest(generate_series(debut, fin, interval 1 day)) as date) as jour
    from bornes
)

select
    jour,
    strftime(jour, '%G-W%V') as semaine_iso,
    cast(date_trunc('week', jour) as date) as debut_semaine,
    strftime(jour, '%Y-%m') as mois
from jours
-- Tri explicite : le Parquet est versionné ; sans ordre fixé, chaque exécution
-- réécrirait un fichier au contenu identique mais aux octets différents.
order by jour
