"""Carrousel de 5 pages, 1080 x 1350 : HTML, PNG et PDF. Lancer planche.py avant (page 5)."""
import commun
from commun import *
from PIL import Image

commun.n = 100000  # identifiants distincts de ceux de la planche imbriquée
L, HT = 1080, 1350
fr = langue == "fr"  # quelques positions suivent la longueur des mots
VIOLET = "#6C31E3"

def T(x, y, s, t=34, g=700, c=ENCRE, a="start", ls=0):
    return f'<text x="{x}" y="{y}" text-anchor="{a}" style="font-size:{t}px;font-weight:{g};fill:{c};letter-spacing:{ls}em">{tr(s)}</text>'

def bloc(x, y, w, h, icone, nom, desc, genre=None, humain=False, bord=None, t=78):
    """Tuile horizontale : icône à gauche, texte à droite."""
    f, s = (ORF, OR) if humain else ("#fff" if bord else TUILE, bord or "#D5DBE3")
    r = f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="18" fill="{f}" stroke="{s}" stroke-width="{3.5 if humain or bord else 1.5}"/>'
    r += ico(icone, x+(60 if icone[:2] == "r:" else 68), y+h/2, t) + T(x+130, y+h/2-3, nom, 38, 720, ls=-.01) + T(x+130, y+h/2+36, desc, 29, 480, GRIS)
    return r + (f'<g transform="translate({x+w-8} {y+6}) scale(1.75)">{badge(0, 0, genre)}</g>' if genre else "")

def libre(cx, cy, role, nom, desc, t=100, dx=64):
    """Acteur sans carte : icône sur l'axe, nom à droite."""
    return (avatar(cx, cy, 52) if role == "moi" else robot(cx, cy, t, role)) + T(cx+dx, cy-3, nom, 38, 720, ls=-.01) + T(cx+dx, cy+36, desc, 29, 480, GRIS)

def F(pts, c=ENCRE, tirets=False, e=5):
    """La flèche de la planche, à l'échelle du carrousel."""
    k = 1.9
    return f'<g transform="scale({k})">{fl([(x/k, y/k) for x, y in pts], c, tirets, e/k)}</g>'

def tete(num, nom, l1, l2):
    r = f'<circle cx="112" cy="88" r="30" fill="{BLEU}"/>' + T(112, 101, num, 36, 700, "#fff", "middle") + T(158, 101, nom, 38, 700, BLEU)
    return r + T(78, 196, l1, 72, 780, ls=-.025) + T(78, 276, l2, 72, 780, ls=-.025)

def pied(i):
    return T(80, 1312, "Sébastien Oger", 27, 600, GRIS) + T(1000, 1312, f"{i} / 5", 27, 600, GRIS, "end")

pages = []
# 1. Couverture
p = [T(72, 250, "L’IA propose.", 146, 800, ls=-.045), T(72, 404, "Je décide.", 146, 800, ls=-.045),
     T(80, 500, "Mon environnement Claude Code", 44, 500, GRIS), T(80, 556, "en trois boucles", 44, 500, GRIS)]
Y = 770
p += [ico("l:claude-icon", 196, Y, 168), avatar(540, Y, 100), ico("wrench-screwdriver", 884, Y, 168)]
p += [T(x, 936, a, 48, 750, a="middle", ls=-.015) for x, a in ((196, "propose"), (540, "décide"), (884, "applique"))]
p += [F([(312, Y), (424, Y)], OR, e=6), F([(656, Y), (768, Y)], OR, e=6),
      F([(884, 966), (884, 1056), (196, 1056), (196, 966)], VERT, e=6),
      '<rect x="330" y="1030" width="420" height="52" fill="#fff"/>', T(540, 1068, "l’effet est contrôlé", 38, 680, VERT, "middle")]
for x, k, a in ((80, "1", "Projet"), (300 if fr else 340, "2", "Second cerveau"), (702, "3", "Maintenance")):
    p += [f'<circle cx="{x+27}" cy="1188" r="27" fill="{BLEU}"/>', T(x+27, 1200, k, 32, 700, "#fff", "middle"), T(x+68, 1200, a, 36, 700, BLEU)]
