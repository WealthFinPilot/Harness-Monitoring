-- Chaque cas de référence donne le feu attendu. Toute ligne rendue est un échec ; un cas sans feu
-- calculé (sens inconnu) en est un aussi.
select cas, feu, feu_attendu, p_bas, p_haut
from {{ ref('verif_cas_feux') }}
where feu is null or feu <> feu_attendu
