-- Pages créées dans la base de connaissances, par jour UTC et par type (export v4). C'est un compte
-- d'entrées : la lecture de la base se suit par le sous-agent `bibliothecaire` (stg_sous_agents).
-- Un type vide veut dire « non dit à la création », pas « aucun ».
select
    jour,
    type as type_note,
    notes
from {{ source('brut', 'connaissances') }}
