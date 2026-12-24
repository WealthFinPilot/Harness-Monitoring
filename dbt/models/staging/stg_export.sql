-- Bornes et seuils du dernier export ingéré, une seule ligne. Les seuils des règles sont ceux que
-- le harness publie : le projet les lit ici, il ne les recopie nulle part.
select
    genere_le,
    periode_debut,
    periode_fin,
    barrieres_depuis,
    revue_au,
    -- Pages créées dans la base de connaissances ; NULL si son historique n'a pas été lu à l'export.
    notes,
    plafond_boucle_pct,
    materialite,
    plafond_outillage,
    jalons_premier_passage,
    reussites_minimum,
    demandes_sans_refus,
    decisions_max,
    jalons_indice_minimum
from {{ source('brut', 'export') }}
