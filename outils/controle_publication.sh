#!/usr/bin/env bash
# Contrôle de publication (critère C5 du jalon 1, C4 du jalon 2, C5 du jalon 4). Code de sortie 1
# au moindre contrôle en échec.
#
# Deux modes :
#   bash outils/controle_publication.sh          contrôle complet : dernier commit (HEAD), commits non
#                                                poussés ET index (preuve C5, et avant chaque push) ;
#   bash outils/controle_publication.sh --index  index seul, c'est-à-dire ce que le prochain
#                                                commit publierait (appelé par le hook pre-commit).
# Pourquoi l'index en plus de HEAD : le chemin réel du paramètre Power Query vit dans la copie de
# travail d'expressions.tmdl ; seul le filtre git `chemin-neutre`, configuré par clone, l'empêche
# d'entrer dans l'index. Sur un clone sans ce filtre, le contrôle de HEAD ne verrait la fuite
# qu'après le commit ; celui de l'index la bloque avant.
#
# Recherches par `git grep -P` (PCRE) : la barre inverse est écrite \x5c dans la classe de
# caractères, parce qu'un « \\ » passé à travers un appel d'outil ou un shell arrive simple et la
# classe ne reconnaît plus que « / » ; le témoin prouve, à chaque exécution, que le motif détecte
# un vrai chemin.
set -u
MODE="${1:-complet}"
CHEMIN='[A-Za-z]:[/\x5c]Users[/\x5c][^<\s\x{2026}]'   # gabarits <compte> et … admis
HEURE='[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}'
# Nom de fichier de contrat (AAAA-MM-JJ-slug) : son slug décrit le travail d'un projet privé ;
# l'exporteur le remplace par un pseudonyme (P03-C01) et ne doit jamais le laisser passer.
CONTRAT='[0-9]{4}-[0-9]{2}-[0-9]{2}-[A-Za-z]'
PYTHON="${PYTHON:-.venv/Scripts/python}"
INTERDITS='\.duckdb$|\.wal$|\.pbix$|(^|/)\.pbi/cache\.abf$|(^|/)\.pbi/localSettings\.json$|^jalons/|^\.kickoff/'
echec=0

temoin() {
  # Chemins assemblés par morceaux : le source de ce script ne doit pas contenir de chemin entier,
  # sinon le contrôle des chemins le trouverait à juste titre. Le témoin vit hors du dépôt (git
  # grep --no-index refuse un fichier extérieur au dépôt courant : on se place dans son dossier).
  local dossier n
  dossier="$(mktemp -d)"
  python -c "import sys; b=chr(92); u='Us'+'ers'; open(sys.argv[1],'w').write('a = C:'+b+u+b+'quelquun'+b+'x\nb = C:/'+u+'/autre/x\nc = C:'+b+u+b+'<compte>'+b+'x\n')" "$dossier/t.txt"
  n="$(cd "$dossier" && git grep --no-index -cP "$CHEMIN" t.txt | cut -d: -f2)"
  rm -rf "$dossier"
  echo "== Témoin : le motif doit trouver 2 lignes sur 3 (deux chemins réels, un gabarit <compte>)"
  echo "lignes trouvées : ${n:-0}"
  [ "${n:-0}" = "2" ] || { echo "ÉCHEC : motif inopérant, contrôle sans valeur"; echec=1; }
}

index() {
  # Ce que le prochain commit publierait : fichiers indexés et leur contenu indexé.
  echo
  echo "== Index : fichiers interdits"
  local f
  f="$(git ls-files --cached | grep -E "$INTERDITS")"
  if [ -n "$f" ]; then echo "$f"; echo "ÉCHEC"; echec=1; else echo "aucun"; fi
  echo
  echo "== Index : chemins de poste"
  if git grep --cached -nP "$CHEMIN" -- .; then echo "ÉCHEC"; echec=1; else echo "aucun"; fi
  echo
  echo "== Index : horodatages plus fins que le jour dans les CSV de donnees/"
  if git grep --cached -nE "$HEURE" -- 'donnees/*.csv' 'donnees/**/*.csv'; then echo "ÉCHEC"; echec=1; else echo "aucun"; fi
}

if [ "$MODE" = "--index" ]; then
  temoin
  index
  echo
  if [ "$echec" = 0 ]; then echo "RÉSULTAT : index conforme"; else
    echo "RÉSULTAT : INDEX NON CONFORME — commit refusé. Si un chemin de poste vient d'expressions.tmdl,"
    echo "le filtre chemin-neutre n'est pas configuré sur ce clone (voir docs/rejouer.md, « Ouvrir le rapport Power BI »)."
  fi
  exit "$echec"
fi

echo "== Commit contrôlé"
git log -1 --format='%h %s'
echo
temoin

echo
echo "== 1. Fichiers suivis interdits (*.duckdb, *.wal, *.pbix, .pbi/cache.abf, .pbi/localSettings.json, jalons/, .kickoff/)"
interdits="$(git ls-files | grep -E "$INTERDITS")"
if [ -n "$interdits" ]; then echo "$interdits"; echo "ÉCHEC"; echec=1; else echo "aucun"; fi

