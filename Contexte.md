# Contexte — Harness-Monitoring

Marqueurs : `[FAIT]` dit par l'auteur ou vérifié · `[HYPOTHÈSE]` posée au cadrage, à confirmer ·
`[INCONNU]` trou assumé.

## Sommaire
1. Brief d'origine
2. Objectif réel
3. Enjeu
4. Parties prenantes
5. Périmètre
6. Livrable de l'itération 1
7. Contexte technique
8. Données et matériel disponibles
9. Contraintes et non-négociables
10. Hypothèses à confirmer et questions ouvertes
11. Risques et pièges anticipés
12. Vocabulaire du projet
13. Itérations envisagées ensuite
14. Journal des décisions

## 1. Brief d'origine

> Mesure de l'usage de mon harness Claude Code : un petit projet data public pour mon
> portfolio d'analyste Qualité / Processus / Data. Source unique : les exports pseudonymisés produits
> par C:/Users/<compte>/Claude-Engineering/mesures/exporter.py (7 CSV + export.json, schéma décrit en
> tête du script, version 1) ; le projet ne lit jamais ~/.claude. Pile visée : Python 3.14 pour
> l'ingestion, DuckDB pour l'historique des exports successifs (un export daté = un instantané),
> modèles SQL, tableau de bord Power BI en PBIP. Questions métier : où part le coût (projets,
> sous-agents, modèles), l'évaluateur de jalon tient-il son rôle (verdicts, cycles), les barrières
> se déclenchent-elles, la boucle d'amélioration reste-t-elle sous 2 % du coût mensuel une fois la
> construction finie. Niveau Standard, petit : premier jalon = ingestion de deux exports dans DuckDB
> avec tests, et une page Power BI. Dépôt public : données pseudonymisées seulement, aucun secret.

Caviardage : le nom de compte du chemin est remplacé par `<compte>` ; c'est la seule modification
du brief. `[FAIT]`

Précisé au cadrage (2026-11-27) : l'« historique des exports successifs » devient une base mise à
jour par session, l'historique des exports étant celui de git (voir § 14). `[FAIT]`

## 2. Objectif réel

Appliquer à l'outil de travail lui-même la démarche d'un SMQ : indicateurs, seuil, preuve.
`[HYPOTHÈSE]` (reformulation du cadrage). Quatre questions, dans l'ordre de traitement `[FAIT]` :
1. Où part le coût d'usage du harness — projets, mécanismes (principal / sous-agents), modèles ?
   `[FAIT]` Décision visée : repérer ce qui concentre la consommation, pour alléger ou encadrer ;
   un projet très consommateur sans contrat de jalon est un signal. `[HYPOTHÈSE]`
2. L'évaluateur de jalon tient-il son rôle (verdicts, cycles) ? `[FAIT]` — jalon 2, export v2.
3. Les barrières (hooks) se déclenchent-elles ? `[FAIT]`
4. La boucle d'amélioration reste-t-elle sous 2 % du coût mensuel, construction (J0 à J3) exclue ?
   `[FAIT]` (décisions D10, D11 du harness)

## 3. Enjeu

Vitrine portfolio publique `[FAIT]` : premier vrai volet data du portfolio (Python, DuckDB, dbt),
au-delà de Power BI. Sans aboutissement, la transition reste adossée à Power BI seul, et le
plafond de 2 % du harness reste un chiffre sans tableau de suivi. `[HYPOTHÈSE]`

## 4. Parties prenantes

- L'auteur : utilisateur des indicateurs pour piloter son harness. `[FAIT]`
- Recruteurs et lecteurs du portfolio : lisent le README, ouvrent le PBIP, rejouent le pipeline
  sur le jeu synthétique. `[HYPOTHÈSE]`
- Le harness `Claude-Engineering` : fournisseur du contrat de données ; toute donnée manquante
  s'y demande (export v2). `[FAIT]`

## 5. Périmètre

**Dans le périmètre (jalon 1)** : ingestion rejouable, modèles dbt de staging et de marts du coût,
Parquet des marts, page 1 Power BI sur le coût, jeu synthétique v1 et v2, README « Données »,
`.gitignore`. `[FAIT]`

**Hors périmètre du jalon 1** `[FAIT]` :
- toute comparaison entre agents de code (ni seconde source, ni unité commune) ;
- la qualité du harness (premier passage, amendements, rendement de l'évaluateur, version du
  harness) : jalon 2, sur un export v2 que le harness construira selon le contrat du jalon 2 ;
- un filtre construction / boucle : J3 n'est pas accepté, tout est construction ;
- tout service cloud, toute publication sur le service Power BI.

## 6. Livrable de l'itération 1

