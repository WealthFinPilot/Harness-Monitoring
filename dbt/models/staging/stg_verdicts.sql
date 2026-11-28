-- Une ligne par session et verdict de l'évaluateur de jalon. Sans identifiant de jalon en v1 :
-- les cycles ne sont pas calculables ici (jalon 2, export v2).
select session, verdict, nombre
from {{ source('brut', 'verdicts') }}
