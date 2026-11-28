-- Une ligne par session, rôle (principal | sous-agent) et libellé de modèle, en appels : l'export
-- v1 ne porte pas de coût par modèle. La famille est déduite du libellé par motif ; un libellé non
-- reconnu (« <synthetic> » des transcripts, « ? ») tombe en « autre », compté par la commande
-- `python -m pipeline` plutôt qu'écarté.
select
    session,
    role,
    modele,
    case
        when modele ilike '%opus%' then 'Opus'
        when modele ilike '%sonnet%' then 'Sonnet'
        when modele ilike '%haiku%' then 'Haiku'
        else 'autre'
    end as famille,
    appels
from {{ source('brut', 'modeles') }}
