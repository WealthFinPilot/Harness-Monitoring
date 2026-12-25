# Spécification du rapport — « Pilotage du harness Claude Code »

Structure du rapport au jalon 7 (dollars, cinq pages). La maquette validée le 2026-12-23 fait foi pour
l'habillage, les demandes de l'auteur du 2026-12-24 pour la Synthèse ; ce document fixe ce que chaque page doit dire, et `outils/controle_rapport.py` le vérifie
sur le PBIR, le TMDL, le SQL et les données.

## Identité du rapport
- Nom : HarnessMonitoring (PBIP : rapport PBIR et modèle sémantique TMDL, import de fichiers Parquet).
- Public : d'abord un lecteur extérieur du portfolio, qui ne connaît ni Claude Code ni la méthode ; ensuite
  l'auteur, pour décider s'il faut changer quelque chose à son harness. La lisibilité passe avant la
  précision technique ; celle-ci reste dans le README et dans les marts.
- But : depuis la Synthèse seule, en moins de deux minutes, dire ce que le mois a coûté et livré, si
  l'objectif de validation est tenu, et où porter l'effort. Concis : un titre suffit quand il se comprend seul.
- Livraison : PBIP local ; aucune publication sur le service.

## Qui calcule quoi
| Contenu | Source | Le projet |
|---|---|---|
| Onze mesures mensuelles (dépense, coût par critère, préfixe, contexte…) | CSV de l'export | les recalcule en dbt et les recoupe avec `revues.csv` |
| Intervalles, annonces de changement, propositions des garde-fous | `revues.csv`, `decisions.csv` | les lit, ne les recalcule jamais |
| Seuils des règles | `export.json` | les lit (`dim_regles`) |
| Objectifs de l'auteur : 75 % validés sans son arbitrage, plancher de 50 % pour les jalons de projet | `dbt/seeds/reglage_feux.csv` | juge la validation par un feu et des bornes ; aucune décision n'en découle |
| Phrases, titres, cartes | marts `fait_titres`, `fait_cartes`, `fait_recommandations`, `fait_conduite` | les compose en dbt ; le rapport les dessine |

Conséquence : aucun chiffre, seuil ni verdict n'est écrit dans une zone de texte, une mesure DAX ou un
générateur. Pour changer une phrase, on change le mart.

## Vocabulaire
Une notion, un mot, dans tout le rapport. `controle_rapport.py`, point (l), refuse les mots de la colonne de droite.

| Mot du rapport | Mot interne, jamais affiché |
|---|---|
| livrable | jalon, contrat |
| exigence | critère |
| validé du premier coup, validé après correction, tranché par moi, sans vérification | issue, premier passage |
| agent de revue | évaluateur |
| garde-fou | barrière, hook |
| texte lu au démarrage ; texte relu à chaque requête | préfixe ; contexte |
| requête | appel |
| réflexion poussée | part au-dessus de `high` |

- Les noms propres (skills, sous-agents, hooks) gardent leur orthographe ; un garde-fou porte d'abord ce qu'il
  protège (`dbt/seeds/libelles_hooks.csv`).
- L'outillage est présenté comme un investissement dont le retour reste à mesurer, à côté de la mesure où il
  se lira : le coût médian d'un livrable. Ni gain annoncé, ni dépense laissée sans explication.

## Règles d'affichage
- Montants en dollars, avec la mention « équivalent au tarif de l'API, pas une facture » au pied de chaque
  page qui en porte. Garde-fous n'en porte pas.
- « partiel » n'est écrit nulle part : la date d'arrêt des données, en haut de chaque page, le dit.
- Une hausse ou une baisse n'est dite « nette » que si `revues.csv` annonce un changement ; sinon, « variation normale » ; une proposition de garde-fou vient de `decisions.csv`.
- Le taux de validation est toujours donné avec son objectif et, sur le graphique, ses bornes.
- Les recommandations sont les phrases de l'auteur ; seul le chiffre en dessous est calculé.
- Les pages V3 du site sont des livrables comme les autres, coût médian compris, sans mention à part. Seuls la
  validation et le coût d'une exigence les ignorent : elles n'ont ni critère, ni passage de l'évaluateur.
- La part de l'outillage n'a pas de repère : sa construction était ponctuelle.
- Temps : jour UTC, semaine ISO, mois. Toute date vient de la table `Repère`, jamais de la date du jour.
- Projets pseudonymisés ; le nom réel ne s'affiche que si un fichier privé, hors dépôt, est désigné.

## Pages (1920 × 1080)
| Page | Question | Contenu | Interactions |
|---|---|---|---|
| Synthèse (ouverte en premier) | Que coûtent et livrent mes assistants IA ce mois-ci ? | Quatre cartes face au mois précédent ; coût d'une exigence et son incertitude, coût d'un livrable, façon dont les livrables ont été validés avec min et max ; recommandations de l'auteur | onglets |
| Vue d'ensemble | Où va la dépense, et que livre-t-elle ? | Quatre indicateurs, fenêtre de quatre semaines closes contre la précédente ; côte à côte, un graphique à trois vues et la dépense par semaine et par poste | boutons Consommation cumulée, Trajectoire des livrables, Coût par livrable |
| Consommation | Qu'est-ce qui pèse, et les échanges avec l'IA s'alourdissent-ils ? | Quatre mesures expliquées en une ligne, mois clos contre mois en cours ; Pareto de la fenêtre avec cumul et repère | boutons Projets, Sous-agents, Skills ; extraction par projet |
| Garde-fous | Quand l'IA est-elle arrêtée ? | Demandes d'accord et réponses connues ; arrêts et avertissements sans demande ; proposition du script | onglets |
| Détail | Qu'a coûté et livré ce projet ? | Dépense du projet par mois ; ses livrables, leur statut, leurs exigences et leur coût | page d'extraction : clic droit sur un projet, « Extraire » |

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
