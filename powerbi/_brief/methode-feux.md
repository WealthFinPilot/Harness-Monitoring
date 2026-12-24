# Méthode du feu et des bornes du rapport

Décidée le 2026-12-05 avec l'auteur, à l'ouverture du jalon 4. Les valeurs des poids changeront ;
la méthode, non. Le jalon 7 n'en garde qu'un, sur la part des livrables validés sans l'auteur. Il
juge un objectif de l'auteur et ne déclenche aucune décision ; les décisions, leurs seuils et leur
statistique viennent du harness, par l'export.

## Principe

- Chaque indicateur n'a qu'un poids : sa cible. On l'ajuste au fil de l'amélioration continue,
  sans toucher à l'algorithme.
- Les limites du feu se calculent selon l'effectif, comme sur une carte de contrôle : peu de
  données, limites larges ; beaucoup de données, limites serrées.
- On calcule la probabilité d'observer un écart au moins aussi grand si la cible était tenue, par la loi
  binomiale exacte.
- Orange sous 2,5 % de probabilité (≈ limite de surveillance à 2 σ), rouge sous 0,15 %
  (≈ limite d'action à 3 σ). Ces deux constantes appartiennent à la méthode, ce ne sont pas des
  poids.
- La loi exacte reste valable pour un effectif de 1 et pour une cible proche de 100 %, là où
  l'approximation normale de la carte p échoue.
- Vert veut dire « rien d'anormal détectable », pas « bon » : chaque carte affiche son effectif.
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
- Un seul taux suivi, décidé le 2026-12-24 : premier coup et après correction ensemble, parmi les livrables
  vérifiés, contre 75 %. Test bilatéral : trop bas, travail livré insuffisant ; trop haut, évaluateur aveugle,
  orange au plus, jamais rouge.
- Bornes min et max : plus petit et plus grand nombre de validations dont la probabilité, contre l'objectif,
  reste au-dessus du seuil orange. Elles se resserrent quand l'effectif monte.

## Cas de référence

Les cas connus sont dans `dbt/seeds/cas_feux.csv` et rejoués à chaque `dbt build`. Sur 20 jalons et
p₀ = 75 % : 8 → rouge, 10 → orange, 11 → vert, 18 → vert, 19 et 20 → orange. Un seul jalon → vert : aucune
conclusion possible. Avec p₀ relevé à 95 %, 30 sur 30 → vert : le même résultat redevient attendu.

## Feux retirés

Le premier passage seul et la suite donnée aux refus sont réunis dans le taux suivi. Les demandes des barrières et la consommation hebdomadaire n'ont plus de feu non plus : leurs cibles étaient
arbitraires. Le harness propose désormais lui-même, sur des règles écrites, ce qu'il faut changer.