pages.append(p + [pied(1)])

# 2. Projet
x, w, c = 285, 510, 540
p = [tete("1", "Projet", "Un agent travaille,", "un autre vérifie.")]
p += [bloc(x, 340, w, 128, "clipboard-text-edit", "Contrat", "critères validés par moi", "humain"),
      bloc(x, 528, w, 128, "l:claude-icon", "Travail", "l’agent principal"),
      libre(c, 780, "shield-checkmark", "Évaluateur", "indépendant", dx=82),
      f'<path d="M{c} 898L{c+165} 988L{c} 1078L{c-165} 988Z" fill="#fff" stroke="{BLEU}" stroke-width="4.5" stroke-linejoin="round"/>',
      T(c, 981, "Critères", 34, 720, a="middle"), T(c, 1019, "tenus ?", 34, 720, a="middle"),
      libre(c, 1206, "moi", "Je tranche", "nouvelle direction ?", dx=76)]
p += [F([(c, 468), (c, 528)]), F([(c, 656), (c, 730)]), F([(c, 826), (c, 898)]), F([(c, 1078), (c, 1148)], OR),
      T(c+24, 1118, troisieme(11, 22), 32, 700, OR),
      F([(c-165, 988), (230, 988), (230, 404), (x, 404)], VERT), F([(c+165, 988), (838, 988), (838, 592), (x+w, 592)], ROUGE)]
p += [T(208, y, s, t, g, VERT, "end") for y, s, t, g in ((672, "PASS", 38, 780), (712, "jalon", 32, 620), (750, "suivant", 32, 620))]
p += [T(858, y, s, t, g, ROUGE) for y, s, t, g in ((762, "FAIL", 38, 780), (802, "on corrige,", 32, 620), (840, "2 fois max", 32, 620))]
pages.append(p + [pied(2)])

# 3. Second cerveau : la note circule du projet à Obsidian, le bibliothécaire la rend au projet
x, w = 308, 424; c = x + w/2; g = 165; mx = 900
p = [tete("2", "Second cerveau", "Une leçon n’entre", "qu’avec ses preuves.")]
p += [bloc(x, 336, w, 112, "flag", "Projet", "friction, leçon", t=70), F([(c, 448), (c, 580)]), porte(c, 502, 62), T(c+56, 512, "note candidate", 32, 680),
      bloc(x, 580, w, 116, "checkmark-circle", "Contrôle", "forme et preuves", "script", t=74), F([(c, 696), (c, 752)]),
      bloc(x, 752, w, 116, "gauge", "Cote de risque", "confiance, portée", "script", t=74),
      F([(c, 868), (c, 984)], VERT), porte(c, 914, 60), T(c-52, 924, "risque faible", 32, 680, VERT, "end")]
p += [F([(x+w, 810), (mx-56, 810)], OR), T(mx, 736, "risque élevé", 32, 680, OR, "middle"), avatar(mx, 810, 52), T(mx, 902, "Je tranche", 38, 720, a="middle", ls=-.01),
      F([(mx, 924), (mx, 1066), (c+91, 1066)], OR), porte(764, 1066, 62), T(*((mx-88, 1122) if fr else (mx-120, 1134)), "note validée", 32, 680, OR)]
