"""Planche d'architecture, 1920 x 1374, rendue en PNG à l'échelle 2."""
from commun import *

o = []
# En-tête et légende
o += [g("titre", "", txt(38, 62, "L’IA propose. Je décide.", "t", "start", font_size="50px")),
      txt(40, 93, "Mon environnement Claude Code en trois boucles : projet, second cerveau, maintenance mensuelle.", "s", "start")]
o += [f'<rect x="1056" y="37" width="40" height="26" rx="6" fill="{TUILE}" stroke="var(--trait-fort,#C9D1DB)" stroke-width="1.5"/>', txt(1106, 56, "Étape", "l", "start"),
      ico("l:claude-icon", 1196, 50, 24), txt(1216, 56, "Agent principal", "l", "start"), ico("m:robot-outline", 1380, 48, 30), txt(1402, 56, "Agent spécialisé", "l", "start"),
      badge(1578, 50, "script"), txt(1600, 56, "Script", "l", "start"), avatar(1702, 50, 17), txt(1728, 56, "Décision humaine", "l", "start")]

# Harnais
o += [zone(40, 122, 400, 780+D, "Harnais global", 58, fond="var(--zone,#F8FBFF)"),
      g("ic", "claude", ico("l:claude-icon", 122, 202, 62)),
      txt(172, 199, "Claude Code", "n", "start", font_size="23px"), txt(172, 222, "agent principal", "d", "start")]
for x, y, i, a, b in ((64, 268, "document-text", "Instructions", "contexte et règles"), (226, 268, "toolbox", "Outils", "Python, dbt, git"),
                      (64, 396, "puzzle-piece", "Skills", "procédures"), (226, 396, "lock-shield", "Hooks", "barrières")):
    o.append(tuile(x, y, 150, 116, i, a, (b,), t=48))
o += [zone(64, 540, 376, 924, "Base d’agents", 82, petit=True), txt(84, 573, "disponibles dans tous les projets", "d", "start")]
for k, (i, a, b) in enumerate((("shield-checkmark", "Évaluateur", "de jalons"), ("library", "Bibliothécaire", "du wiki"), ("book-open", "Documentaliste", "doc officielle"),
                               ("database", "Vérificateur", "de données"), ("clipboard-task", "Auditeur", "de cadrage"), ("scan-type", "Relecteur", "de skills"))):
    y = 614 + 56*k
    o += [ico("r:"+i, 110, y, 44), txt(148, y-1, a, "n", "start", font_size="16px"), txt(148, y+17, b, "d", "start")]

# 1. Projet
o.append(zone(460, 122, 1880, 452, "Projet", 640, "1"))
Y = 204
o += [tuile(490, Y, 150, 124, "flag", "Jalon", ("une étape",)), tuile(705, Y, 160, 124, "clipboard-text-edit", "Contrat", ("critères mesurables", "validés par moi"), "humain", 42),
      tuile(930, Y, 200, 124, "l:claude-icon", "Travail", ("outils, skills, hooks, agents",)),
      acteur(1280, 266, "shield-checkmark", "Évaluateur", "revue indépendante", 62),
      g("losange", "", f'<path d="M1500 198L1570 266L1500 334L1430 266Z" fill="var(--fond,#fff)" stroke="{BLEU}" stroke-width="2.4" stroke-linejoin="round"/>'
        + txt(1500, 262, "Critères", "n", font_size="16px") + txt(1500, 281, "tenus ?", "n", font_size="16px")),
      acteur(1765, 266, "moi", "Je tranche", "quand ça bloque")]
