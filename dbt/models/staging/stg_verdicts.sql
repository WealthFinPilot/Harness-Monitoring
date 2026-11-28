-- Une ligne par session et verdict de l'évaluateur de jalon, sans identifiant de contrat : les
-- cycles par contrat se lisent dans stg_evaluations (export v2), pas ici.
select session, verdict, nombre
from {{ source('brut', 'verdicts') }}