V, Vc = VIOLET, "#BBA6F2"
G = [(326, 1160, 1), (404, 1132, 11), (398, 1232, 1), (482, 1190, 14), (560, 1236, 1), (598, 1160, 10), (668, 1212, 1), (520, 1080, 0), (300, 1238, 9)]
p.append(f'<rect x="262" y="1098" width="460" height="172" rx="18" fill="#FBFAFF" stroke="{V}" stroke-width="3" stroke-dasharray="5 7"/>')
p += [f'<path d="M{G[i][0]} {G[i][1]}L{G[j][0]} {G[j][1]}" stroke="{Vc}" stroke-width="4"/>' for i, j in ((0, 1), (0, 8), (8, 2), (1, 3), (0, 3), (2, 3), (3, 7), (3, 4), (4, 5), (5, 6), (3, 5), (4, 6), (5, 7))]
p += [f'<circle cx="{a}" cy="{b}" r="26" fill="#FBFAFF"/>' + ico("document-text", a, b, 44) if k == 1 else f'<circle cx="{a}" cy="{b}" r="{k}" fill="{V}" opacity=".75"/>' for a, b, k in G if k]
p += [f'<circle cx="{c}" cy="1070" r="88" fill="#fff" stroke="{V}" stroke-width="5"/>', ico("d:obsidian", c, 1044, 80), T(c, 1119, "Obsidian", 29, 720, a="middle"),
      f'<circle cx="{c+68}" cy="1010" r="27" fill="#fff" stroke="{V}" stroke-width="3"/>', ico("e:brain", c+68, 1010, 36)]
p += [F([(c-88, 1066), (g, 1066), (g, 826)], BLEU), F([(g, 676), (g, 392), (x, 392)], BLEU), robot(g, 726, 100, "library"),
      T(g, 794, "Bibliothécaire", 32, 720, a="middle", ls=-.015)]
pages.append(p + [pied(3)])

# 4. Maintenance
x, w = 285, 510; c = 540
p = [tete("3", "Maintenance mensuelle", "Rien ne change", "sans mon accord.")]
p += [f'<rect x="80" y="346" width="596" height="222" rx="18" fill="#F8FBFF" stroke="{BLEU}" stroke-width="3" stroke-dasharray="5 7"/>', f'<rect x="118" y="326" width="146" height="40" fill="#fff"/>', T(128, 357, "Mesure", 34, 700, BLEU)]
def carre(x, w, i, a, b, bord=None, genre=None):
    return f'<rect x="{x}" y="384" width="{w}" height="166" rx="16" fill="{"#fff" if bord else TUILE}" stroke="{bord or "#D5DBE3"}" stroke-width="{3.5 if bord else 1.5}"/>' + ico(i, x+w/2, 430, 64) + T(x+w/2, 499, a, 32, 720, a="middle", ls=-.01) + T(x+w/2, 533, b, 26, 480, GRIS, "middle")
p += [carre(100, 288, "l:microsoft-power-bi", "Power BI", "mon moniteur", BLEU), carre(410, 246, "chart-multiple", "KPI", "coût, qualité, effet"),
      carre(716, 284, "globe-shield", "Veille", "sites approuvés")]
p += [bloc(x, 636, w, 118, "search-sparkle", "Revue", "veille et KPI comparés", "claude"), bloc(x, 814, w, 118, "lightbulb", "Recommandations", "préparées, testées", "claude"),
      libre(c, 1046, "moi", "Je décide", "oui ou non", dx=76), bloc(x, 1158, w, 106, "wrench-screwdriver", "Maintenance", "seuls les oui", "script")]
p += [F([(533, 550), (533, 636)]), F([(858, 550), (858, 695), (x+w, 695)]), F([(c, 754), (c, 814)]), F([(c, 932), (c, 990)], OR), F([(c, 1100), (c, 1158)], OR),
      F([(x, 1211), (230, 1211), (230, 568)], VERT)]
p += [T(208, y, s, 32, 660, VERT, "end") for y, s in ((846, "effet"), (886, "contrôlé"), (926, "le mois" if fr else "the next"), (966, "suivant" if fr else "month"))]
p += [T(822, y, s, 26, 480, GRIS) for y, s in ((1096, "Première revue"), (1129, "faite à la main ;"), (1162, "premier cycle"), (1195, "automatique"), (1228, "attendu en"), (1261, "janvier 2027."))]
pages.append(p + [pied(4)])

