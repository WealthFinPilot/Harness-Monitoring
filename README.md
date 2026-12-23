# Harness-Monitoring — où part le coût d'usage d'un harness Claude Code ?

Un système de management de la qualité mesure ses processus : indicateurs, seuils, preuves. Ce
projet applique la même démarche à mon outil de travail, le *harness* Claude Code (la
configuration de skills, sous-agents et hooks qui encadre mes sessions de développement).

Trois questions traitées :
1. **Où part le coût d'usage ?** Par projet, par mécanisme (session principale contre
   sous-agents) et par famille de modèle (page « Consommation »).
2. **L'évaluateur de jalon tient-il son rôle ?** Verdict au premier passage, cycles de correction
   par contrat, coût de l'évaluation, contrats clos par décision de l'auteur après un dernier refus,
   contrats jamais évalués ou introuvables (page « Contrôle »).
3. **Les barrières se déclenchent-elles ?** Événements par hook rapportés aux sessions exposées,
   décision, catégorie, évolution par semaine ; un hook jamais déclenché s'affiche à zéro
   (page « Barrières »).

La page « Synthèse » réunit les réponses, un feu et une action par question. La page « Vue
d'ensemble » décrit toute la période sans la juger : ce que la consommation livre (quatre vues :
cumul face aux jalons acceptés, croissance des deux totaux d'une semaine à l'autre, coût par jalon
depuis le début, coût d'une heure de travail),
session et semaine typiques (médianes), sous-agents et skills les plus sollicités, base de
connaissances.