o += [fl([(400, 266), (490, 266)], k="harnais-jalon"), note(430, 256, "règles"), note(430, 286, "outils"),
      fl([(640, 266), (705, 266)], k="jalon-contrat"), fl([(865, 266), (930, 266)], k="contrat-travail"), fl([(1130, 266), (1240, 266)], k="travail-evaluateur"), fl([(1322, 266), (1430, 266)], k="evaluateur-criteres"),
      fl([(1570, 266), (1728, 266)], OR, k="criteres-humain"), note(1644, 256, troisieme(5, 11), OR),
      fl([(1500, 198), (1500, 166), (565, 166), (565, Y)], VERT, k="pass"), note(1030, 171, "PASS : jalon suivant", VERT),
      fl([(1500, 334), (1500, 362), (1098, 362), (1098, 328)], ROUGE, k="fail"), note(1300, 367, "FAIL : on corrige, deux fois au plus", ROUGE),
      fl([(1765, 352), (1765, 400), (785, 400), (785, 328)], OR, k="direction"), note(1300, 405, "nouvelle direction", OR)]

# 2. Second cerveau : la note circule ; les cartes sont les étapes
o.append(zone(460, 532, 1630, 780+D, "Second cerveau", 744, "2"))
w, h, A = 180, 120, 1030
C = (580, 890, 1200, 1510); H2 = 792; M = H2 + h/2
o += [tuile(C[0]-w/2, H2, w, h, "checkmark-circle", "Contrôle", ("forme et preuves",), "script"), acteur(C[1], M, "document-folder", "Wikeeper", "vérifie et classe", 62),
      tuile(C[2]-w/2, H2, w, h, "gauge", "Cote de risque", ("confiance, portée",), "script"), acteur(C[3], M, "moi", "Je tranche", "garder ou écarter")]
bi, ob, R = 490, 686, 76
o += [fl([(C[0], 452), (C[0], H2)], k="note-controle"), porte(C[0], 494, 38, k="candidate"), note(C[0]+30, 490, "note candidate", a="start"), txt(C[0]+30, 508, "friction, leçon", "d", "start"),
      fl([(C[0]+54, H2), (C[0]+54, 716), (C[0]+3, 716)], ROUGE, k="a-corriger"), note(C[0]+66, 756, "à corriger", ROUGE, "start"),
      fl([(C[0]+w/2, M), (C[1]-42, M)], k="controle-wikeeper"), fl([(C[1]+42, M), (C[2]-w/2, M)], k="wikeeper-cote"),
      fl([(C[2]+w/2, M), (C[3]-37, M)], OR, k="cote-humain"), note((C[2]+C[3]+w/2-37)/2, M-12, "risque élevé", OR),
      fl([(C[2], H2), (C[2], 712), (A+72, 712)], VERT, k="risque-faible"), porte(C[2], 752, k="faible"), note(C[2]+28, 757, "risque faible", VERT, "start"),
      fl([(C[3], M-37), (C[3], 656), (A+75, 656)], OR, k="note-validee"), porte(1330, 656, k="validee"), note(1330, 694, "note\u00a0validée", OR)]
# Notes reliées entre elles, ouvertes par Obsidian
gx, V, Vc = 748, "var(--violet,#6C31E3)", "var(--violet-trait,#BBA6F2)"
G = [(785, 652, 1), (846, 634, 7), (903, 652, 1), (832, 694, 9), (888, 712, 1), (782, 736, 1), (842, 748, 6), (930, 748, 7), (966, 690, 0)]
o.append(f'<rect x="{gx}" y="602" width="{986-gx}" height="168" rx="12" fill="var(--violet-fond,#FBFAFF)" stroke="{V}" stroke-width="1.6" stroke-dasharray="3 4"/><rect x="{gx+16}" y="590" width="122" height="24" fill="var(--fond,#fff)"/>')
o.append(txt(gx+24, 608, "Notes reliées", "z", "start", font_size="17px", fill=V))
o += [f'<path class="arete" d="M{G[i][0]} {G[i][1]}L{G[j][0]} {G[j][1]}" stroke="{Vc}" stroke-width="2.2"/>' for i, j in ((0, 1), (1, 2), (0, 3), (1, 3), (2, 3), (3, 4), (3, 5), (5, 6), (4, 6), (4, 7), (2, 8), (4, 8), (7, 8))]
o += [f'<circle cx="{x}" cy="{y}" r="15" fill="var(--violet-fond,#FBFAFF)"/>' + ico("document-text", x, y, 25) if k == 1 else f'<circle cx="{x}" cy="{y}" r="{k}" fill="{V}" opacity=".75"/>' for x, y, k in G if k]
# Le bibliothécaire, seul passage entre le travail et Obsidian
for y0, y1 in ((328, bi-30), (bi+24, ob-R)):
    o += [f'<path d="M{A} {y0+4}V{y1-4}" stroke="var(--fond,#fff)" stroke-width="12"/>', fl([(A, (y0+y1)/2), (A, y0)], BLEU, e=3), fl([(A, (y0+y1)/2), (A, y1)], BLEU, e=3)]
