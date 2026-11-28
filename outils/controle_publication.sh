#!/usr/bin/env bash
# Contrôle de publication (critère C5 du jalon 1). Code de sortie 1 au moindre contrôle en échec.
#
# Deux modes :
#   bash outils/controle_publication.sh          contrôle complet : dernier commit (HEAD) ET index
#                                                (preuve C5, et avant chaque push) ;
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
    echo "le filtre chemin-neutre n'est pas configuré sur ce clone (voir README, « Ouvrir le rapport Power BI »)."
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
echo "== 3. Horodatages plus fins que le jour dans les CSV de donnees/ (HEAD)"
if git grep -nE "$HEURE" HEAD -- 'donnees/*.csv' 'donnees/**/*.csv'; then echo "ÉCHEC"; echec=1; else echo "aucun"; fi

echo
echo "== 4. Variante de l'export réel"
git grep -n '"variante"' HEAD -- donnees/export/export.json
git grep -q '"variante": "public"' HEAD -- donnees/export/export.json || { echo "ÉCHEC"; echec=1; }

index

echo
echo "== Fichiers suivis : $(git ls-files | wc -l)"
git ls-files

echo
[ "$echec" = 0 ] && echo "RÉSULTAT : conforme" || echo "RÉSULTAT : NON CONFORME"
exit "$echec"
