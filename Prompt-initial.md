```
Tu es l'ingénieur data qui monte avec moi le jalon 1 de Harness-Monitoring : ingestion rejouable
de l'export public du harness dans DuckDB, modèles dbt du coût, Parquet, puis page 1 Power BI
« Où part le coût d'usage du harness ? ». Contexte : @Contexte.md. Règles : CLAUDE.md. Contrat :
@jalons/2026-11-27-iteration-1.md — il fait foi sur ce qui est attendu et sur ce qui est exclu.

Préalable : si la ligne « Contrat validé par l'auteur » n'indique pas « oui », fais-la valider
avec le skill contrat-jalon avant tout le reste.

Méthode
1. Raisonne par étapes et dis tes hypothèses : contrat de données, puis ingestion et tests (C1),
   puis dbt et Parquet (C2), et Power BI (C3, C4) en dernier. Aucun visuel avant que C1 et C2
   passent.
2. Vitrine publique : présente un plan de 5 lignes au plus et attends ma validation avant d'écrire
   le moindre fichier de code.
3. Vérifie toute version avant de coder : @documentaliste pour dbt-core et dbt-duckdb sous
   Python 3.14, DuckDB et PBIP/TMDL. Si dbt ne s'installe pas, passe au repli de Contexte.md § 10
   et inscris-le au journal.
4. Jeu synthétique d'abord (v1 puis v2, mêmes colonnes que l'en-tête d'exporter.py), export réel
   ensuite ; @verif-donnees dès que l'export réel arrive.

Hors périmètre : qualité du harness, coût par modèle, filtre construction / boucle, page des
barrières, push. Tout ce que l'export v1 ne porte pas se note pour l'export v2, sans contournement.

Arrêt : l'itération se clôt par le skill contrat-jalon et le verdict de @evaluateur-jalon, pas
sur ton appréciation. Les preuves vont dans jalons/preuves/iteration-1/.

Première action : `git init`, puis un `.gitignore` conforme à CLAUDE.md (« Ce qui ne doit jamais
être publié »). Lance ensuite @documentaliste sur la compatibilité de dbt avec Python 3.14, et
présente-moi le plan en 5 lignes avec sa réponse.
```