o += [note(A-16, 367, "consulté à tout moment", BLEU, "end"), g("ic", "bibliothecaire", robot(A, bi, 60, "library")), txt(A+44, bi-1, "Bibliothécaire", "n", "start"), txt(A+44, bi+18, "cherche et cite", "d", "start"),
      f'<circle cx="{A}" cy="{ob}" r="{R}" fill="var(--fond,#fff)" stroke="{V}" stroke-width="3"/>', g("ic", "obsidian", ico("d:obsidian", A, ob-20, 70)),
      txt(A, ob+38, "Obsidian", "n"), txt(A, ob+55, "wiki indexé"),
      f'<circle cx="{A+56}" cy="{ob-54}" r="21" fill="var(--pastille,#fff)" stroke="{V}" stroke-width="2"/>', g("ic", "cerveau", ico("e:brain", A+56, ob-54, 28))]

# 3. Maintenance mensuelle (dessinée à sa place d'origine, décalée de D)
o.append(f'<g transform="translate(0 {D})">')
o.append(zone(40, 834, 1880, 1176, "Maintenance mensuelle", 300, "3", "var(--zone,#F8FBFF)"))
o += [zone(920, 866, 1866, 1014, "Mesure et moniteur", 1230, petit=True, icone="data-trending"), zone(920, 1042, 1866, 1162, "Veille dans le cloud", 1230, petit=True, icone="cloud")]
Y, h = 912, 92
o += [tuile(1746, Y, 110, h, "history", "Journaux", ("privés",), "script", 38), tuile(940, Y, 140, h, "chart-multiple", "KPI", ("coût, qualité, effet",), "script", 38),
      tuile(1106, Y, 184, h, "l:microsoft-power-bi", "Moniteur Power BI", ("ma vue de suivi",), None, 38), f'<rect x="1106" y="{Y}" width="184" height="{h}" rx="10" fill="none" stroke="{BLEU}" stroke-width="2.4"/>',
      f'<rect x="1330" y="{Y}" width="366" height="{h}" rx="10" fill="{TUILE}" stroke="var(--trait,#DDE2E8)"/>']
for x, i, a in ((1636, "l:python", "Python"), (1513, "l:duckdb-icon", "DuckDB"), (1390, "l:dbt-icon", "dbt")):
    o += [g("ic", a, ico(i, x, Y+34, 42)), txt(x, Y+77, a, "n")]
o += [fl([(1746, 956), (1696, 956)], k="journaux-python"), fl([(1604, 956), (1546, 956)], k="python-duckdb"), fl([(1481, 956), (1424, 956)], k="duckdb-dbt"), fl([(1330, 956), (1290, 956)], k="dbt-moniteur"),
      fl([(1768, Y), (1768, 887), (1010, 887), (1010, Y)], k="journaux-kpi"),
      fl([(1812, 452-D), (1812, Y)], k="projet-journaux")]
