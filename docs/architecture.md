# Architecture

## Le flux

L'export public pseudonymisé du harness (`donnees/export/`) est ingéré par Python dans une base DuckDB locale
(`pipeline/`), transformé par dbt en marts (`dbt/`), écrit en Parquet (`donnees/mart/`), puis lu par le rapport
Power BI (`powerbi/`).

```text
export public pseudonymisé (16 CSV + export.json)
  → Python : ingestion rejouable dans DuckDB (pipeline/)
  → dbt : staging typé, mesures, feux et textes du rapport (dbt/)
  → Parquet (donnees/mart/)
  → Power BI : modèle TMDL et cinq pages PBIR (powerbi/)
```

Tout s'exécute en local, sans service cloud ; seul le rapport fini est publié en ligne. Pile : Python 3.14, DuckDB 2.0, dbt-core 1.12 avec
dbt-duckdb, Power BI Desktop au format PBIP.

Les [données](donnees.md), le [rapport](rapport.md) et les [commandes](rejouer.md) ont chacun leur fiche.
Retour au [README](../README.md).

## Dossiers

Ajouter ou scinder un dossier : une ligne dans ce tableau.

| Dossier | Rôle | Publié | À la clôture |
|---|---|---|---|
| `assets/` | images du README et de la fiche du rapport (démonstration animée, captures) ; planche et carrousel sur la maintenance du harness, en français et en anglais, avec les scripts qui les génèrent | oui | gardé |
| `dbt/` | projet dbt : staging (une vue par CSV), modèles intermédiaires, marts en Parquet, tables de vérification, seeds (réglages, libellés, recommandations), macros et tests `unique`, `not_null` et de cohérence | oui, sauf la compilation et les journaux | gardé |
| `docs/` | architecture (le flux et ce tableau), données, rapport (pages, vocabulaire, limites) et mode d'emploi | oui | gardé |
| `donnees/` | `export/` : export réel, variante publique ; `synthetique/` : deux états successifs (v1, v2) et cas calculables à la main (cas) ; `mart/` : Parquet lus par Power BI ; base DuckDB locale, reconstruite depuis l'export | oui, sauf la base DuckDB | gardé |
| `jalons/` | contrats de jalon, preuves, maquettes et passations | non | gardé |
| `outils/` | génération du modèle et des pages du rapport, contrôles et recoupement, contrôle de publication, filtre git du chemin local, hook d'avant commit (`hooks/`) | oui | gardé |
| `pipeline/` | module Python lancé par `python -m pipeline` : ingestion de l'export (`ingestion.py`), commande complète (`__main__.py`), générateur des jeux synthétiques (`synthetique.py`) | oui | gardé |
| `powerbi/` | rapport au format PBIP : modèle sémantique (TMDL) et pages (PBIR) ; spécification du rapport et méthode du feu (`_brief/`) | oui, sauf le cache et les réglages locaux | gardé |
| `tests/` | tests de l'ingestion, des calculs, des feux, des contrôles et de la chaîne de bout en bout | oui | gardé |
