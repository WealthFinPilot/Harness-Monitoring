-- Bornes du dernier export ingéré, une seule ligne. `periode_fin` ferme la collecte des barrières :
-- une semaine sans événement avant cette date vaut zéro, une semaine après n'existe pas.
select
    genere_le,
    periode_debut,
    periode_fin,
    barrieres_depuis,
    -- Pages créées dans la base de connaissances ; NULL si son historique n'a pas été lu à l'export.
    notes
from {{ source('brut', 'export') }}
