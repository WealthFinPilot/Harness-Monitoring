-- La synthèse porte exactement les quatre tuiles, chacune avec une action trouvée dans le seed
-- actions_feux : un couple (feu, motif) sans libellé d'action laisserait une tuile muette.
with attendues as (
    select unnest(['consommation', 'controle', 'barrieres', 'entretien']) as tuile
)
select coalesce(a.tuile, s.tuile) as tuile, s.action
from attendues as a
full outer join {{ ref('fait_synthese') }} as s using (tuile)
where a.tuile is null or s.tuile is null or s.action is null
