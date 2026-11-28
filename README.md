# Harness-Monitoring — où part le coût d'usage d'un harness Claude Code ?

Un système de management de la qualité mesure ses processus : indicateurs, seuils, preuves. Ce
projet applique la même démarche à mon outil de travail, le *harness* Claude Code (la
configuration de skills, sous-agents et hooks qui encadre mes sessions de développement).

Deux questions traitées :
1. **Où part le coût d'usage ?** Par projet, par mécanisme (session principale contre
   sous-agents) et par famille de modèle (page 1).
2. **L'évaluateur de jalon tient-il son rôle ?** Verdict au premier passage, cycles de correction
   par contrat, coût de l'évaluation, contrats clos par décision de l'auteur après un dernier refus,
   contrats jamais évalués ou introuvables (page 2).

Les questions suivantes (les barrières se déclenchent-elles, la boucle d'amélioration reste-t-elle
sous 2 % du coût mensuel) attendent une itération dédiée.

## Chaîne

```text
export public pseudonymisé (9 CSV + export.json)
  → Python : ingestion rejouable dans DuckDB (pipeline/)
  → dbt : staging typé, marts du coût et de la qualité en étoile (dbt/)
  → Parquet (donnees/mart/)
  → Power BI : modèle TMDL et deux pages PBIR (powerbi/)
```

Tout s'exécute en local, sans service cloud. Pile : Python 3.14, DuckDB 2.0, dbt-core 1.12 avec
dbt-duckdb, Power BI Desktop au format PBIP.

## Données

### Source

Le seul fichier d'entrée est un export que le harness produit lui-même, en **variante publique** :
le projet ne lit jamais les journaux ni les transcripts de Claude Code. Le schéma (version 2) est
le contrat de données ; l'ingestion refuse tout export dont `export.json` porte une autre version
ou une autre variante.

| Fichier | Grain | Contenu |
|---|---|---|
| `sessions.csv` | session | projet, jour, durée, prompts, appels d'API, jetons, coût principal, coût sous-agents |
| `sous_agents.csv` | session × type | lancements, coût, appels, jetons |
| `modeles.csv` | session × rôle × modèle | appels (rôle : principal ou sous-agent) |
| `outils.csv` | session × outil | appels (outils MCP regroupés par serveur) |
| `skills.csv` | session × skill | invocations |
| `verdicts.csv` | session × verdict | verdicts de l'évaluateur de jalon |
| `barrieres.csv` | déclenchement | jour, hook, décision (bloque, demande, signale), outil, agent, projet |
| `evaluations.csv` | passage de l'évaluateur | session, contrat, rang du passage dans le contrat, verdict, coût, jour |
| `contrats.csv` | contrat de jalon | projet, date d'ouverture, statut, nombre de modifications (approximatif) |
| `export.json` | export | version et variante du schéma, date, effectifs, période |

### Ce qui a été retiré avant publication

- **Projets pseudonymisés** : `harness` désigne le dépôt de configuration lui-même, les autres
  sont `P01`, `P02`… La table de correspondance reste privée.
- **Sessions** identifiées par les 12 premiers caractères d'un SHA-256.
- **Contrats pseudonymisés** (`P03-C01` : projet, puis rang) : le nom de fichier d'un contrat,
  qui décrit le travail, n'est jamais publié.
- **Temps au jour UTC** : aucune heure n'est publiée, l'horodatage exact dessinerait le rythme
  de travail.
- **Retirés** : répertoires de travail, motifs des barrières (chemins de fichiers), toute valeur
  détectée par un hook.

### Unités et règles de lecture

- **Coût pondéré**, en millions d'équivalents tokens d'entrée : entrée × 1, cache écrit × 1,25
  (5 min) ou × 2 (1 h), cache relu × 0,1, sortie × 5. C'est un indicateur comparatif, **pas un
  montant en dollars**.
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

### Volumétrie (export du 2026-11-28)

135 sessions dans 14 projets, 91 lignes de sous-agents, 213 de modèles, 18 barrières ; 298,3 M
d'équivalents tokens, dont 8,0 % pour les sous-agents. 46 passages de l'évaluateur sur 36
contrats évalués, 53 contrats en tout (un projet n'a que des contrats).

## Règles d'ingestion

- Clé `session` : une session déjà en base est **remplacée avec toutes ses lignes filles**, dans
  une seule transaction ; rejouer le même export ne change rien.
- `barrieres` n'a pas de clé naturelle (deux déclenchements identiques le même jour sont deux
  lignes) : elle est remplacée en bloc.
- `evaluations` suit la règle de sa session ; `contrats` est remplacé par sa clé `contrat`. Un
  contrat absent d'un export plus récent est conservé et signalé. Les passages d'une session
  disparue sont conservés sans rang : l'exporteur a renuméroté leur contrat sans eux.
- Une session présente en base mais absente d'un export plus récent est **conservée et
  signalée**, jamais supprimée en silence : le journal amont est cumulatif, sa disparition est un
  défaut à remonter.
- Un export incohérent (effectifs différents de `export.json`, session ou contrat en double,
  ligne fille orpheline, évaluation d'un contrat inconnu, rang de passage en double, en-tête
  inattendu) est refusé avant toute écriture.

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
`bash outils/controle_publication.sh`. Recoupement des indicateurs de la page 2 entre l'export et
les marts : `.venv/Scripts/python outils/recoupement_qualite.py`.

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

- Une seule source (Claude Code) : la dimension `agent_code` existe dès le staging, mais aucune
  comparaison entre agents de code n'est faite.
- La page des barrières et la part de la boucle d'amélioration sous le plafond de 2 % attendent
  une itération dédiée.
- La page 2 compte les contrats acceptés après un dernier refus et ceux jamais évalués ; elle ne
  dit pas pourquoi (l'évaluateur est optionnel pour un jalon sans code).
