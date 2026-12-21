-- Le cumul de la dernière semaine est le total de la période : une session dont le jour UTC suit la
-- date d'arrêt locale ne doit pas s'en échapper.
select s.cumul_m, v.conso_cumulee_m
from (select max(cumul_m) as cumul_m from {{ ref('fait_vue_semaine') }}) as s
cross join {{ ref('fait_vue_ensemble') }} as v
where abs(s.cumul_m - v.conso_cumulee_m) > 1e-6
