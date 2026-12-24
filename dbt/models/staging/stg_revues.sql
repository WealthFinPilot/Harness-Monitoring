-- La page du harness (decider.py), une ligne par mois et mesure. `valeur` vide : non mesurable,
-- jamais zéro. `changement` vide : rien à comparer (premier mois, ou mesure non testée).
select
    mois,
    partiel = 'oui' as partiel,
    mesure,
    valeur,
    bas,
    haut,
    effectif,
    case changement when 'oui' then true when 'non' then false end as changement
from {{ source('brut', 'revues') }}
