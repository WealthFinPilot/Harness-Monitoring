-- La page Barrières compte chaque événement une fois, et chaque demande tombe dans une réponse
-- (acceptée, refusée ou inconnue) : un hook absent de l'inventaire ou une réponse d'un nouveau
-- type disparaîtrait des totaux sans erreur. Rend une ligne si l'une des deux égalités manque.
with source as (
    select
        count(*) as evenements,
        count(*) filter (where decision = 'demande') as demandes
    from {{ ref('stg_barrieres') }}
),

page as (
    select
        coalesce(sum(declenchements), 0) as evenements,
        coalesce(sum(connues + inconnues), 0) as demandes
    from {{ ref('fait_barrieres_hooks') }}
)

select s.evenements, p.evenements as evenements_page, s.demandes, p.demandes as demandes_page
from source as s
cross join page as p
where s.evenements <> p.evenements or s.demandes <> p.demandes
