-- Un projet renommé deux fois (A → B → C) laisserait A sous B, un nom lui-même périmé : la somme
-- resterait coupée en deux. Le cas n'existe pas aujourd'hui ; s'il survient, le build échoue ici
-- plutôt que d'afficher un total faux.
select a.projet, a.projet_actuel, b.projet_actuel as projet_suivant
from {{ ref('stg_projets_renommes') }} as a
join {{ ref('stg_projets_renommes') }} as b on b.projet = a.projet_actuel
