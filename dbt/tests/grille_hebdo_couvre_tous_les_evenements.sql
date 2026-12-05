-- Chaque barrière doit tomber dans une semaine de la grille de collecte de son hook : une
-- barrière hors grille (après la fin de période, par exemple) disparaîtrait de l'évolution
-- hebdomadaire sans erreur. Compare les deux totaux ; rend une ligne s'ils diffèrent.
select b.total as evenements, g.total as dans_la_grille
from (select count(*) as total from {{ ref('fait_barrieres') }}) as b
cross join (select sum(evenements) as total from {{ ref('fait_collecte_semaine') }}) as g
where b.total <> coalesce(g.total, 0)