echo
echo "== 2. Chemins de poste dans les fichiers suivis (HEAD)"
if git grep -nP "$CHEMIN" HEAD -- .; then echo "ÉCHEC"; echec=1; else echo "aucun"; fi

echo
echo "== 3. Horodatages plus fins que le jour dans les CSV de donnees/ et les seeds dbt (HEAD)"
if git grep -nE "$HEURE" HEAD -- 'donnees/*.csv' 'donnees/**/*.csv' 'dbt/seeds/*.csv'; then echo "ÉCHEC"; echec=1; else echo "aucun"; fi

echo
echo "== 4. Version et variante de l'export réel"
git grep -n -E '"(version_schema|variante)"' HEAD -- donnees/export/export.json
git grep -q '"variante": "public"' HEAD -- donnees/export/export.json || { echo "ÉCHEC"; echec=1; }
git grep -q '"version_schema": 5' HEAD -- donnees/export/export.json || { echo "ÉCHEC"; echec=1; }

echo
echo "== 5. Noms de fichier de contrat dans les CSV de donnees/ et les seeds dbt (HEAD)"
if git grep -nE "$CONTRAT" HEAD -- 'donnees/*.csv' 'donnees/**/*.csv' 'dbt/seeds/*.csv'; then echo "ÉCHEC"; echec=1; else echo "aucun"; fi

echo
echo "== 6. Parquet suivis de donnees/, lus par DuckDB (compressés : grep n'y voit rien)"
# Chaque Parquet est extrait de HEAD dans un dossier temporaire, puis chaque colonne, convertie
# en texte, est cherchée pour les deux motifs (horodatage plus fin que le jour, nom de contrat).
tmp="$(mktemp -d)"
git ls-files 'donnees/*.parquet' 'donnees/**/*.parquet' | sort -u | while read -r f; do
  mkdir -p "$tmp/$(dirname "$f")"; git show "HEAD:$f" > "$tmp/$f"; echo "$f"
done
if ! PYTHONIOENCODING=utf-8 "$PYTHON" - "$tmp" "$HEURE" "$CONTRAT" <<'PY'
import sys
from pathlib import Path
import duckdb
import tempfile
racine, motifs = Path(sys.argv[1]), sys.argv[2:]


def chercher(con, dossier: Path, bavard: bool = True) -> int:
    """Nombre de couples (colonne, motif) trouvés dans les Parquet du dossier."""
    trouve = 0
    for f in sorted(dossier.rglob("*.parquet")):
        colonnes = [r[0] for r in con.execute("SELECT name FROM parquet_schema(?) WHERE num_children IS NULL OR num_children = 0", [f.as_posix()]).fetchall() if r[0] != "duckdb_schema"]
        for c in colonnes:
            for m in motifs:
                n = con.execute(f'SELECT count(*) FROM read_parquet(?) WHERE regexp_matches(CAST("{c}" AS VARCHAR), ?)', [f.as_posix(), m]).fetchone()[0]
                if n:
                    trouve += 1
                    if bavard:
                        print(f"{f.relative_to(dossier).as_posix()} : colonne {c}, {n} valeur(s) au motif {m}")
    return trouve


with duckdb.connect(":memory:") as con, tempfile.TemporaryDirectory() as t:
    # Témoin : un Parquet compressé portant un horodatage fin et un nom de contrat (valeurs
    # assemblées ici, jamais écrites dans un fichier suivi) doit donner deux trouvailles.
    temoin = (Path(t) / "temoin.parquet").as_posix()
    con.execute(f"COPY (SELECT '2026-11-28' || 'T10:00' AS a, '2026-11-01' || '-mon-jalon.md' AS b, 'P03-C01' AS c) "
                f"TO '{temoin}' (FORMAT parquet, COMPRESSION zstd)")
    n_temoin = chercher(con, Path(t), bavard=False)
    print(f"Témoin : 2 trouvailles attendues dans un Parquet compressé, {n_temoin} trouvée(s)")
    trouve = chercher(con, racine)
print(f"{len(list(racine.rglob('*.parquet')))} Parquet lus, {trouve} trouvaille(s)")
sys.exit(1 if trouve or n_temoin != 2 else 0)
PY
then echo "ÉCHEC"; echec=1; fi
rm -rf "$tmp"

echo
echo "== 7. Noms réels de projet (liste du fichier privé de correspondance, hors dépôt)"
# Sans le fichier privé, ce contrôle échoue au lieu de conclure « rien trouvé ».
PYTHONIOENCODING=utf-8 "$PYTHON" outils/controle_noms_reels.py || { echo "ÉCHEC"; echec=1; }

echo
echo "== 8. Commits non poussés : chaque version de fichier et chaque message, mêmes motifs"
# Une fuite corrigée dans un commit suivant reste publiée par le push : HEAD ne la montre plus.
printf '%s\n' "$CHEMIN" "$HEURE" "$CONTRAT" "$INTERDITS" \
  | PYTHONIOENCODING=utf-8 "$PYTHON" outils/controle_historique.py || { echo "ÉCHEC"; echec=1; }

index

echo
echo "== Fichiers suivis : $(git ls-files | wc -l)"
git ls-files

echo
[ "$echec" = 0 ] && echo "RÉSULTAT : conforme" || echo "RÉSULTAT : NON CONFORME"
exit "$echec"
