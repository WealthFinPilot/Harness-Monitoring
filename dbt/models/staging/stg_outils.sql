-- Une ligne par session et outil (outils MCP regroupés par serveur par l'exporteur). Hors des
-- marts du jalon 1 ; posé pour que chaque CSV de l'export ait son modèle typé et testé.
select session, outil, appels
from {{ source('brut', 'outils') }}
