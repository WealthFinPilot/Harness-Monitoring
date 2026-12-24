-- Une ligne par passage de l'évaluateur de jalon. Le rang `passage` vient de l'exporteur, calculé
-- sur l'horodatage exact : c'est la seule source fiable de l'ordre, car plusieurs passages d'un
-- contrat tombent souvent le même jour. NULL si le lancement ne nomme aucun contrat, ou si la
-- session a disparu de l'export (rang retiré à l'ingestion).
select
    session,
    contrat,
    passage,
    verdict,
    jour
from {{ source('brut', 'evaluations') }}
