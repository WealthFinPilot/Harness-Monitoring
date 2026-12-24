# Harness-Monitoring — mesure de l'usage du harness Claude Code

## Objectif
Projet data public du portfolio : mesurer où part le coût d'usage du harness, si l'évaluateur de
jalon tient son rôle, si les barrières se déclenchent, et si la boucle d'amélioration reste sous
2 % du coût mensuel après la construction.

## Jalon en cours
Jalon en cours : `jalons/2026-12-23-iteration-7.md`.
Dernier jalon clos : `jalons/2026-12-21-iteration-6.md` (accepté le 2026-12-22).

## Niveau d'explication
PBIP / TMDL, passerelle Parquet et SQL propre à DuckDB (`COPY`, transactions, types) : explique,
ce sont des pratiques nouvelles.

## Source unique — contrat de données
- La seule entrée est `donnees/export/`, produit depuis Git Bash (le `~` n'y est développé que
  par le shell) par `python ~/Claude-Engineering/mesures/exporter.py --public --sortie
  donnees/export` (chemin externe, fragile : il vit dans le dépôt du harness).
- Le schéma fait foi dans l'en-tête de `exporter.py`, version 5, variante `public`. Refuse tout
  export dont `export.json` porte une `version_schema` autre que 5 ou une `variante` autre que
  `public`.
- Après chaque export, recoupe ses effectifs avec `export.json` et la dernière référence connue :
  un passage interrompu du journaliseur peut livrer un journal incomplet sans erreur.
- IMPORTANT : ce projet ne lit jamais `~/.claude`, ni journal, ni transcripts, ni
  `pseudonymes.json`. Une donnée absente de l'export se demande au harness (nouvelle version d'export), elle ne
  s'extrait pas ici.
- L'export est cumulatif et écrasé à chaque fois : jamais de dossier daté, jamais de copie.

## Règles de modélisation
- Clé d'ingestion : `session`. Une session déjà vue est remplacée, avec toutes ses lignes filles
  (sous_agents, modeles, efforts, outils, skills, sessions_contrats, verdicts, evaluations). `contrats` est remplacé par sa
  clé `contrat`, `barrieres` par `evenement`, `hooks` par `hook`, `changements` par `changement` ;
  une ligne absente de l'export est conservée et signalée. `revues`, `decisions` et `connaissances` se remplacent en bloc.
  Une barrière de session absente de `sessions.csv` (session en cours) est chargée, jamais refusée.
- Un contrat se rattache à son projet par `contrats.projet`, jamais par la session : un passage
  peut être lancé depuis la session d'un autre projet. L'ordre des passages se lit dans
  `passage`, jamais dans `jour`.
- Tout total ou classement par projet passe par `dim_projet.projet_actuel` (projets renommés, déduits
  des contrats) ; les faits gardent le pseudonyme de l'export, jamais réécrit.
- `agent_code = 'claude-code'` posé en staging ; aucune autre valeur au jalon 1.
- Temps : jour UTC et semaine ISO seulement. Aucune heure, nulle part.
- Coût : dollars au tarif public de l'API, toujours avec la mention « équivalent au tarif de l'API, pas une facture ».
- Statistique et règles de décision (intervalles, annonces de changement, `decisions.csv`) : lues dans l'export, jamais
  recalculées ici. Seule exception : le feu binomial et ses bornes min et max, `dbt/macros/lois_exactes.sql`.
- Seuils : `export.json` et `dbt/seeds/reglage_feux.csv`, réunis dans `dim_regles` ; aucun en SQL, en DAX ni dans un texte.
- Une donnée absente n'est pas un zéro : rien n'existe avant le 2026-10-17.

## Où le traitement s'exécute
Poste local uniquement. Chaîne : export pseudonymisé → Python → DuckDB → dbt → Parquet → Power BI
(PBIP). Base DuckDB locale, reconstruite depuis `donnees/export/`.
- Toujours `.venv/Scripts/dbt` (dbt-core + dbt-duckdb, `requirements.txt`) : le `dbt` du PATH est
  dbt Fusion, sans adaptateur utilisé ici.
- DuckDB 2.0 : `duckdb.sql(...)` ne porte plus `fetchone()` ; `con.execute(...).fetchone()` ou
  `.fetchall()`.
- Modèle TMDL : nom de mesure ≠ nom de colonne de la même table, casse ignorée (Desktop refuse
  d'ouvrir le PBIP ; le MCP hors ligne ne le voit pas). Après tout export TMDL par le MCP :
  `python outils/chemin_neutre.py --local` avant d'ouvrir dans Desktop.
- Modèle et pages sont générés : `outils/generer_modele.py` (TMDL), `outils/generer_pages.py` (PBIR, sans option avant de
  commiter), `outils/charte_console.py` (habillage). Les phrases et les chiffres viennent des marts `fait_titres` et
  `fait_cartes` : corriger là, jamais dans le PBIR ni dans Desktop. Puis `outils/controle_rapport.py`.
- Un enregistrement Desktop re-sérialise les pages (`$schema` 2.15, ordre des clés, `"active"`, page active). Si le diff ne montre que cela,
  `git checkout -- powerbi/HarnessMonitoring.Report` avant de commiter ; sinon, demander.

## Ce qui ne doit jamais être publié
- `*.duckdb`, `*.wal`, `*.pbix`, `**/.pbi/cache.abf`, `**/.pbi/localSettings.json`, `jalons/`,
  `.kickoff/` : tous dans `.gitignore` dès le premier commit.
- Toute variante d'export autre que `--public`, tout fichier issu de `~/.claude`.
- Tout chemin de poste (`C:\Users\…` ou `C:/Users/…`) dans un fichier suivi : la valeur du
  paramètre de dossier Power Query finit dans `expressions.tmdl` ; le filtre git
  `chemin-neutre` (`outils/chemin_neutre.py`, à configurer par clone) la neutralise au commit.
- Avant chaque push : aucun motif `AAAA-MM-JJTHH` dans les CSV, aucun chemin de poste dans les
  fichiers de `git ls-files`. Motif sûr : `git grep -nP '[A-Za-z]:[/\x5c]Users[/\x5c][^<\s\x{2026}]'`
  (`\x5c` : un `\\` tapé dans la commande arrive simple et la classe ne voit plus la barre inverse).

## Filet de sécurité
Tant que `git init` n'est pas fait, aucun retour en arrière n'est possible : ne remplace aucun
fichier sans l'avoir lu. `donnees/export/` ne s'écrit que par `exporter.py`, jamais à la main.

## Skills du projet
Prioritaires : `@documentaliste` sur dbt-duckdb, DuckDB et PBIP/TMDL ; `powerbi-report-cli` (page
PBIR) et `semantic-model-authoring` (modèle TMDL). Plus tard : `linkedin-post` à la mise en ligne.

## Tenue de ce fichier
Ce fichier ne contient que des règles : jamais d'historique, de compte rendu de session ni
d'avancement. Une décision ou un avancement s'écrit en une ligne dans `Contexte.md`, section
« Journal des décisions ». Plafond : 110 lignes ; avant d'ajouter une règle, en retirer une qui
échoue au test « si je la retire, Claude se trompe-t-il ? ».

Contexte détaillé : `Contexte.md`, à lire à la demande.
