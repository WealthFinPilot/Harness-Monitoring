# Harness-Monitoring

**Un rapport Power BI qui mesure ce que mes assistants IA coûtent et livrent, pour décider où porter l'effort.**

Retrouver le projet sur mon portfolio : **[Harness-Monitoring](https://sebastienoger.ca/projets/harness-monitoring)**

[![Le rapport en 37 secondes : la synthèse du mois, la dépense par semaine, les projets qui pèsent le plus, puis le détail d'un projet](assets/Harness-monitoring.gif)](https://sebastienoger.ca/projets/harness-monitoring)

**[Ouvrir le rapport interactif](https://sebastienoger.ca/projets/harness-monitoring)** · [Les pages du rapport, une par une](docs/rapport.md)

En décembre 2026, données arrêtées au 26 :

- **41 livrables terminés**, contre 32 en novembre ;
- **81 % validés sans mon arbitrage**, pour un objectif de 75 % (22 des 27 livrables vérifiés).

Du 23 novembre au 20 décembre, les quatre dernières semaines complètes :

- **12,95 $ par livrable**, en médiane.

*Les dollars sont un équivalent au tarif public de l'API, pas une facture.*

## Le problème

Le 20 décembre, j'ai clos quatre pages de mon site, toutes construites avec un assistant IA. La moins chère avait
coûté 5 $, la plus chère 101 $. Sans mesure, je n'aurais vu que quatre pages terminées.

Un procédé industriel qui consomme vingt fois plus d'une pièce à l'autre, on le mesure avant de le corriger. J'ai voulu
la même chose pour mon travail avec l'IA : savoir où part la dépense, ce qu'elle produit, et si le résultat tient sans
que je repasse derrière.

## La solution

J'applique à mon outil de travail la démarche d'un système qualité : des indicateurs, un objectif, une preuve. Cet outil
est mon *harness* : les règles, procédures, agents spécialisés et garde-fous qui encadrent Claude Code, l'assistant de
développement d'Anthropic.

Un livrable suivi par contrat part d'exigences écrites que je valide avant le travail. Un agent qui n'a pas produit le
résultat le vérifie. Quand ça bloque, je tranche.

![Mon environnement de travail en trois boucles animées : le projet, la base de connaissances, la maintenance mensuelle ; à chaque boucle, une décision humaine](assets/planche-maintenance/fr/planche-animee.gif)

*Tout le système. Ce dépôt en est le « Moniteur Power BI », en bas à droite.*

Ce que le rapport montre, sur les quatre dernières semaines complètes :

- **Où va la dépense** : 56 % aux livrables de projet, 28 % à l'outillage, le reste à d'autres travaux.
- **Ce qui pèse** : un seul projet sur onze en prend 38 %.

Et depuis novembre :

- **Ce qui change** : une requête à l'IA coûte 19 % de plus en décembre, au-delà des écarts habituels.
- **Ce qui se discute** : les garde-fous ont demandé mon accord 328 fois, sans aucun refus connu. Faut-il garder toutes
  ces demandes ?

J'en ai tiré quatre recommandations, dont celle de concentrer mes efforts sur le projet le plus coûteux.

## Mon rôle

**Moi** : les questions, le choix des indicateurs et des objectifs, les exigences de chaque étape, le jugement de chaque
page à l'écran, les recommandations. Après la troisième étape, j'ai réorienté le rapport : il servait à vérifier, il
devait servir à décider.

**L'IA** : Claude Code a écrit le code Python, SQL et Power BI sous ma direction.

## Construction

Tout se calcule sur mon poste ; seul le rapport fini est en ligne. Quatre temps :

1. **Python** charge un export anonymisé de mes sessions et refuse tout fichier incohérent.
2. **DuckDB** garde ces données dans une base locale.
3. **dbt** calcule les mesures, les seuils et même les phrases du rapport.
4. **Power BI** les dessine, en cinq pages.

Le détail des dossiers est dans [l'architecture](docs/architecture.md).

## Vérification et données

- Les données sont **réelles** : 290 sessions de travail dans 20 projets, du 17 octobre au 26 décembre 2026.
- Elles sont **publiées sous pseudonymes** : ni nom de projet, ni heure, ni chemin de fichier.
- Les chiffres du rapport sont **recalculés une seconde fois**, en Python, directement depuis l'export.
- Des tests automatiques comparent les calculs à des cas dont le résultat est connu d'avance.

La source, l'anonymisation et les règles de calcul sont dans [les données](docs/donnees.md).

## Limites

- Les 81 % portent sur les livrables vérifiés. Trois autres ont été clos sans vérification en décembre ; les compter
  comme non validés donnerait 73 %, sous l'objectif.
- « Sans mon arbitrage » ne veut pas dire « sans moi » : j'échange avec l'IA pendant le travail.
- L'outillage est un investissement récent : son coût se lit déjà, son effet se jugera dans les prochains mois. Son
  entretien, plafonné à 2 % du coût mensuel, reste à mesurer sur un mois entier.

[Toutes les limites](docs/rapport.md#limites-et-suite)

## Essayer

Le plus simple est [le rapport en ligne](https://sebastienoger.ca/projets/harness-monitoring). Pour l'ouvrir dans Power BI
Desktop ou relancer toute la chaîne sur des données fictives, suivre [le mode d'emploi](docs/rejouer.md).

## Contact

[Sébastien Oger sur LinkedIn](https://www.linkedin.com/in/s%C3%A9bastien-oger-49009382)
