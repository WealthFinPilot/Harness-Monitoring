-- Une ligne par session et skill invoqué. Hors des marts du jalon 1 ; posé pour que chaque CSV
-- de l'export ait son modèle typé et testé.
select session, skill, appels
from {{ source('brut', 'skills') }}