# Données en transit, du projet vers la maintenance
m = (452+834+D)/2 - D
for k, op in ((68, .9), (92, .6), (116, .35)):
    for y in (m-k, m+k):
        o.append(f'<rect x="1804" y="{y-8}" width="16" height="16" rx="4" fill="var(--fond,#fff)"/><rect class="flux" x="1806" y="{y-6}" width="12" height="12" rx="3" fill="#1E9BEA" opacity="{op}"/>')
o += [f'<circle cx="1812" cy="{m}" r="38" fill="var(--fond,#fff)" stroke="{BLEU}" stroke-width="2.4"/>', g("ic", "base", ico("database", 1812, m, 46))]
o += [note(1762, m-15+20*k, t, a="end") for k, t in enumerate(("sessions", "coûts", "verdicts"))]
Y, h = 1060, 92
o += [tuile(1716, Y, 140, h, "calendar-sync", "Déclencheur", ("le 1er du mois",), "script", 38), acteur(1555, Y+30, "globe", "Agent de veille", "bonnes pratiques", 50),
      tuile(940, Y, 160, h, "news", "Rapport", ("actions proposées",), None, 38),
      f'<rect x="1184" y="{Y-2}" width="206" height="56" rx="10" fill="{TUILE}" stroke="var(--trait,#DDE2E8)"/>', g("ic", "sites", ico("globe-shield", 1212, Y+26, 36)),
      txt(1238, Y+23, "Sites approuvés", "n", "start"), txt(1238, Y+43, "liste de sources", "d", "start")]
o += [fl([(1716, 1090), (1592, 1090)], k="declencheur-veille"), fl([(1390, 1086), (1522, 1086)], k="sites-veille"), note(1452, 1077, "lus"), fl([(1482, 1134), (1100, 1134)], k="veille-rapport"), ]
o += [tuile(690, 900, 170, 252, "search-sparkle", "Revue", ("compare le rapport", "et les KPI", "le 2 du mois"), "claude", 74),
      tuile(466, 948, 182, 128, "lightbulb", "Recommandations", ("préparées, testées",), "claude"), acteur(346, 1012, "moi", "Je décide", "oui ou non"),
      tuile(70, 948, 155, 128, "wrench-screwdriver", "Maintenance", ("seuls les oui",), "script")]
o += [fl([(940, 956), (860, 956)], k="kpi-revue"), fl([(940, 1106), (860, 1106)], k="rapport-revue"), fl([(690, 1012), (648, 1012)], k="revue-reco"), fl([(466, 1012), (384, 1012)], OR, k="reco-humain"), fl([(308, 1012), (225, 1012)], OR, k="humain-maintenance"),
      fl([(147, 948), (147, 780)], VERT, e=3.4, k="ameliore"), note(162, 812, "harnais amélioré", VERT, "start"),
      fl([(147, 1076), (147, 1128), (690, 1128)], BLEU, True, k="effet"), note(420, 1133, "effet contrôlé le mois suivant", BLEU)]
o.append("</g>")
o.append(txt(40, 1198+D, "Première revue faite à la main ; premier cycle automatique attendu en janvier 2027.", "d", "start"))
o.append(txt(1880, 1198+D, "Sébastien Oger, sebastienoger.ca", "d", "end"))

