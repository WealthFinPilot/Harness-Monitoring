# Méthode des feux de la page de synthèse

Décidée le 2026-12-05 avec l'auteur, à l'ouverture du jalon 4. Les valeurs des poids changeront ;
la méthode, non.

## Principe

- Chaque indicateur n'a qu'un poids : sa cible. On l'ajuste au fil de l'amélioration continue,
  sans toucher à l'algorithme.
- Les limites du feu se calculent selon l'effectif, comme sur une carte de contrôle : peu de
  données, limites larges ; beaucoup de données, limites serrées.
- Pour une proportion ou un compte, on calcule la probabilité d'observer un écart au moins aussi
  grand si la cible était tenue : loi binomiale exacte pour une proportion, loi de Poisson exacte
  pour un compte rapporté à une exposition.
- Orange sous 2,5 % de probabilité (≈ limite de surveillance à 2 σ), rouge sous 0,15 %
  (≈ limite d'action à 3 σ). Ces deux constantes appartiennent à la méthode, ce ne sont pas des
  poids.
- La loi exacte reste valable pour un effectif de 1 et pour une cible proche de 100 %, là où
  l'approximation normale de la carte p échoue.
- Vert veut dire « rien d'anormal détectable », pas « bon » : chaque tuile affiche son effectif.
- Gris veut dire « non mesurable » : il n'est jamais affiché comme vert.

## Le contrôle de fin de jalon : juger une forme, pas un taux

Chaque jalon contrôlé par l'évaluateur finit dans une seule de trois issues : validé du premier
coup, validé après correction, tranché par l'auteur après un refus.

- 100 % de validations du premier coup sur un grand effectif veut dire un évaluateur qui ne
  détecte rien ; sur un seul jalon, c'est le résultat attendu.
- 100 % de jalons tranchés par l'auteur veut dire que le processus est défaillant, quel que soit le
  maillon en cause.
- Un processus sain a une forme : premier coup majoritaire sans être total, validations après
  correction moins nombreuses, arbitrages de l'auteur plus rares encore, présents de temps en
  temps.
- Le bien-fondé d'un refus n'est pas connu (certains portent sur des futilités) : on ne juge donc
  jamais le taux d'arbitrage seul.
- Feu = pire de deux tests :
  - premier coup contre la cible p₀, test bilatéral (trop bas : travail livré insuffisant ; trop
    haut : évaluateur aveugle) ;
  - parmi les refus, validations après correction contre arbitrages, test unilatéral contre 50 %
    (règle de structure, pas un poids).

## Cas de référence

Avec p₀ = 75 % : 1 sur 1 → vert ; 10 sur 10 → vert ; 200 sur 200 → rouge ; 165 sur 200 → orange
(trop haut) ; 135 sur 200 → orange (trop bas). Avec p₀ relevé à 96 % après des années
d'amélioration : 192 sur 200 → vert ; 200 sur 200 → rouge. L'algorithme est le même dans les deux
cas, seul le poids a changé.

## Indicateurs qui ne sont pas des comptes

La consommation hebdomadaire se compare à la médiane des quatre semaines closes précédentes, une
référence qui se déplace d'elle-même. Le seul poids est la tolérance t : orange au-delà de
médiane × (1 + t), rouge au-delà de médiane × (1 + 2t).
