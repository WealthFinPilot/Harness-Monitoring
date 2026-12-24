-- Une ligne par session, rôle (principal | sous-agent | interne) et libellé de modèle. Les appels
-- internes (ceux que Claude Code n'écrit pas dans son transcript) n'ont ni appels ni jetons, un
-- montant seulement. La famille est déduite du libellé ; un libellé non reconnu tombe en « autre ».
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
    appels,
    usd
from {{ source('brut', 'modeles') }}
