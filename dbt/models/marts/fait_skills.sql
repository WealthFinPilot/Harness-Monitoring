-- Appels de skills par session, rattachés au projet et au jour de la session. L'export ne porte
-- que des appels, pas de consommation par skill : le Pareto des skills se lit en appels.
-- Jointure interne : une ligne de skill sans session connue n'a ni jour ni projet à afficher.
select
    k.session,
    s.projet,
    s.jour,
    k.skill,
    k.appels
from {{ ref('stg_skills') }} as k
inner join {{ ref('stg_sessions') }} as s using (session)
order by k.session, k.skill
