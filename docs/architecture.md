# Architecture

## Le flux

L'export public pseudonymisé du harness (`donnees/export/`) est ingéré par Python dans une base DuckDB locale
(`pipeline/`), transformé par dbt en marts (`dbt/`), écrit en Parquet (`donnees/mart/`), puis lu par le rapport
Power BI (`powerbi/`).

Le détail de la chaîne, des données et des commandes est dans le [README](../README.md).

## Dossiers

Ajouter ou scinder un dossier : une ligne dans ce tableau.

| Dossier | Rôle | Publié | À la clôture |
|---|---|---|---|
| `assets/` | images du README (démonstration animée, captures du rapport) ; planche et carrousel sur la maintenance du harness, en français et en anglais, avec les scripts qui les génèrent | oui | gardé |
| `dbt/` | projet dbt : staging (une vue par CSV), modèles intermédiaires, marts en Parquet, tables de vérification, seeds (réglages, libellés, recommandations), macros et tests | oui, sauf la compilation et les journaux | gardé |
| `docs/` | architecture du projet : le flux et ce tableau | oui | gardé |
| `donnees/` | `export/` : export réel, variante publique ; `synthetique/` : jeux de test (v1, v2, cas) ; `mart/` : Parquet lus par Power BI ; base DuckDB locale, reconstruite depuis l'export | oui, sauf la base DuckDB | gardé |
| `jalons/` | contrats de jalon, preuves, maquettes et passations | non | gardé |
| `outils/` | génération du modèle et des pages du rapport, contrôles et recoupement, contrôle de publication, filtre git du chemin local, hook d'avant commit (`hooks/`) | oui | gardé |
| `pipeline/` | module Python lancé par `python -m pipeline` : ingestion de l'export, commande complète, générateur des jeux synthétiques | oui | gardé |
| `powerbi/` | rapport au format PBIP : modèle sémantique (TMDL) et pages (PBIR) ; spécification du rapport et méthode du feu (`_brief/`) | oui, sauf le cache et les réglages locaux | gardé |
| `tests/` | tests de l'ingestion, des calculs, des feux, des contrôles et de la chaîne de bout en bout | oui | gardé |