SOURCES = "Icônes : Fluent UI System Color (Microsoft, MIT) ; cerveau : Fluent Emoji (Microsoft, MIT) ; robot et utilisateur : Material Design Icons (Apache 2.0) ; logos : gilbarbara/logos (CC0) et Devicon (MIT), marques de leurs propriétaires."
f = base64.b64encode(Path(sys.argv[2]).read_bytes()).decode()
page = sortie / "planche-architecture.html"
page.write_text(f'''<!doctype html><html lang="{langue}"><meta charset="utf-8"><title>{tr("L’IA propose. Je décide. Mon environnement Claude Code en trois boucles")}</title>
<!-- {W} x {H}. {tr(SOURCES)} -->
<style>@font-face{{font-family:Inter;src:url(data:font/woff2;base64,{f}) format("woff2");font-weight:100 900}}
body{{margin:0;background:var(--fond,#fff)}}svg.p{{display:block;margin:auto;font-family:Inter,sans-serif}}
.t{{font-size:36px;font-weight:750;letter-spacing:-.02em;fill:{ENCRE}}}.s{{font-size:18px;fill:{GRIS}}}.l{{font-size:16px;font-weight:600;fill:{ENCRE}}}
.z{{font-weight:700;fill:{BLEU}}}.n{{font-size:17.5px;font-weight:700;fill:{ENCRE};letter-spacing:-.01em}}.d{{font-size:14.5px;font-weight:450;fill:{GRIS}}}
.p1,.p{{font-size:13.5px}}text.p{{font-weight:650;fill:{ENCRE};letter-spacing:-.015em}}.q{{font-size:13px;fill:{GRIS}}}
.f{{font-size:15px;font-weight:650;paint-order:stroke;stroke:var(--fond,#fff);stroke-width:6px;stroke-linejoin:round}}</style>
<body><svg class="p" viewBox="0 0 {W} {H}" width="{W}" height="{H}" role="img" aria-label="{tr("Harnais Claude Code en trois boucles")}">{"".join(o)}</svg></body></html>''', encoding="utf-8")
with sync_playwright() as p:
    b = p.chromium.launch(channel="msedge")
    g = b.new_page(viewport={"width": W, "height": H}, device_scale_factor=2)
    g.goto(page.as_uri()); g.evaluate("document.fonts.ready")
    print(g.evaluate('''(()=>{const R=e=>e.getBoundingClientRect(),o=[],T=[...document.querySelectorAll("text")];
      T.forEach((e,i)=>{const r=R(e);if(r.left<30||r.right>1890)o.push("bord "+e.textContent);
        T.slice(i+1).forEach(f=>{const s=R(f);if(Math.min(r.right,s.right)-Math.max(r.left,s.left)>0&&Math.min(r.bottom,s.bottom)-Math.max(r.top,s.top)>7)o.push(e.textContent+" / "+f.textContent)});
        document.querySelectorAll('rect[rx="10"]').forEach(k=>{const s=R(k),cx=(r.left+r.right)/2,cy=(r.top+r.bottom)/2;if(cx>s.left&&cx<s.right&&cy>s.top&&cy<s.bottom&&(r.left<s.left+5||r.right>s.right-5))o.push("deborde "+e.textContent)})});return o})()'''))
    g.screenshot(path=str(sortie / "planche-architecture.png")); b.close()
# Version animée : la même image, plus animation.css et animation.js
JETONS = ("flag", "clipboard-text-edit", "document-text", "document-edit", "puzzle-piece", "toolbox", "lock-shield", "search-sparkle", "globe", "news",
          "chart-multiple", "lightbulb", "wrench-screwdriver", "calendar-sync")
defs = "<defs>" + "".join(f'<g id="j-{i}">{ico(i, 0, 0, 22)}</g>' for i in JETONS) + "</defs>"
libelles = json.dumps({k: tr(v) for k, v in {"lire": "Lire l’animation", "pause": "Mettre en pause", "c1": "Projet", "c2": "Second cerveau", "c3": "Maintenance", "sombre": "Passer en mode sombre", "clair": "Passer en mode clair"}.items()}, ensure_ascii=False)
s = page.read_text(encoding="utf-8")
s = s.replace("</style>", (ici / "animation.css").read_text(encoding="utf-8") + "</style>").replace('<meta charset="utf-8">', '<meta charset="utf-8"><meta name="viewport" content="width=device-width">')
s = s.replace("</svg></body>", f"{defs}</svg><script>const LIBELLES={libelles};\n{(ici / 'animation.js').read_text(encoding='utf-8')}</script></body>")
(sortie / "planche-animee.html").write_text(s, encoding="utf-8")
print("sans traduction :", sorted(SANS_TRADUCTION))
