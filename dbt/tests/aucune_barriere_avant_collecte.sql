-- Une barrière datée d'avant le début de journalisation de son hook contredirait l'inventaire
-- (la règle « aucune donnée avant le début de collecte » affichée sur la page). Rend ces barrières.
select b.evenement, b.hook, b.jour, h.journalise_depuis
from {{ ref('stg_barrieres') }} as b
join {{ ref('stg_hooks') }} as h using (hook)
where b.jour < h.journalise_depuis