La question suivante (l'entretien du harness reste-t-il sous 2 % du coût mensuel) attend une
itération dédiée.

## Chaîne

```text
export public pseudonymisé (12 CSV + export.json)
  → Python : ingestion rejouable dans DuckDB (pipeline/)
  → dbt : staging typé, marts du coût et de la qualité en étoile (dbt/)
  → Parquet (donnees/mart/)
  → Power BI : modèle TMDL et six pages PBIR (powerbi/)
```

Tout s'exécute en local, sans service cloud. Pile : Python 3.14, DuckDB 2.0, dbt-core 1.12 avec
dbt-duckdb, Power BI Desktop au format PBIP.

## Données

### Source

Le seul fichier d'entrée est un export que le harness produit lui-même, en **variante publique** :
le projet ne lit jamais les journaux ni les transcripts de Claude Code. Le schéma (version 4) est
le contrat de données ; l'ingestion refuse tout export dont `export.json` porte une autre version
ou une autre variante.

| Fichier | Grain | Contenu |
|---|---|---|
| `sessions.csv` | session | projet, jour, durée, prompts, appels d'API, jetons (total et par catégorie), coût principal, coût sous-agents, temps actif, nature (chantier ou entretien, projet `harness` seul) |
| `sous_agents.csv` | session × type | lancements, coût, appels, jetons (total et par catégorie) |
| `modeles.csv` | session × rôle × modèle | appels, coût, jetons (rôle : principal ou sous-agent) |
| `outils.csv` | session × outil | appels (outils MCP regroupés par serveur) |
| `skills.csv` | session × skill | invocations |
| `verdicts.csv` | session × verdict | verdicts de l'évaluateur de jalon |
| `barrieres.csv` | déclenchement | jour, hook, décision (bloque, demande, signale), outil, agent, projet, session, identifiant d'événement, catégorie (liste fermée), réponse à une demande |
| `hooks.csv` | hook instrumenté | décisions possibles, début de journalisation, actif |
| `evaluations.csv` | passage de l'évaluateur | session, contrat, rang du passage dans le contrat, verdict, coût, jour |
| `contrats.csv` | contrat de jalon | projet, date d'ouverture, statut, nombre de modifications (approximatif), date de clôture, successeur après renommage, défauts échappés |
| `changements.csv` | objet du harness changé | jour du commit, objet, identifiant, nature, décision liée |
| `connaissances.csv` | jour × type | pages créées dans la base de connaissances |
| `export.json` | export | version et variante du schéma, date, effectifs, période, début de collecte des barrières |

### Ce qui a été retiré avant publication

- **Projets pseudonymisés** : `harness` désigne le dépôt de configuration lui-même, les autres
  sont `P01`, `P02`… La table de correspondance reste privée.
- **Sessions** identifiées par les 12 premiers caractères d'un SHA-256.
- **Contrats pseudonymisés** (`P03-C01` : projet, puis rang) : le nom de fichier d'un contrat,
  qui décrit le travail, n'est jamais publié.
- **Temps au jour UTC** : aucune heure n'est publiée, l'horodatage exact dessinerait le rythme
  de travail.
- **Retirés** : répertoires de travail, motifs des barrières (chemins de fichiers, publiés
  seulement traduits en catégorie fermée), toute valeur détectée par un hook.

### Unités et règles de lecture

- **Coût pondéré**, en millions d'équivalents tokens d'entrée : entrée × 1, cache écrit × 1,25
  (5 min) ou × 2 (1 h), cache relu × 0,1, sortie × 5. C'est un indicateur comparatif, **pas un
  montant en dollars**.
  Cette unité surestime le coût d'Opus et ne sert plus à décider. Une version en dollars, au tarif
  public de l'API et modèle par modèle, suit.
- **Rien n'est mesuré avant le 2026-10-17** (purge des transcripts à 120 jours) : une semaine
  absente n'est pas un coût nul, et le calendrier commence à cette date.
- **Coût par modèle** : l'export v1 ne le ventile pas ; la page montre des **appels** par famille
  de modèle, pas un coût.
- **Ordre des passages** : le rang `passage` est calculé par l'exporteur sur l'horodatage exact,
  avant l'arrondi au jour ; c'est la seule source de l'ordre, plusieurs passages d'un contrat
  tombant souvent le même jour. Le projet d'un passage est celui de son contrat, jamais celui de
  la session qui l'a lancé.
- **Statuts de contrat** : `introuvable` = contrat évalué dont le fichier n'existe plus, compté et
  jamais filtré ; `modifications` est un compte approximatif.
- **Tout taux est affiché avec son effectif** (x / n) : sur 36 contrats évalués, un pourcentage
  seul ne se lit pas.
- Une donnée absente est un champ vide, lu comme NULL, jamais comme zéro.
- **Rendement** : un jalon est un contrat accepté, compté dans la semaine de sa clôture. Le coût
  par jalon ne divise que la consommation des projets qui ont livré au moins un jalon accepté ;
  la part restante (« non attribuée ») est affichée à côté. La croissance compare, d'une semaine
  à l'autre, de combien ont grandi le total des tokens et celui des jalons ; elle n'est calculée que
  sur une base d'au moins une semaine typique (médiane des semaines closes). Le coût d'une
  heure rapporte la consommation aux heures actives de Claude (écarts d'au plus 10 min entre messages, définition de
  l'exporteur ; des sessions parallèles s'additionnent). La semaine en cours n'entre dans aucun
  ratio.
- **Barrières** : chaque hook n'est mesuré qu'à partir de son début de journalisation (le
  2026-11-26 au plus tôt) ; avant, rien n'est montré. Le taux de déclenchement rapporte les
  événements d'un hook aux sessions commencées depuis ce début (« e / s », pour 10 sessions). La
  catégorie dit quelle règle a déclenché, pas si le déclenchement était fondé : les faux positifs
  ne sont pas mesurables. `bloque`, `demande` et `signale` ne s'additionnent pas en « blocages ».
  Une semaine dont la collecte ne couvre pas 7 jours est marquée partielle.

### Volumétrie (export du 2026-12-04)

163 sessions dans 17 projets, 122 lignes de sous-agents, 264 de modèles ; 360,3 M d'équivalents tokens, dont
11,1 % pour les sous-agents. 57 passages de l'évaluateur sur 44 contrats évalués, 66 contrats en
tout. 110 barrières de 6 hooks instrumentés, collectées depuis le 2026-11-26.

## Règles d'ingestion

- Clé `session` : une session déjà en base est **remplacée avec toutes ses lignes filles**, dans
  une seule transaction ; rejouer le même export ne change rien.
- `barrieres` est remplacée par sa clé `evenement` (hachage de l'horodatage exact, du hook, de
  la session et du rang, stable d'un export à l'autre) ; `hooks` par sa clé `hook`. Un événement
  ou un hook absent d'un export plus récent est conservé et signalé. Une barrière dont la session
  manque à `sessions.csv` (session en cours au moment de l'export) est chargée et signalée.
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

# Tests de l'ingestion sur le jeu synthétique (v1 puis v2, cas piégés inclus)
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

Contrôle complet avant publication (dernier commit et index, Parquet compris) :
`bash outils/controle_publication.sh`. Recoupement des indicateurs entre l'export et
les marts, en Python pur : `outils/recoupement_synthese.py`, `outils/recoupement_vue_ensemble.py`,
`outils/recoupement_qualite.py` et `outils/recoupement_barrieres.py`, à lancer avec
`.venv/Scripts/python`.

## Structure du dépôt

| Chemin | Rôle |
|---|---|
| `pipeline/` | ingestion (`ingestion.py`), commande complète (`__main__.py`), jeu synthétique (`synthetique.py`) |
| `dbt/` | sources, staging (une vue par CSV), marts en Parquet, tests `unique` / `not_null` / cohérence |
| `tests/` | tests de l'ingestion et de la chaîne de bout en bout |
| `donnees/export/` | export réel, variante publique |
| `donnees/synthetique/` | jeu synthétique v1 et v2, même schéma |
| `donnees/mart/` | Parquet des marts consommés par Power BI |
| `powerbi/` | modèle sémantique (TMDL) et rapport (PBIR) au format PBIP |
| `outils/` | génération des pages PBIR, contrôles de cohérence et de recoupement, contrôle de publication, filtre git |

## Limites et suite

- Un jalon n'a pas de taille : le coût par jalon mêle des contrats d'une journée et de trois
  semaines. Le nombre de critères par contrat, absent de l'export, en ferait une unité stable.
  Le temps de travail par jalon n'est pas mesurable : aucune session n'est rattachée à un contrat,
  sauf celles qui l'évaluent. Un projet travaillé depuis la session d'un autre dossier reste non
  attribué.

- Une seule source (Claude Code) : la dimension `agent_code` existe dès le staging, mais aucune
  comparaison entre agents de code n'est faite.
- La part de l'entretien du harness sous le plafond de 2 % reste à calculer : l'export distingue
  les sessions de chantier et d'entretien, le jugement attend un mois clos.
- Un projet renommé porte deux pseudonymes dans l'export. Il est regroupé sous son nom actuel quand
  ses contrats le prouvent : tous « introuvables », tous repris par un même autre projet
  (`stg_projets_renommes`). Un projet renommé sans contrat n'est pas détecté : sa consommation
  reste alors sur deux lignes.
- La page « Contrôle » compte les contrats acceptés après un dernier refus et ceux jamais évalués ; elle ne
  dit pas pourquoi (l'évaluateur est optionnel pour un jalon sans code).
