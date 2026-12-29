# Rejouer le projet

Retour au [README](../README.md).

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

## Ouvrir le rapport Power BI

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

## Contrôler le rapport

```bash
.venv/Scripts/python outils/recoupement_revue.py         # marts recalculés en Python pur depuis l'export
.venv/Scripts/python outils/controle_rapport.py          # pages, signets, mentions, aucun seuil en dur
.venv/Scripts/python outils/controle_ancienne_unite.py   # aucune trace de l'unité d'avant les dollars
```

Chacun sort en code 1 au premier écart. Le modèle et les pages sont **générés**
(`outils/generer_modele.py`, `outils/generer_pages.py`) : les phrases et les chiffres viennent des marts, le
rapport ne fait que les dessiner.