Une commande reconstruit la base DuckDB depuis `donnees/export/`, exécute dbt, écrit les marts en
Parquet dans `donnees/mart/` ; des tests prouvent sur le jeu synthétique qu'une seconde ingestion
met à jour sans doublon ; la page 1 du PBIP répond à « Où part le coût d'usage du harness ? ».
`[FAIT]` (décidé au cadrage, § 14). Contrat : `jalons/2026-11-27-iteration-1.md` (critères
là-bas, nulle part ailleurs).

## 7. Contexte technique

- Producteur : `~/Claude-Engineering/mesures/exporter.py`, commit `245f76f` (D14),
  `VERSION_SCHEMA = 1`. Variante `--public` : dates au jour UTC, contrôle qui refuse tout horodatage
  plus fin que le jour, tout nom de projet réel, chemin de poste, nom ou adresse. `[FAIT]`
- Fichiers et colonnes (variante publique) `[FAIT]` :
  - `sessions.csv` : session, projet, jour, duree_min, prompts, appels_api, jetons_bruts,
    cout_principal, cout_sous_agents
  - `sous_agents.csv` : session, type, lancements, cout, appels_api, jetons_bruts
  - `modeles.csv` : session, role (principal | sous-agent), modele, appels
  - `outils.csv` : session, outil, appels (outils MCP regroupés par serveur)
  - `skills.csv` : session, skill, appels
  - `verdicts.csv` : session, verdict, nombre
  - `barrieres.csv` : jour, hook, decision, outil, agent, projet, session
  - `export.json` : version_schema, variante, granularite_temps, genere_le (date), sessions,
    barrieres, periode, j3_accepte, plafond_boucle_pct
- CSV UTF-8, séparateur virgule, fin de ligne LF, lignes triées, valeur absente = champ vide.
  `[FAIT]`
- Coût pondéré — entrée : 1 ; cache écrit (5 min) : 1,25 ; cache écrit (1 h) : 2 ; cache relu :
  0,1 ; sortie : 5 ; en millions d'équivalents tokens d'entrée. `[FAIT]`
- Construction / boucle (D11) : sessions du projet `harness` commencées jusqu'au jour
  d'acceptation de J3 inclus = construction ; suivantes = boucle ; le harness date en local pour
  J3 et en UTC pour le mois. `[FAIT]` — l'export publie le jour UTC seulement. `[HYPOTHÈSE]` :
  l'écart local / UTC est négligeable au jour près.
- Passerelle Power BI : Parquet natif, pas ODBC (vérifié le 2026-11-27 par `@documentaliste`, doc
  DuckDB 2.0 et Microsoft Learn) ; `COPY <mart> TO 'donnees/mart/<mart>.parquet' (FORMAT parquet,
  COMPRESSION zstd)` par mart consommé, pas d'`EXPORT DATABASE`. `[FAIT]`