# 5. Vue d'ensemble
html = (sortie / "planche-architecture.html").read_text(encoding="utf-8")
dedans = re.search(r'<svg class="p"[^>]*>(.*)</svg></body>', html, re.S)[1]
lg = 1040; ht = round(lg*H/W)
p = [T(78, 128, "Les trois boucles", 72, 780, ls=-.025), T(78, 208, "se nourrissent.", 72, 780, ls=-.025),
     f'<svg x="20" y="252" width="{lg}" height="{ht}" viewBox="0 0 {W} {H}">{dedans}</svg>']
for k, (a, b) in enumerate((("1", "Le projet produit des leçons et des mesures."), ("2", "Le second cerveau rend les leçons au projet."), ("3", "La maintenance rend un harnais amélioré."))):
    y = 252 + ht + 66 + 72*k
    p += [f'<circle cx="107" cy="{y}" r="27" fill="{BLEU}"/>', T(107, y+12, a, 32, 700, "#fff", "middle"), T(154, y+12, b, 36, 640)]
pages.append(p + [T(80, 1312, "Sébastien Oger, sebastienoger.ca", 27, 600, GRIS), T(1000, 1312, "5 / 5", 27, 600, GRIS, "end")])

style = re.search(r"<style>.*?</style>", html, re.S)[0]
corps = "".join(f'<svg class="c" viewBox="0 0 {L} {HT}" width="{L}" height="{HT}" role="img" aria-label="Page {i}"><rect width="{L}" height="{HT}" fill="#fff"/>{"".join(p)}</svg>' for i, p in enumerate(pages, 1))
TITRE, SOURCES = "L’IA propose. Je décide. (carrousel)", "Mêmes sources d'icônes que planche-architecture.html."
dos = sortie / "carrousel"; dos.mkdir(exist_ok=True)
page = dos / "carrousel.html"
page.write_text(f'<!doctype html><html lang="{langue}"><meta charset="utf-8"><title>{tr(TITRE)}</title>\n<!-- 5 pages de {L} x {HT}. {tr(SOURCES)} -->\n{style}<style>body{{background:#DDE2E8}}svg.c{{display:block;margin:0 auto 32px;font-family:Inter,sans-serif}}</style><body>{corps}</body></html>', encoding="utf-8")
with sync_playwright() as pw:
    b = pw.chromium.launch(channel="msedge")
    g = b.new_page(viewport={"width": L, "height": HT}, device_scale_factor=2)
    g.goto(page.as_uri()); g.evaluate("document.fonts.ready")
    print(g.evaluate('''(()=>{const o=[];document.querySelectorAll("svg.c").forEach((s,p)=>{const S=s.getBoundingClientRect(),T=[...s.querySelectorAll("text")].filter(e=>!e.closest("svg.c svg"));
      const R=e=>e.getBoundingClientRect();T.forEach((e,i)=>{const r=R(e);if(r.left-S.left<24||S.right-r.right<40)o.push((p+1)+" bord "+e.textContent);
      T.slice(i+1).forEach(f=>{const q=R(f);if(Math.min(r.right,q.right)-Math.max(r.left,q.left)>0&&Math.min(r.bottom,q.bottom)-Math.max(r.top,q.top)>12)o.push((p+1)+" "+e.textContent+" / "+f.textContent)});
      s.querySelectorAll('rect[rx="18"],rect[rx="16"]').forEach(k=>{const q=R(k),cx=(r.left+r.right)/2,cy=(r.top+r.bottom)/2;if(cx>q.left&&cx<q.right&&cy>q.top&&cy<q.bottom&&(r.left<q.left+8||r.right>q.right-10))o.push((p+1)+" deborde "+e.textContent)})})});return o})()'''))
    im = []
    for i, e in enumerate(g.query_selector_all("svg.c"), 1):
        f = dos / f"page-{i}.png"; e.screenshot(path=str(f)); im.append(Image.open(f).convert("RGB"))
    b.close()
im[0].save(dos / "carrousel.pdf", save_all=True, append_images=im[1:], resolution=144, quality=95, title=tr("L'IA propose. Je décide."), author="Sébastien Oger")
print("sans traduction :", sorted(SANS_TRADUCTION))
