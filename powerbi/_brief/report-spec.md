# Spécification du rapport — « Pilotage du harness Claude Code »

Structure du rapport au jalon 7 (dollars, six pages). La maquette validée le 2026-12-23 fait foi pour
l'habillage ; ce document fixe ce que chaque page doit dire, et `outils/controle_rapport.py` le vérifie
sur le PBIR, le TMDL, le SQL et les données.

## Identité du rapport
- Nom : HarnessMonitoring (PBIP : rapport PBIR et modèle sémantique TMDL, import de fichiers Parquet).
- Public : l'auteur, pour décider s'il faut changer quelque chose à son harness ; recruteurs et lecteurs
  du portfolio, sur la version pseudonymisée.
- But : depuis la Synthèse seule, en moins de deux minutes, dire s'il faut changer quelque chose, quoi,
  et sur quelle preuve.
- Livraison : PBIP local ; aucune publication sur le service.

## Qui calcule quoi
| Contenu | Source | Le projet |
|---|---|---|
| Onze mesures mensuelles (dépense, coût par critère, préfixe, contexte…) | CSV de l'export | les recalcule en dbt et les recoupe avec `revues.csv` |
| Premier passage, intervalles, annonces de changement, décisions | `revues.csv`, `decisions.csv` | les lit, ne les recalcule jamais |
| Seuils des règles | `export.json` | les lit (`dim_regles`) |
| Objectifs de l'auteur : 75 % au premier passage, plancher de 50 % pour les jalons de projet | `dbt/seeds/reglage_feux.csv` | juge le premier passage par un feu ; aucune décision n'en découle |
| Phrases, titres, cartes | marts `fait_titres`, `fait_cartes`, `fait_decisions`, `fait_conduite` | les compose en dbt ; le rapport les dessine |

Conséquence : aucun chiffre, seuil ni verdict n'est écrit dans une zone de texte, une mesure DAX ou un
générateur. Pour changer une phrase, on change le mart.

## Règles d'affichage
- Montants en dollars, avec la mention « équivalent au tarif de l'API, pas une facture » au pied de chaque
  page qui en porte. Contrôle et Barrières n'en portent pas.
- Un mois que l'export déclare partiel est dit partiel sur chaque page qui le cite : « (partiel) » dans les axes,
  les tableaux et les cartes de la Synthèse, en toutes lettres dans le sous-titre ailleurs.
- « changement » ne s'affiche que si `revues.csv` l'annonce ; une décision est « proposée », jamais prise.
- L'objectif de l'auteur et le seuil d'alerte du script sont deux choses distinctes : ils sont nommés
  séparément partout où le feu du premier passage paraît.
- La part des jalons de projet est toujours accompagnée de sa valeur sans les pages V3 du site, qui n'ont
  ni contrat, ni critère, ni passage de l'évaluateur.
- Temps : jour UTC, semaine ISO, mois. Toute date vient de la table `Repère`, jamais de la date du jour.
- Projets pseudonymisés ; le nom réel ne s'affiche que si un fichier privé, hors dépôt, est désigné.

## Pages (1920 × 1080)
| Page | Question | Contenu | Interactions |
|---|---|---|---|
| Synthèse (ouverte en premier) | Faut-il changer quelque chose ? | Titre-réponse du dernier mois clos ; décisions proposées avec leur preuve et leur date de contrôle ; coût par critère accepté et son intervalle ; tableau de conduite ; quatre cartes | onglets |
| Vue d'ensemble | Où va la dépense, et que livre-t-elle ? | Quatre indicateurs, fenêtre de quatre semaines closes contre la précédente ; un graphique à trois vues ; dépense par semaine et par poste | boutons Consommation cumulée, Trajectoire des jalons, Coût par jalon |
| Consommation | Qu'est-ce qui pèse, et la conduite des sessions a-t-elle changé ? | Tableau de conduite, mois clos contre mois en cours ; Pareto de la fenêtre avec cumul et repère | boutons Projets, Sous-agents, Skills ; extraction par projet |
| Contrôle | L'évaluateur de jalon tient-il son rôle ? | Quatre cartes, dont les deux feux ; issues des jalons par mois de clôture et par projet | extraction par projet |
| Barrières | Les garde-fous servent-ils ? | Demandes et réponses connues par barrière ; déclenchements des autres ; proposition du script | onglets |
| Détail | Qu'a coûté et livré ce projet ? | Dépense du projet par mois ; ses jalons, leur statut, leurs critères et leur coût | page d'extraction : clic droit sur un projet, « Extraire » |

## Choix techniques
- **Images calculées.** Titres, cartes et tableaux à badge sont des mesures qui rendent du HTML dans une
  image SVG : Power BI n'offre ni badge ni texte de plusieurs styles dans une cellule. Leur texte de
  remplacement est lié à une mesure, pour qu'un lecteur d'écran lise le même contenu.
- **Graphiques natifs** partout où l'infobulle, le tri ou le clic droit servent.
- **Vues par signets.** Les visuels des trois vues sont superposés ; un signet en montre une et masque les
  autres. Chaque bouton existe en deux états.
- **Pareto à axe hiérarchique.** Le nom, puis le montant et la part, sont deux champs de l'axe : c'est le
  seul moyen natif d'écrire deux lignes sous une barre.
- Couleurs, tailles et polices : `outils/charte_console.py`, seule source.

## Générer et contrôler
```bash
.venv/Scripts/python -m pipeline                    # export → DuckDB → dbt → Parquet
.venv/Scripts/python outils/generer_modele.py       # TMDL
.venv/Scripts/python outils/generer_pages.py        # PBIR, signets, thème
python outils/chemin_neutre.py --local              # chemin de ce poste, neutralisé au commit
.venv/Scripts/python outils/controle_rapport.py     # structure, mentions, seuils
.venv/Scripts/python outils/recoupement_revue.py    # valeurs, recalculées en Python pur
```
Un enregistrement depuis Desktop réécrit les fichiers générés : l'écarter avant de commiter.
