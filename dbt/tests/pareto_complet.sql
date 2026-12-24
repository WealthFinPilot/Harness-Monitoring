-- Chaque axe du Pareto cumule jusqu'à 100 %.
select axe, max(part_cumulee) as cumul
from {{ ref('fait_pareto') }}
group by axe
having abs(max(part_cumulee) - 1) > 1e-9
