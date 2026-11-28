# Harness-Monitoring — mesure de l'usage du harness Claude Code

## Objectif
Projet data public du portfolio : mesurer où part le coût d'usage du harness, si l'évaluateur de
jalon tient son rôle, si les barrières se déclenchent, et si la boucle d'amélioration reste sous
2 % du coût mensuel après la construction.

## Jalon en cours
Livrables : `pipeline/` (ingestion Python), `dbt/` (staging et marts du coût), `tests/`,
`donnees/synthetique/` (v1 et v2), `donnees/mart/` (Parquet), et la page 1 de `powerbi/` (PBIP)
« Où part le coût d'usage du harness ? ».
Jalon en cours : `jalons/2026-11-27-iteration-1.md` — lis-le avant de déclarer quoi que ce soit
terminé.

Ce projet s'arrête si, après trois sessions de travail, le critère C1 du jalon 1 n'est pas atteint.

## Niveau d'explication
PBIP / TMDL, passerelle Parquet et SQL propre à DuckDB (`COPY`, transactions, types) : explique,
ce sont des pratiques nouvelles.

## Source unique — contrat de données
- La seule entrée est `donnees/export/`, produit depuis Git Bash (le `~` n'y est développé que
  par le shell) par `python ~/Claude-Engineering/mesures/exporter.py --public --sortie
  donnees/export` (chemin externe, fragile : il vit dans le dépôt du harness).
- Le schéma fait foi dans l'en-tête de `exporter.py`, version 1, variante `public`. Refuse tout
  export dont `export.json` porte une `version_schema` autre que 1 ou une `variante` autre que
  `public`.
- IMPORTANT : ce projet ne lit jamais `~/.claude`, ni journal, ni transcripts, ni
  `pseudonymes.json`. Une donnée absente de l'export se demande au harness (export v2), elle ne
  s'extrait pas ici.
- L'export est cumulatif et écrasé à chaque fois : jamais de dossier daté, jamais de copie.

## Règles de modélisation
- Clé d'ingestion : `session`. Une session déjà vue est remplacée, avec toutes ses lignes filles
  (sous_agents, modeles, outils, skills, verdicts). `barrieres` n'a pas de clé naturelle : elle
  est remplacée en bloc à chaque ingestion.
- `agent_code = 'claude-code'` posé en staging ; aucune autre valeur au jalon 1.
- Temps : jour UTC et semaine ISO seulement. Aucune heure, nulle part.
- Coût : millions d'équivalents tokens d'entrée, jamais présenté en dollars.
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
PBIR) et `semantic-model-authoring` (modèle TMDL). Plus tard : `grilling` avant de cadrer l'export
v2 du jalon 2, `linkedin-post` à la mise en ligne.

## Tenue de ce fichier
Ce fichier ne contient que des règles : jamais d'historique, de compte rendu de session ni
d'avancement. Une décision ou un avancement s'écrit en une ligne dans `Contexte.md`, section
« Journal des décisions ». Plafond : 110 lignes ; avant d'ajouter une règle, en retirer une qui
échoue au test « si je la retire, Claude se trompe-t-il ? ».

Contexte détaillé : `Contexte.md`, à lire à la demande.
