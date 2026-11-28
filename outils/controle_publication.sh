#!/usr/bin/env bash
# Contrôle de publication (critère C5 du jalon 1), sur les fichiers SUIVIS par git uniquement.
# Quatre contrôles : fichiers interdits, chemins de poste, horodatages plus fins que le jour dans
# les CSV, variante de l'export. Code de sortie 1 au premier contrôle en échec.
#
# Recherches par `git grep -P` (PCRE) : ripgrep n'est pas installé sur le poste. La barre inverse
# est écrite \x5c dans la classe de caractères, parce qu'un « \\ » passé à travers un appel
# d'outil ou un shell arrive simple et la classe ne reconnaît plus que « / » ; le témoin ci-dessous
# prouve, à chaque exécution, que le motif détecte un vrai chemin.
#
# Usage, depuis la racine du dépôt : bash outils/controle_publication.sh
set -u
CHEMIN='[A-Za-z]:[/\x5c]Users[/\x5c][^<\s\x{2026}]'   # gabarits <compte> et … admis
HEURE='[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}'
echec=0

echo "== Commit contrôlé"
git log -1 --format='%h %s'

echo
echo "== Témoin : le motif doit trouver 2 lignes sur 3 (deux chemins réels, un gabarit <compte>)"
temoin="$(mktemp -d)"
# Chemins assemblés par morceaux : le source de ce script ne doit pas contenir de chemin entier,
# sinon le contrôle 2 le trouverait à juste titre. Le témoin vit hors du dépôt (git grep
# --no-index refuse un fichier extérieur au dépôt courant : on se place dans son dossier).
python -c "import sys; b=chr(92); u='Us'+'ers'; open(sys.argv[1],'w').write('a = C:'+b+u+b+'quelquun'+b+'x\nb = C:/'+u+'/autre/x\nc = C:'+b+u+b+'<compte>'+b+'x\n')" "$temoin/t.txt"
n="$(cd "$temoin" && git grep --no-index -cP "$CHEMIN" t.txt | cut -d: -f2)"
rm -rf "$temoin"
echo "lignes trouvées : ${n:-0}"
[ "${n:-0}" = "2" ] || { echo "ÉCHEC : motif inopérant, contrôle sans valeur"; echec=1; }

echo
echo "== 1. Fichiers suivis interdits (*.duckdb, *.wal, *.pbix, .pbi/cache.abf, .pbi/localSettings.json, jalons/, .kickoff/)"
interdits="$(git ls-files | grep -E '\.duckdb$|\.wal$|\.pbix$|(^|/)\.pbi/cache\.abf$|(^|/)\.pbi/localSettings\.json$|^jalons/|^\.kickoff/')"
if [ -n "$interdits" ]; then echo "$interdits"; echo "ÉCHEC"; echec=1; else echo "aucun"; fi

echo
echo "== 2. Chemins de poste dans les fichiers suivis"
if git grep -nP "$CHEMIN" HEAD -- .; then echo "ÉCHEC"; echec=1; else echo "aucun"; fi

echo
echo "== 3. Horodatages plus fins que le jour dans les CSV de donnees/"
if git grep -nE "$HEURE" HEAD -- 'donnees/*.csv' 'donnees/**/*.csv'; then echo "ÉCHEC"; echec=1; else echo "aucun"; fi

echo
echo "== 4. Variante de l'export réel"
git grep -n '"variante"' HEAD -- donnees/export/export.json
git grep -q '"variante": "public"' HEAD -- donnees/export/export.json || { echo "ÉCHEC"; echec=1; }

echo
echo "== Fichiers suivis : $(git ls-files | wc -l)"
git ls-files

echo
[ "$echec" = 0 ] && echo "RÉSULTAT : conforme" || echo "RÉSULTAT : NON CONFORME"
exit "$echec"
