-- La décision d'une barrière doit figurer parmi les décisions que l'inventaire prête à son hook
-- (`decisions`, séparées par « | ») : sinon la lecture « bloque / demande / signale » de la page
-- serait fausse pour ce hook. string_split découpe la liste, list_contains y cherche la décision.
select b.evenement, b.hook, b.decision, h.decisions
from {{ ref('stg_barrieres') }} as b
join {{ ref('stg_hooks') }} as h using (hook)
where not list_contains(string_split(h.decisions, '|'), b.decision)
