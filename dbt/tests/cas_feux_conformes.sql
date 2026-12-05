-- Critère C1 du jalon 4 : chaque cas de référence donne le feu attendu. Toute ligne rendue est un
-- échec ; un cas sans feu calculé (loi ou sens inconnus) en est un aussi.
select cas, feu, feu_attendu, probabilite
from {{ ref('verif_cas_feux') }}
where feu is null or feu <> feu_attendu
