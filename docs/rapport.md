# Le rapport

Pages, captures, vocabulaire et limites. Retour au [README](../README.md).

Une question commande le rapport : **que coûtent et que livrent mes assistants IA, et où porter l'effort ?**

Cinq pages y répondent :

| Page | Ce qu'elle dit |
|---|---|
| Synthèse | le mois face au précédent : livrables, exigences, part validée sans l'auteur, investissement ; trois graphiques ; les recommandations de l'auteur |
| Vue d'ensemble | où va la dépense (livrables de projet, outillage, autres travaux) et ce qu'elle livre |
| Consommation | si les échanges avec l'IA s'alourdissent, et ce qui pèse (projets, sous-agents, skills) |
| Garde-fous | quand l'IA est arrêtée ou doit demander l'accord de l'auteur, et ce qu'il répond |
| Détail | un projet, par clic droit puis « Extraire » |

*Données arrêtées au 2026-12-26. Montants en dollars : équivalent au tarif de l'API, pas une facture.*

## Synthèse : ce que coûte et livre le mois

![Page Synthèse : 41 livrables terminés en décembre, 81 % validés sans mon arbitrage, trois graphiques et quatre recommandations](../assets/rapport-synthese.png)

## Vue d'ensemble : ce que finance la dépense

![Page Vue d'ensemble : les livrables de projet portent 56 % de la dépense, 264 $ par semaine en moyenne](../assets/rapport-vue-ensemble.png)

## Consommation : quels projets pèsent le plus

![Page Consommation : le coût d'une requête monte de 19 % en décembre ; quatre projets portent 81 % de la dépense](../assets/rapport-consommation.png)

## Les mots du rapport

Le rapport s'adresse à un lecteur qui ne connaît pas l'outil. Il emploie donc ses propres mots, un seul par
notion ; les autres fiches gardent ceux des données :

| Dans le rapport | Dans les données et le code |
|---|---|
| livrable | jalon de travail encadré par un contrat, ou page du site livrée sans contrat |
| exigence | critère d'acceptation du contrat |
| validé sans mon arbitrage | accepté par l'évaluateur (un sous-agent qui n'a pas produit le travail), au premier passage ou après correction |
| garde-fou | hook qui bloque, avertit ou demande une confirmation (barrière) |
| texte lu au démarrage | préfixe envoyé au premier appel d'une session |
| requête | appel à l'API |
| réflexion poussée | niveau d'effort supérieur à `high` |

Le harness calcule la statistique ; ce projet recalcule les mesures depuis les données de base, les recoupe
avec celles du harness, et les donne à lire. Les recommandations sont celles de l'auteur
(`dbt/seeds/recommandations.csv`) ; le chiffre qui accompagne chacune est calculé.

## Limites et suite

- Le coût par critère compare des jalons dont les critères n'ont pas tous le même poids : il se lit en
  médiane, avec son intervalle, jamais jalon par jalon.
- La part validée ne dit rien des livrables clos sans vérification. En décembre, les compter comme non validés
  la ferait passer sous l'objectif.
- « Sans arbitrage » ne veut pas dire « sans intervention » : l'auteur échange avec l'IA pendant le travail.
- L'outillage est un investissement récent : son coût se lit déjà, son effet pas encore. Il se jugera sur le coût
  médian d'un livrable et sur la part validée sans son arbitrage, dans les prochains mois.
- Le coût d'un skill n'existe pas dans l'export : les skills se comparent en appels.
- L'entretien du harness (plafond de 2 % du coût mensuel) se juge sur un mois clos : pas encore jugé.
- Une seule source (Claude Code) : la dimension `agent_code` existe dès le staging, mais aucune comparaison
  entre agents de code n'est faite.
- Un projet renommé est regroupé sous son nom actuel quand ses contrats le prouvent
  (`stg_projets_renommes`) ; renommé sans contrat, il reste sur deux lignes.
