# Harness-Monitoring — où part le coût d'usage d'un harness Claude Code ?

Un système de management de la qualité mesure ses processus : indicateurs, seuils, preuves. Ce
projet applique la même démarche à mon outil de travail, le *harness* Claude Code (la
configuration de skills, sous-agents et hooks qui encadre mes sessions de développement).

Une question commande le rapport : **que coûtent et que livrent mes assistants IA, et où porter l'effort ?**

**[Ouvrir le rapport interactif sur la page du projet](https://sebastienoger.ca/projets/harness-monitoring)**

Cinq pages y répondent :

| Page | Ce qu'elle dit |
|---|---|
| Synthèse | le mois face au précédent : livrables, exigences, part validée sans l'auteur, investissement ; trois graphiques ; les recommandations de l'auteur |
| Vue d'ensemble | où va la dépense (livrables de projet, outillage, autres travaux) et ce qu'elle livre |
| Consommation | si les échanges avec l'IA s'alourdissent, et ce qui pèse (projets, sous-agents, skills) |
| Garde-fous | quand l'IA est arrêtée ou doit demander l'accord de l'auteur, et ce qu'il répond |
| Détail | un projet, par clic droit puis « Extraire » |

![Démonstration du rapport Power BI : Synthèse, Vue d'ensemble, Consommation, puis Détail d'un projet ouvert par clic droit](assets/Harness-monitoring.gif)

*Le rapport en 37 secondes, données arrêtées au 2026-12-26. Montants en dollars : équivalent au tarif de l'API,
pas une facture.*

### Synthèse : ce que coûte et livre le mois

![Page Synthèse : 41 livrables terminés en décembre, 81 % validés sans mon arbitrage, trois graphiques et quatre recommandations](assets/rapport-synthese.png)

### Vue d'ensemble : ce que finance la dépense

![Page Vue d'ensemble : les livrables de projet portent 56 % de la dépense, 264 $ par semaine en moyenne](assets/rapport-vue-ensemble.png)

### Consommation : quels projets pèsent le plus

![Page Consommation : le coût d'une requête monte de 19 % en décembre ; quatre projets portent 81 % de la dépense](assets/rapport-consommation.png)

### Les mots du rapport

Le rapport s'adresse à un lecteur qui ne connaît pas l'outil. Il emploie donc ses propres mots, un seul par
notion, et cette page garde ceux des données :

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

## Chaîne

```text
export public pseudonymisé (16 CSV + export.json)
  → Python : ingestion rejouable dans DuckDB (pipeline/)
  → dbt : staging typé, mesures, feux et textes du rapport (dbt/)
  → Parquet (donnees/mart/)
  → Power BI : modèle TMDL et cinq pages PBIR (powerbi/)
```

Tout s'exécute en local, sans service cloud. Pile : Python 3.14, DuckDB 2.0, dbt-core 1.12 avec
dbt-duckdb, Power BI Desktop au format PBIP.

## Données

### Source

Le seul fichier d'entrée est un export que le harness produit lui-même, en **variante publique** :
le projet ne lit jamais les journaux ni les transcripts de Claude Code. Le schéma (version 5) est
le contrat de données ; l'ingestion refuse tout export dont `export.json` porte une autre version
ou une autre variante.

| Fichier | Grain | Contenu |
|---|---|---|
| `sessions.csv` | session | projet, jour, durée, prompts, appels d'API, jetons, dollars (fil principal, sous-agents, appels internes), temps actif, nature, interventions, contexte et préfixe |
| `sessions_contrats.csv` | session × contrat | part de la session rattachée au contrat |
| `sous_agents.csv` | session × type | lancements, relances, appels, jetons, dollars |
| `modeles.csv` | session × rôle × modèle | appels, jetons, dollars |
| `efforts.csv` | session × effort | dollars du fil principal par niveau d'effort |
| `outils.csv`, `skills.csv` | session × outil ou skill | appels (outils MCP regroupés par serveur) |
| `contrats.csv` | contrat de jalon | projet, ouverture, clôture, statut, nombre de critères, modifications, successeur après renommage, défauts échappés |
| `evaluations.csv`, `verdicts.csv` | passage ; session × verdict | verdicts de l'évaluateur, rang du passage dans le contrat |
| `barrieres.csv`, `hooks.csv` | déclenchement ; hook | décision, catégorie, réponse à une demande ; inventaire et début de journalisation |
| `revues.csv` | mois × mesure | valeur, intervalle, effectif, mois partiel ou non, changement annoncé |
| `decisions.csv` | mois × rang | règle, action proposée, preuve, effet attendu, date de contrôle |
| `changements.csv` | objet du harness changé | jour du commit, nature, décision liée |
| `connaissances.csv` | jour × type | pages créées dans la base de connaissances |
| `export.json` | export | version et variante du schéma, date, effectifs, seuils des règles |

### Ce qui a été retiré avant publication

- **Projets pseudonymisés** : `harness` désigne le dépôt de configuration lui-même, `wiki` la base de
  connaissances ; ce sont l'outillage. Les autres sont `P01`, `P02`… La table de correspondance reste privée.
- **Sessions** identifiées par les 12 premiers caractères d'un SHA-256.
- **Contrats pseudonymisés** (`P03-C01` : projet, puis rang) : le nom de fichier d'un contrat,
  qui décrit le travail, n'est jamais publié.
- **Temps au jour UTC** : aucune heure n'est publiée, l'horodatage exact dessinerait le rythme
  de travail.
- **Retirés** : répertoires de travail, motifs des barrières (chemins de fichiers, publiés
  seulement traduits en catégorie fermée), toute valeur détectée par un hook.

### Unités et règles de lecture

- **Dollars** : jetons valorisés au tarif public de l'API, modèle par modèle. C'est un **équivalent au tarif
  de l'API, pas une facture** : il sert à comparer, dans le temps et entre projets.
- **Rien n'est mesuré avant le 2026-10-17** (purge des transcripts à 120 jours) : une semaine
  absente n'est pas un coût nul, et le calendrier commence à cette date.
- **Mois en cours** : la Synthèse porte sur lui et le compare au mois précédent, entier. La date d'arrêt des
  données, en haut de chaque page, dit où il s'arrête.
- **Coût d'un jalon** : chaque session est répartie entre les contrats qu'elle a fait avancer
  (`sessions_contrats.csv`) ; le reste est « sans contrat ». Le coût par critère divise celui d'un jalon
  accepté par le nombre de critères de son contrat.
- **Pages V3 du site** : comptées comme jalons dans les volumes, les coûts et le coût médian par jalon, à la
  demande de l'auteur. Elles restent hors de la validation et du coût par critère : sans contrat, elles n'ont
  ni critère ni passage d'évaluateur.
- **Ordre des passages** : le rang `passage` est calculé par l'exporteur sur l'horodatage exact,
  avant l'arrondi au jour ; c'est la seule source de l'ordre, plusieurs passages d'un contrat
  tombant souvent le même jour. Le projet d'un passage est celui de son contrat, jamais celui de
  la session qui l'a lancé.
- **Statuts de contrat** : `introuvable` = contrat évalué dont le fichier n'existe plus, compté et
  jamais filtré ; `modifications` est un compte approximatif.
- **Tout taux est affiché avec son effectif**.
- Une donnée absente est un champ vide, lu comme NULL, jamais comme zéro.
- **Validation** : part des livrables vérifiés que l'évaluateur accepte, du premier coup ou après correction,
  sans arbitrage de l'auteur ; objectif 75 %. Les livrables clos sans vérification sont hors du calcul. Min et max sont les limites entre lesquelles le taux varie normalement autour de l'objectif,
  à cet effectif (loi binomiale exacte).
- **Barrières** : chaque hook n'est mesuré qu'à partir de son début de journalisation (le 2026-11-26 au plus
  tôt). La catégorie dit quelle règle a déclenché, pas si le déclenchement était fondé. Une demande toujours
  acceptée n'est pas forcément inutile.

### Volumétrie (export du 2026-12-26)

290 sessions de 20 projets, du 2026-10-17 au 2026-12-26 ; 2 007 $ au tarif de l'API, dont
7,2 % pour les sous-agents. 101 contrats de jalon, dont 64 évalués en 91 passages ; 367 déclenchements de
6 hooks.

## Règles d'ingestion

- Clé `session` : une session déjà en base est **remplacée avec toutes ses lignes filles**, dans
  une seule transaction ; rejouer le même export ne change rien.
- `barrieres` est remplacée par sa clé `evenement` (hachage de l'horodatage exact, du hook, de
  la session et du rang, stable d'un export à l'autre) ; `hooks` par sa clé `hook`. Un événement
  ou un hook absent d'un export plus récent est conservé et signalé. Une barrière dont la session
  manque à `sessions.csv` (session en cours au moment de l'export) est chargée et signalée.
- `revues` et `decisions` sont remplacées en bloc : l'exporteur les recalcule en entier à chaque fois.
- `evaluations` suit la règle de sa session ; `contrats` est remplacé par sa clé `contrat`. Un
  contrat absent d'un export plus récent est conservé et signalé. Les passages d'une session
  disparue sont conservés sans rang : l'exporteur a renuméroté leur contrat sans eux.
- Une session présente en base mais absente d'un export plus récent est **conservée et
  signalée**, jamais supprimée en silence : le journal amont est cumulatif, sa disparition est un
  défaut à remonter.
- Un export incohérent (effectifs différents de `export.json`, session ou contrat en double,
  ligne fille orpheline, évaluation d'un contrat inconnu, rang de passage en double, événement de
  barrière vide ou en double, barrière d'un hook non inventorié, en-tête inattendu) est refusé
  avant toute écriture.

## Rejouer le projet

Prérequis : Python 3.14, Windows pour Power BI Desktop.

```bash
python -m venv .venv
.venv/Scripts/python -m pip install -r requirements.txt

# Tests de l'ingestion, des calculs (valeurs en dur) et des contrôles, sur jeux synthétiques
.venv/Scripts/python -m pytest -v

# Chaîne complète sur le jeu synthétique, dans un dossier jetable
# (sans --mart, la commande réécrirait les Parquet publiés de donnees/mart/)
.venv/Scripts/python -m pipeline --export donnees/synthetique/v2 --base essai/essai.duckdb --mart essai/mart --reconstruire
```

`python -m pipeline` lance le `dbt` installé dans le même environnement Python : un autre `dbt`
présent dans le PATH (dbt Fusion, par exemple) n'est pas utilisé.

### Ouvrir le rapport Power BI

Les Parquet de `donnees/mart/` sont versionnés : le rapport s'ouvre sans rejouer la chaîne.
Power BI n'admet pas de chemin relatif ; le paramètre Power Query `Dossier des marts` porte dans
le dépôt une valeur neutre, à remplacer par le chemin local :

```bash
python outils/chemin_neutre.py --local   # écrit le chemin de donnees/mart/ de ce clone
```

puis ouvrir `powerbi/HarnessMonitoring.pbip` et actualiser. Pour contribuer sans publier son
propre chemin, activer le filtre git qui remet la valeur neutre à chaque commit, et le hook qui
refuse tout commit dont l'index contiendrait encore un chemin de poste, un fichier interdit ou un
horodatage plus fin que le jour :

```bash
git config filter.chemin-neutre.clean "python outils/chemin_neutre.py"
git config filter.chemin-neutre.smudge cat
git config filter.chemin-neutre.required true
git config core.hooksPath outils/hooks
```

Contrôle complet avant publication (dernier commit, commits non poussés et index, Parquet compris) :
`bash outils/controle_publication.sh`.

### Contrôler le rapport

```bash
.venv/Scripts/python outils/recoupement_revue.py         # marts recalculés en Python pur depuis l'export
.venv/Scripts/python outils/controle_rapport.py          # pages, signets, mentions, aucun seuil en dur
.venv/Scripts/python outils/controle_ancienne_unite.py   # aucune trace de l'unité d'avant les dollars
```

Chacun sort en code 1 au premier écart. Le modèle et les pages sont **générés**
(`outils/generer_modele.py`, `outils/generer_pages.py`) : les phrases et les chiffres viennent des marts, le
rapport ne fait que les dessiner.

## Structure du dépôt

| Chemin | Rôle |
|---|---|
| `pipeline/` | ingestion (`ingestion.py`), commande complète (`__main__.py`), jeu synthétique (`synthetique.py`) |
| `dbt/` | sources, staging (une vue par CSV), marts en Parquet, tests `unique` / `not_null` / cohérence |
| `tests/` | tests de l'ingestion, des calculs, des feux et de la chaîne de bout en bout |
| `donnees/export/` | export réel, variante publique |
| `donnees/synthetique/` | jeux synthétiques : deux états successifs (v1, v2) et cas calculables à la main (cas) |
| `donnees/mart/` | Parquet des marts consommés par Power BI |
| `powerbi/` | modèle sémantique (TMDL) et rapport (PBIR) au format PBIP |
| `outils/` | génération du modèle et des pages, contrôles et recoupement, contrôle de publication, filtre git |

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