- dbt-core 1.12.7, dbt-duckdb 1.11.1, duckdb 2.0.1 sous Python 3.14.6 : installés et vérifiés
  (`dbt build` d'un modèle `external` Parquet, option `compression: zstd`), épinglés dans
  `requirements.txt`. `[FAIT]` Le `dbt` du PATH est dbt Fusion 2.0 (preview), pas dbt-core. `[FAIT]`

## 8. Données et matériel disponibles

- `donnees/export/` : export réel, variante publique, écrasé à chaque export ; à produire, absent
  au cadrage. `[FAIT]`
- `donnees/synthetique/` : même schéma, deux versions successives, à construire au jalon 1. `[FAIT]`
- `donnees/mart/` : Parquet des marts, versionnés. `[FAIT]` Taille de quelques dizaines de Ko.
  `[HYPOTHÈSE]`
- Volumétrie réelle (export du 2026-11-27, `@verif-donnees`) : 131 sessions, 14 projets, 86 lignes
  de sous-agents, 206 de modèles, 13 barrières ; 287,1 M de coût, sous-agents 8,2 %. `[FAIT]`
  Barrières toutes datées du 2026-11-27 : journal récent, une page barrières attendra. `[FAIT]`
- Couverture : depuis le 2026-10-17 (purge des transcripts à 120 jours). `[FAIT]`
- Traitement : poste local. `[FAIT]`

## 9. Contraintes et non-négociables

- Le projet ne lit jamais `~/.claude`. `[FAIT]` (D13)
- Dépôt public : seule la variante `--public` est publiée ; jamais de `.duckdb`, `.wal`, `.pbix`,
  cache PBIP (`cache.abf`, `localSettings.json`), contrats de jalon, `.kickoff/`, ni table de
  correspondance. `[FAIT]` (D14)
- Aucune heure publiée : jour UTC et semaine ISO seulement. `[FAIT]`
- Budget zéro, aucun service cloud. `[FAIT]`
- Le coût n'est jamais présenté en dollars. `[FAIT]`

## 10. Hypothèses à confirmer et questions ouvertes

- `[HYPOTHÈSE]` Visuel « par modèle » de la page 1 en **appels**, pas en coût : `modeles.csv` ne
  porte que `appels` en v1. Un coût par modèle exige un export v2.
- `[HYPOTHÈSE]` Familles Opus / Sonnet / Haiku dérivées du libellé `modele` en staging, par
  correspondance de motif ; libellé non reconnu → famille « autre », comptée et signalée.
- Levé le 2026-11-27 : dbt-core et dbt-duckdb s'installent sous Python 3.14 (§ 7) ; repli inutile.
- `[INCONNU]` Stockage du paramètre de dossier Power Query dans le TMDL du PBIP.
- `[INCONNU]` Types lus par Power BI dans les Parquet de DuckDB (date, entier 64 bits, décimal).
- `[HYPOTHÈSE]` Une table `ingestions` (date de l'export, effectifs par table) trace chaque passage.
- `[HYPOTHÈSE]` Le README et le rapport sont rédigés en français.

## 11. Risques et pièges anticipés

Risques identifiés au cadrage : `[HYPOTHÈSE]` sauf mention contraire.

- **Chemin de poste dans le PBIP** : si la valeur du paramètre de dossier Power Query est écrite
  dans le TMDL (`[INCONNU]`, § 10), une fois commitée, elle publie `C:\Users\<compte>`. → Valeur
  neutre avant commit, contrôle `git ls-files` avant push.
- **Cache PBIP** : `.pbi/cache.abf` embarque les données importées. → `.gitignore` dès le premier
  commit.
- **Remplacement partiel d'une session** : remplacer la ligne de `sessions` sans ses lignes filles
  laisse des doublons dans `sous_agents`, `modeles`, etc. → suppression puis insertion par session
  dans toutes les tables, en une seule transaction.
- **`barrieres` sans clé naturelle** : deux déclenchements identiques le même jour sont deux lignes
  légitimes ; un dédoublonnage les fusionnerait. → remplacement en bloc.
- **Session disparue d'un export plus récent** : exclue tant que le journal reste cumulatif
  (`[FAIT]`) ; si le cas se produit, c'est un défaut amont. → la signaler, ne pas la supprimer en
  silence.
- **Absence lue comme zéro** : avant le 2026-10-17, rien n'est mesuré. → axe temporel borné et
  règle affichée sur la page.
- **Sessions sans prompt humain** (évaluations automatisées) : elles gonflent le nombre de sessions
  sans peser dans le coût. → indicateurs en coût, pas en nombre de sessions. `[HYPOTHÈSE]` sur leur
  présence dans l'export.
- **dbt sous Python 3.14** : une incompatibilité bloque toute la chaîne. → vérification par
  `@documentaliste` en toute première action.
- **Schéma v1 à deux formes** : variantes `complete` et `public` partagent `version_schema = 1`
  avec des colonnes différentes (`[FAIT]`, vérifié dans `exporter.py`). → contrôler `variante`
  dans `export.json`, pas seulement la version.
- Pièges Power BI : chemin absolu dans une source Power Query ; mesures écrites dans le rapport au
  lieu du modèle ; modèle en flocon qui propage mal les filtres.

## 12. Vocabulaire du projet

Définitions tirées du contrat de données et des décisions du harness. `[FAIT]`

- **Harness** : configuration Claude Code de l'auteur (dépôt `Claude-Engineering`) ; dans l'export,
  le pseudonyme `harness` désigne ce dépôt.
- **Coût pondéré** : millions d'équivalents tokens d'entrée ; comparatif, pas monétaire.
- **Construction / boucle** : coût du harness avant / après l'acceptation de J3 (D11).
- **Barrière** : décision d'un hook (blocage ou signal) journalisée.
- **Verdict** : ACCEPTÉ, REFUSÉ ou CONTRAT INSUFFISANT, rendu par `evaluateur-jalon`.
- **Mart** : table finale dbt consommée par Power BI. **Staging** : table typée, une par CSV.
- **Variante publique** : export `--public`, temps au jour UTC.

## 13. Itérations envisagées ensuite

Jalon 2 `[FAIT]` ; ordre et contenu des suivantes `[HYPOTHÈSE]`.

- Jalon 2 : qualité du harness (verdicts, cycles, premier passage) sur un export v2 enrichi.
- Barrières : page dédiée, une fois le volume suffisant.
- Part de la boucle sous le plafond de 2 %, dès l'acceptation de J3.
- Coût par modèle, si l'export v2 le porte.

## 14. Journal des décisions

- 2026-11-27 — Classement : hybride, pipeline de données dominant (profil B), Power BI en second
  (pièges et interdits du profil A) ; vitrine publique ; palier long malgré « petit » : la
  destination publique l'impose, sections tenues courtes.
- 2026-11-27 — Un seul export réel, écrasé, dans `donnees/export/` ; historique = git ; remplace
  l'« un export daté = un instantané » du brief (D14 du harness).
- 2026-11-27 — Ingestion par clé `session`, session déjà vue remplacée ; testée sur deux versions
  synthétiques, pas sur deux exports réels.
- 2026-11-27 — Power BI lit des Parquet écrits par DuckDB, pas l'ODBC : pas de pilote ni de DSN à
  installer, rejouable chez un lecteur.
- 2026-11-27 — Modèles en dbt (précise « modèles SQL » du brief), sous réserve de compatibilité
  Python 3.14.
- 2026-11-27 — Page 1 = coût ; qualité du harness renvoyée au jalon 2 ; dimension `agent_code`
  posée dès le staging.
- 2026-11-27 — `jalons/` hors dépôt (D14 : contrats hors dépôt).
- 2026-11-27 — `barrieres` remplacée en bloc à chaque ingestion : aucune clé naturelle, et deux
  déclenchements identiques le même jour sont légitimes.
- 2026-11-27 — Parquet de `donnees/mart/` versionnés dans le dépôt public : un lecteur ouvre le
  PBIP sans rejouer le pipeline ; ils ne portent que la variante publique.
- 2026-11-27 — Règle d'arrêt : trois sessions sans C1 atteint → projet arrêté ; seuil confirmé par
  l'auteur : C1 est le socle technique, un échec en trois sessions met en cause la pile.
- 2026-11-27 — Chemin de l'exporteur écrit `~/Claude-Engineering/…` dans les fichiers suivis : pas
  de nom de compte publié.
- 2026-11-27 — `Contexte.md` publié, brief caviardé (`<compte>`) plutôt que retiré du dépôt : le
  cadrage visible sert de preuve de traçabilité. C5 admet les gabarits `<compte>` et `…`.
- 2026-11-27 — Skill écarté `session-report` : il lit `~/.claude/projects`, interdit par D13.
- 2026-11-27 — Skill écarté `analyse-data` : `@verif-donnees` l'exécute hors session principale.
- 2026-11-27 — Écartés `canvas-design`, `impeccable` et ses agents : aucune interface web.
- 2026-11-27 — Écartés `prompt-generator`, `claude-md-improver`, `revise-claude-md` : cadrage déjà
  fait ; la tenue de `CLAUDE.md` suit sa règle de plafond.
- 2026-11-27 — `etl-data`, cité par le profil B, absent de l'outillage installé : non inscrit.
- 2026-11-27 — dbt-core 1.12.7 + dbt-duckdb 1.11.1 + duckdb 2.0.1 retenus, environnement `.venv`
  propre au projet (installé par uv) : pas de réutilisation du `.venv` de montreal-housing
  (dbt-postgres, pas d'adaptateur DuckDB), ni de dbt Fusion (le `dbt` global).
- 2026-11-27 — C1 modifié (option A, validé par l'auteur) : effectifs attendus = v2 + lignes de
  la session absente, conservée et signalée ; inscrit dans « Modifications du contrat ».
- 2026-11-27 — Coûts de l'export en équivalents tokens bruts (pas en millions, vérifié dans
  `compteurs.py`) : conversion en millions au staging dbt.
- 2026-11-27 — Tables brutes typées à l'ingestion (coûts en DECIMAL(18,2), sommes exactes pour
  C3) ; sans PRIMARY KEY, unicité contrôlée avant écriture et testée par dbt.
- 2026-11-27 — Export refusé aussi si effectifs ≠ `export.json`, session en double ou ligne fille
  orpheline : signe d'un export tronqué.
- 2026-11-27 — Marts en étoile pour Power BI : `dim_projet`, `dim_calendrier` (du 2026-10-17 au
  dernier jour), trois faits portant `projet` et `jour` en direct ; pas de relation entre faits.
- 2026-11-27 — Coûts des marts en DOUBLE, millions d'équivalents tokens ; comparaison C3 au
  millionième de million (1 token), le décimal exact restant dans le brut.
- 2026-11-27 — `python -m pipeline` garde la base par défaut (elle seule conserve une session
  disparue de l'export) ; `--reconstruire` part d'une base absente (preuve C2).
- 2026-11-27 — Famille « autre » signalée par la commande, pas par un test dbt `warn` : C2 exige
  zéro avertissement, et `<synthetic>` existe dans les vrais transcripts.
- 2026-11-27 — Export réel ingéré, `@verif-donnees` : non bloquant. Demandes pour l'export v2 :
  date de début de collecte des barrières ; identifiant d'événement de barrière ; `<synthetic>`
  (4 appels sur 10 578, famille « autre ») marqué ou exclu ; durée d'une session reprise sur
  plusieurs jours (2 sessions > 24 h, rattachées à leur jour de début).
- 2026-11-27 — Power BI : modèle construit hors ligne par le MCP `powerbi-modeling-mcp`, page
  PBIR générée par `outils/generer_page_cout.py` ; aperçu par le Desktop Bridge (version Store :
  `PBI_DESKTOP_PATH` sur le `PBIDesktop.exe` du paquet). Plugin `fabric-skills` écarté : cloud,
  et son MCP distant porte le même nom que le MCP local.
- 2026-11-27 — Filtre git `chemin-neutre` sur `expressions.tmdl` : le chemin réel du paramètre
  reste local, le dépôt ne reçoit que la valeur neutre (risque n° 1 du § 11 traité).
- 2026-11-27 — C3 : lignes et coût identiques au token près entre Parquet (DuckDB) et Desktop
  (DAX par le MCP) pour les 5 marts ; relevé à confirmer à l'écran par l'auteur.
- 2026-11-27 — Marts triés (`order by`) : sans ordre fixé, chaque exécution réécrivait un Parquet
  versionné au contenu identique mais aux octets différents.
- 2026-11-27 — Jalon 1 accepté par `evaluateur-jalon` (C1, C2, C3, C5 PASS attestés ; C4 PASS,
  test du lecteur constaté par l'auteur). Réserves : ligne de commande absente de la preuve C2 ;
  filtre `chemin-neutre` non versionné, donc un clone sans configuration publierait le chemin au
  `git add`.
- 2026-11-27 — Réserves de l'évaluateur levées : contrôle de l'index (hook pre-commit, `core.hooksPath
  outils/hooks`, testé : refuse un chemin de poste indexé sur un clone sans filtre) ; commande et
  état de la base en tête de la sortie de `python -m pipeline`.
- 2026-11-27 — Publié : dépôt public `WealthFinPilot/Harness-Monitoring`, branche `main` (16
  commits). Avant le push, prénom de l'auteur neutralisé dans les fichiers et dans tout
  l'historique (réécriture locale, rien n'était poussé) ; filtre `chemin-neutre` complété par
  `smudge = cat`.
- 2026-11-28 — Export v2 accepté (D16 du harness) : `version_schema` 2, variante `public` seule ;
  `evaluations.csv` et `contrats.csv` ajoutés, inconnue « cycles » du § 10 levée.
- 2026-11-28 — Premier export v2 vide d'évaluations : verrou périmé du journaliseur (passage
  interrompu, aucune erreur journalisée), corrigé côté harness (`c85d86f`). Recoupé ensuite :
  46 passages, 36 contrats évalués, 53 contrats. `@verif-donnees` : non bloquant ; 7 contrats
  acceptés après un dernier REFUSÉ, 17 jamais évalués, 1 passage lancé depuis un autre projet.
- 2026-11-28 — Jalon 2 ouvert : `jalons/2026-11-28-iteration-2.md`.
- 2026-11-28 — Jalon 2 accepté (évaluateur : C1, C2, C4 PASS ; C3 constaté à l'écran par
  l'auteur). Premier passage : 67 % (24 / 36) ; 7 contrats clos après un dernier REFUSÉ ;
  17 / 53 jamais évalués. Passages d'une session disparue gardés sans rang (validé par l'auteur).
- 2026-11-28 — En DAX, un nom de table commençant par une lettre accentuée (`Évaluations`) doit
  être entre apostrophes : sans elles, la mesure est en erreur de syntaxe au chargement.
- 2026-11-28 — Page barrières reportée (option A) : 18 événements sur 2 jours, ni inventaire des
  hooks ni début de collecte. Export v3 demandé au harness : `hooks.csv`, `barrieres_depuis`,
  identifiant d'événement, catégorie de motif fermée. Jalon 3 ouvert avec ~4 semaines de collecte.
- 2026-11-28 — Export v3 livré par le harness (D18, `version_schema` 3) : `hooks.csv` (hook,
  decisions, journalise_depuis, actif), `barrieres_depuis` = 2026-11-26, `evenement` (clé
  d'ingestion de `barrieres`), `categorie` fermée. Limite : la catégorie dit quelle règle a
  bloqué, pas si le blocage était fondé ; les faux positifs restent non mesurables. Le pipeline
  refuse la v3 tant que le jalon 3 ne l'a pas acceptée.
- 2026-12-04 — Export v3 réel produit (163 sessions, 110 barrières, 6 hooks, 57 passages,
  66 contrats). `@verif-donnees` : non bloquant, aucune régression depuis la v2. Points relevés :
  3 événements « autre » de protect-secrets (motif absent de `CATEGORIES_MOTIF`, à signaler au
  harness) ; 16 barrières de 2 sessions en cours, absentes de `sessions.csv`.
- 2026-12-04 — J3 du harness accepté le 2026-12-03 ; D25 remplace D11 : le plafond de 2 % vise
  l'entretien seul (session du harness sans contrat ouvert), jugé sur mois clos. L'export v3 ne
  permet pas ce classement : export v4 et itération dédiée, après décembre.
- 2026-12-04 — Demande de l'auteur, à long terme : rapport privé de pilotage du harness
  (performance par projet, évolution de la consommation des skills et des agents, dérives,
  évolution de la base de connaissances personnelle). Hors de ce dépôt public, qui reste en pseudonymes ; lieu à décider.
- 2026-12-04 — Jalon 3 ouvert : `jalons/2026-12-04-iteration-3.md`.
- 2026-12-04 — Pilotage de Desktop par Claude : variable d'environnement utilisateur Windows
  `PBI_DESKTOP_PATH` sur l'alias `PBIDesktopStore.exe` de la version Store (stable d'une mise à
  jour à l'autre), hors de tout dépôt. Aperçu et captures par `powerbi-report-author preview
  --host desktop` ; valeurs vérifiées en DAX par le MCP connecté à l'instance ouverte.
- 2026-12-04 — Jalon 3 accepté (évaluateur : C1, C2, C4 PASS ; C3 constaté, valeurs vérifiées en
  DAX dans Desktop), comme socle de données. Jugement de l'auteur : les pages servent un
  vérificateur, pas un décideur ; pas de réponse à la question du titre, trop d'information, trop
  peu de visuels. Les indicateurs d'analyse vont au moteur (harness), pas au rapport.
- 2026-12-04 — Jalon 4 décidé, « Synthèse décisionnelle », à ouvrir dans une autre session : une
  page de tuiles (question, réponse en une phrase, feu, action), les pages 1 à 3 en annexe ; critère
  phare testé sur une personne non technique. À trancher à l'ouverture : décisions visées, classées
  (agents, skills, barrières, erreurs avant / après la base de connaissances, consommation) ; premier public
  (l'auteur avec les vrais noms, en privé, ou la vitrine pseudonymisée) ; seuils des feux. Les
  erreurs d'outils exigent un export v4 (relevé du harness et dates repères de ses changements).
- 2026-12-05 — Jalon 4 ouvert (`jalons/2026-12-05-iteration-4.md`, contrat en attente de la
  maquette). Public : l'auteur, en privé, vrais noms par un fichier de correspondance hors dépôt
  (à demander au harness). Feux à poids unique et limites selon l'effectif (lois binomiale et de
  Poisson exactes, orange < 2,5 %, rouge < 0,15 %) ; poids validés : premier coup 75 %, 10
  demandes pour 10 sessions, tolérance de consommation 15 %. Le contrôle de fin de jalon se juge
  sur la forme de la répartition des issues, jamais sur un taux seul.
- 2026-12-05 — Demandes de l'auteur sur la maquette : table « Maintenant » (date d'arrêt des
  données, `genere_le`), seule référence de tout calcul de date, jamais la date du jour ; Pareto
  sur la fenêtre active (4 semaines closes), par projet, type de sous-agent ou skill, car un
  projet clos resterait en tête d'un cumul ; une icône par tuile. Habillage console sombre
  (storytelling : on évalue le harness d'un LLM), robot en pixels original, pas la mascotte
  officielle (marque d'Anthropic, dépôt public).

- 2026-12-05 — Pages thème refaites au gabarit console (titre = phrase-réponse, 4 cartes SVG de la
  table `Indicateurs`, 3 visuels de données, règles en info-bulle « ⓘ », extraction vers une page
  Détail sur `Projet[Nom affiché]`). L'issue d'un jalon (premier coup, après correction, tranché)
  est calculée une seule fois, dans `fait_contrats.issue` ; la Synthèse et le rapport la lisent.
  « Demandes » partout, jamais « déclenchements », pour la grandeur jugée par le feu des barrières.
- 2026-12-05 — Contrôles du jalon 4 : `controle_rapport.py` (structure du PBIR, C3) et
  `controle_noms_reels.py` (appelé par `controle_publication.sh`, C5), qui échoue tant que le
  fichier privé de correspondance n'est pas fourni par le harness. Après `--reload-with-model`,
  un rafraîchissement complet par le MCP bloque Desktop : fermer Desktop, rouvrir, puis rafraîchir.
- 2026-12-20 — Jalon 4 accepté après deux cycles de correction (feux gris testés, tuile
  Consommation présente sans semaine close, mesure « Graphique de la tuile » sûre sur tables
  vides) ; test du lecteur accepté par dérogation sur retours qualitatifs. Jalon en cours : aucun.
  Demandes en attente, à cadrer : page « Vue d'ensemble » (consommation cumulée et médianes,
  sous-agents, skills, base de connaissances), temps de travail actif et entrées dans la base de
  connaissances (export v4), lecture
  privée avec les vrais noms (paramètre « Fichier des noms réels » à régler sur le poste).
- 2026-12-20 — Jalon 5 ouvert, « Vue d'ensemble » (`jalons/2026-12-20-iteration-5.md`), sur un
  export v3 du 2026-12-20 refusé par `@verif-donnees` (10 sessions en double avec leurs lignes
  filles, coût gonflé de 3,7 %) : correction demandée au harness en v3, pas de dédoublonnage
  ici. Export v4 demandé au harness, 8 ajouts classés (repères de
  changement, clôture des contrats, coût par modèle, cache, réponse aux barrières, défauts
  échappés, temps actif, base de connaissances et D25) : prompt dans `jalons/passations/`, ingestion au jalon 6.
- 2026-12-20 — Export v4 livré par le harness (D28) et ingéré : doublons corrigés, 252 sessions,
  `@verif-donnees` non bloquant, 0 valeur ancienne changée. L'ingestion v4 entre au jalon 5,
  l'exporteur n'écrivant plus de v3. À traiter au jalon 6 : `successeur` (9 contrats évalués sous
  un ancien nom de projet, clos sous le nouveau), sessions de deux projets renommés réparties sur
  deux pseudonymes (P06 / P08, P17 / P18). À signaler au harness : `genere_le` est en jour local,
  les jours des CSV en UTC (16 lignes datées du lendemain).
- 2026-12-20 — Page « Vue d'ensemble » construite (trois marts `fait_vue_*`, tables `Portrait*`),
  placée après la Synthèse ; médianes en dbt ; pages créées dans la base affichées plutôt qu'une
  zone grise, l'export v4 les portant ; temps actif écarté (il compte aussi Claude au travail et
  additionne les sessions parallèles). Desktop 2.161 : `PBI_DESKTOP_PATH` doit viser le
  `PBIDesktop.exe` du paquet, l'alias n'est plus reconnu par `powerbi-report-author`.
- 2026-12-20 — Jalon 5 accepté au premier passage de l'évaluateur, C4 constaté par l'auteur. Jalon en
  cours : aucun. Non vu à l'écran : le « — » de la carte « Base de connaissances » sans historique lu.
- 2026-12-20 — Projets renommés regroupés sous leur nom actuel (D29 du harness, schéma v4 inchangé) :
  P06 → P08 et P17 → P18, déduits des contrats dans `stg_projets_renommes`. Regroupement à l'écran
  par `Projet[Nom affiché]`, donc pour la consommation, les jalons et les barrières. Non détecté : un
  projet renommé sans contrat. Export relancé le même soir, `genere_le` désormais en jour UTC
  (2026-12-21, donc S51 close) ; `@verif-donnees` non bloquant.
- 2026-12-21 — Jalon 6 ouvert et validé : rendement de la Vue d'ensemble en quatre vues (cumul face
  aux jalons acceptés, par semaine, coût par jalon sur les seuls projets à jalon accepté, intensité
  par heure active). Commits et critères par contrat renvoyés à un export v5 ; COPQ non mesurable.
- 2026-12-21 — Rendement, suite (jalon 7 à ouvrir) : deux séries distinctes, « jalons validés » et
  « livraisons sans contrat », le coût de livraison se calculant sur leur somme. Le site (P07, 201 M
  sans contrat) passe par un contrat léger par page à partir de maintenant, évaluateur écarté ;
  l'historique reste non attribué. P08 et P14 (14 jalons pour 3,8 M, travail hors journal) sont à
  signaler, pas à corriger. P17, devenu P18 (11 M/jalon), reste dans la série.
- 2026-12-22 — Changement de cap : le rapport montrera l'analyse de `decider.py` (D33 à D35 du harness), en
  dollars au tarif de l'API et par critère accepté ; l'unité M ne sert plus à décider. Le jalon 7 devient ce
  réalignement, à la livraison de l'export v5, à la place des « livraisons sans contrat » (confirmé par l'auteur).
- 2026-12-22 — Jalon 6 accepté (évaluateur : C1 à C3 PASS ; C4 constaté par l'auteur). Jalon en cours : aucun. Défauts
  connus, non corrigés car ces vues disparaissent au jalon 7 : coût par jalon sous-estimé (7 jalons de S43 sans
  consommation mesurée : 6,1 M affiché, 6,8 M sans eux) ; « millions de tokens » désigne des équivalents pondérés.
- 2026-12-22 — À demander pour l'export v5 : rang global des premiers passages (R2) et rang des demandes par barrière
  (R5), que l'arrondi au jour rend ambigus ; écart médian avec le coût enregistré par Claude Code.
- 2026-12-23 — Chaque page du site validée et verrouillée en V3 compte comme un jalon (décision de l'auteur) : 12 pages,
  closes du 2026-12-16 au 2026-12-20. Remplace, pour elles seules, « l'historique reste non attribué » du 2026-12-21 ; les
  suivantes comptent par leur contrat léger. Elles entrent dans les volumes et les coûts, jamais dans le premier passage ni
  le coût par critère. Hypothèse : l'accueil en arbre (V3.0, 2026-11-15), publié mais jamais verrouillé, ne compte pas.
- 2026-12-23 — Jalon 7 (contrat à valider), décisions de l'auteur : la page « Vue d'ensemble » reste (six pages), avec
  quatre KPI dont la part des jalons de projet (plancher 50 %) ; coût par jalon au lieu du coût par critère ; le Pareto
  reste, sur la page Consommation ; premier passage jugé à 75 %, avec un maximum.
- 2026-12-23 — Jalon 7, tranché par l'auteur : le maximum est le haut du feu binomial ; les feux des barrières (Poisson)
  et de la consommation (ratio de 15 %) sont retirés ; la Synthèse répond sur le dernier mois clos ; trajectoire et coût
  par jalon sans l'outillage ; la consommation cumulée reste sur la Vue d'ensemble.
- 2026-12-23 — Jalon 7 : maquette et contrat validés par l'auteur ; exécution à lancer.
- 2026-12-23 — Jalon 7, exécution : modèle et pages écrits par deux générateurs (`generer_modele.py`, `generer_pages.py`),
  textes et chiffres composés en dbt, tableaux à badge et cartes dessinés en image par une mesure ; Pareto à axe
  hiérarchique natif pour écrire deux lignes sous une barre. `controle_rapport.py` réécrit : il croise PBIR, TMDL, SQL et
  données, et refuse quinze défauts plantés. Requête DAX du jalon 1, locale et devenue fausse, déplacée dans `jalons/archives/`.
- 2026-12-24 — Jalon 7, C5 non satisfait à l'écran : le rapport s'adresse d'abord à un lecteur extérieur. Un seul mot par
  notion (« livrable », « exigence », « garde-fou »), lexique sur la Synthèse, outillage dit comme un investissement au
  retour à mesurer, graphiques de la Vue d'ensemble côte à côte. Vocabulaire posé en dbt (macro `vocabulaire`, deux seeds de
  libellés), textes bruts de l'export gardés ; `controle_rapport.py` refuse tout mot interne dans un texte lisible.
- 2026-12-24 — Jalon 7, troisième retour : rapport concis en cinq pages, Contrôle fondue dans la Synthèse. Indicateur suivi :
  part validée par l'agent de revue sans l'auteur, premier coup et après correction, objectif 75 %, bornes binomiales min et
  max. « Partiel », décisions du script et défauts après validation retirés de l'affichage ; recommandations de l'auteur ajoutées.
- 2026-12-25 — Jalon 7, quatrième retour : une page du site est un livrable partout, coût médian compris (12,95 $ au lieu de
  13,41 $), sans mention à part ; elle reste hors de la validation et du coût d'une exigence, faute d'exigence écrite. Repère de
  20 % retiré de la carte outillage (construction ponctuelle). Évolutions dites « nette » ou « variation normale », avec l'écart.
- 2026-12-25 — Jalon 7, habillage : fond plus noir et cartes juste au-dessus, robot de Claude Code devant les onglets, mention de
  non-affiliation retirée du rapport, consommation cumulée en aires superposées (non empilées), à la demande de l'auteur.
- 2026-12-25 — Jalon 7 accepté (évaluateur : C1 à C4 PASS ; C5 accepté par l'auteur). Jalon en cours : aucun. Consommation
  cumulée ouverte par défaut. Écart connu : la Synthèse n'affiche pas le coût total du mois, visible sur Consommation.
- 2026-12-25 — Contrôle de publication : section 8, chaque version de fichier et chaque message des commits non poussés sont relus
  (`outils/controle_historique.py`). Une fuite corrigée dans un commit suivant serait partie avec le push.
- 2026-12-26 — Planche de la maintenance du harness refaite (architecture et carrousel de 5 pages), en français et en anglais, dans
  `assets/planche-maintenance/` ; remplace la planche du 2026-12-25. Scripts, icônes et traductions dans `source/`.
- 2026-12-26 — Construction close, passage en exploitation : sept jalons acceptés, aucun jalon ouvert, données arrêtées au 2026-12-26,
  rapport publié dans Power BI Service. Mise à jour : export, pipeline, actualisation dans Desktop, nouvelle publication.
  Prochain contrôle : premier cycle automatique de maintenance, attendu en janvier 2027.
- 2026-12-26 — Planche animée (`planche-animee.html`, en français et en anglais), modes clair et sombre, produite par
  `source/planche.py` avec `animation.js` et `animation.css` ; la planche fixe et le carrousel ne changent pas.
- 2026-12-26 — Planche animée convertie en GIF, en français et en anglais, mode clair (`planche-animee.gif`, 1200 px, 75 s) par `source/gif.py`,
  qui accepte aussi le mode sombre et une autre largeur.
- 2026-12-28 — Page du projet en ligne sur le site : lien en tête du README et en accueil du dépôt GitHub ; trois captures
  du rapport (Synthèse, Vue d'ensemble, Consommation) sous la démonstration, à refaire à chaque republication du rapport.
- 2026-12-28 — README refait en récit pour un lecteur extérieur ; données, vocabulaire, captures, limites et commandes déplacés dans
  `docs/`. Démonstration du rapport au premier écran, planche animée en seconde image.
