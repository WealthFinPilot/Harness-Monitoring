"""Briques communes à la planche et au carrousel : icônes, acteurs, cartes, flèches et textes.

Usage (Playwright et Microsoft Edge ; la police est Inter variable, au format woff2) :
    python planche.py fr police.woff2 && python carrousel.py fr
    python planche.py en police.woff2 && python carrousel.py en
planche.py écrit aussi la version animée, planche-animee.html, avec animation.css (modes clair et
sombre) et animation.js (récit et rythme). Les sorties vont dans ../fr et ../en. Les textes sont écrits en français dans les scripts ;
textes_en.json porte leur traduction, et un texte sans traduction est signalé à l'exécution.
Icônes (icones.json) : Fluent UI System Color et Fluent Emoji (Microsoft, MIT), Material Design
Icons (Apache 2.0), gilbarbara/logos (CC0) et Devicon (MIT).
"""
import base64, json, re, sys
from pathlib import Path
from playwright.sync_api import sync_playwright

ici, langue = Path(__file__).parent, sys.argv[1]
sortie = ici.parent / langue
sortie.mkdir(exist_ok=True)
ICONES = json.loads((ici / "icones.json").read_text(encoding="utf-8"))
EN = json.loads((ici / "textes_en.json").read_text(encoding="utf-8"))
SANS_TRADUCTION = set()

def tr(s):
    """Le texte français, ou sa traduction."""
    if langue == "fr" or not re.search(r"[A-Za-zÀ-ÿ]{2}", s): return s
    if s not in EN: SANS_TRADUCTION.add(s)
    return EN.get(s, s)

def troisieme(d, t):
    """« 3e échec », avec son exposant décalé de d et de corps t."""
    return "3rd failure" if langue == "en" else f'3<tspan dy="-{d}" font-size="{t}">e</tspan><tspan dy="{d}"> échec</tspan>'

D = 164  # décalage de la boucle 3 et du bas du harnais
W, H = 1920, 1210 + D
ENCRE, GRIS, BLEU, TUILE, OR, ORF = "var(--encre,#1B1F27)", "var(--gris,#4A5260)", "var(--bleu,#0F6CBD)", "var(--tuile,#F1F3F6)", "var(--or,#B87A00)", "var(--or-fond,#FFF3D6)"
VERT, ROUGE = "var(--vert,#0E7A3B)", "var(--rouge,#C4262E)"
n = 0

def g(classe, cle, s):
    """Groupe nommé : le repère par lequel animation.js retrouve un élément. Sans effet sur l'image."""
    return f'<g class="{classe}" data-k="{cle}">{s}</g>'

def ico(nom, cx, cy, t):
    """Icône couleur centrée ; ses identifiants de dégradé sont rendus uniques."""
    global n
    n += 1
    if nom.startswith("r:"): return robot(cx, cy, t, nom[2:])
    i = ICONES[nom]
    w, h = i["w"], i["h"]
    corps = re.sub(r'(id="|url\(#|href="#)', lambda m: f"{m[1]}i{n}_", i["body"])
    if nom == "m:robot-outline": corps = corps.replace("M23 15", '" class="yeux"/><path fill="currentColor" d="M23 15')  # yeux à part
    corps = corps.replace("#212121", "var(--encre,#212121)").replace("#1a1a1a", "var(--canard,#1a1a1a)")  # tracés noirs, illisibles sur fond sombre
    e = t / max(w, h)
    return f'<g transform="translate({cx-w*e/2:.2f} {cy-h*e/2:.2f}) scale({e:.4f})" color="var(--silhouette,#1F3A5F)">{corps.replace("currentColor", "var(--robot,#52627A)") if nom == "m:robot-outline" else corps}</g>'

def robot(cx, cy, t, role):
    """Agent : un robot discret, et son rôle dans une petite pastille."""
    x, y, q = cx+t*.40, cy-t*.20, t*.23
    return g("robot", role, ico("m:robot-outline", cx-t*.05, cy+t*.03, t*.86) + f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{q:.1f}" fill="var(--pastille,#fff)" stroke="var(--trait-fort,#C9D1DB)" stroke-width="1.2"/>' + ico(role, x, y, q*1.4))

def avatar(cx, cy, R):
    """L'humain : silhouette dans un cercle, comme un compte utilisateur."""
    global n
    n += 1
    return (f'<clipPath id="a{n}"><circle cx="{cx}" cy="{cy}" r="{R}"/></clipPath><circle cx="{cx}" cy="{cy}" r="{R}" fill="{ORF}"/>'
            f'<g clip-path="url(#a{n})" fill="var(--silhouette,#1F3A5F)"><circle class="tete" cx="{cx}" cy="{cy-R*.22:.1f}" r="{R*.32:.1f}"/><ellipse cx="{cx}" cy="{cy+R*.80:.1f}" rx="{R*.62:.1f}" ry="{R*.54:.1f}"/></g>'
            f'<circle cx="{cx}" cy="{cy}" r="{R}" fill="none" stroke="{OR}" stroke-width="{max(1.8, R*.075):.1f}"/>')

def acteur(cx, cy, role, nom, desc, t=58):
    """Agent ou humain, sans carte : l'icône sur l'axe des flèches, le nom dessous."""
    bas = cy + (34 if role == "moi" else t*.38)
    return g("acteur", nom, g("ic", "", avatar(cx, cy, 34) if role == "moi" else robot(cx, cy, t, role)) + txt(cx, bas+20, nom, "n") + txt(cx, bas+38, desc))

def porte(x, y, t=34, fond="var(--fond,#fff)", k=""):
    """La note, qui circule sur une flèche."""
    return g("porte", k, f'<circle cx="{x}" cy="{y}" r="{t*.66:.1f}" fill="{fond}"/>' + ico("document-edit", x, y, t))

def txt(x, y, s, c="d", a="middle", **k):
    st = "".join(f"{p.replace('_','-')}:{v};" for p, v in k.items())
    return f'<text x="{x}" y="{y}" class="{c}" text-anchor="{a}" style="{st}">{tr(s)}</text>'

def badge(x, y, genre):
    if genre == "humain": return avatar(x, y, 16)
    dedans = {"claude": lambda: ico("l:claude-icon", x, y, 17), "ia": lambda: ico("m:robot-outline", x, y, 21), "script": lambda: ico("settings", x, y, 21)}[genre]()
    return f'<circle cx="{x}" cy="{y}" r="14.5" fill="var(--pastille,#fff)" stroke="var(--trait-fort,#C9D1DB)" stroke-width="1.5"/>{dedans}'

def tuile(x, y, w, h, icone, nom, desc=(), genre=None, t=52, humain=False):
    f, s = (ORF, OR) if humain else (TUILE, "var(--trait,#DDE2E8)")
    nb = len(desc); haut = t + 8 + 18 + 18*nb; y0 = y + (h-haut)/2
    r = f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="10" fill="{f}" stroke="{s}" stroke-width="{2 if humain else 1}"/>'
    r += g("ic", "", ico(icone, x+w/2, y0+t/2, t)) + txt(x+w/2, y0+t+22, nom, "n")
    r += "".join(txt(x+w/2, y0+t+41+18*i, l) for i, l in enumerate(desc))
    return g("tuile", nom, r + (g("bg", genre, badge(x+w-4, y+4, genre)) if genre else ""))

def zone(x, y, x2, y2, titre, tx, num=None, fond="var(--fond,#fff)", icone=None, petit=False):
    ec = 17 if petit else 22
    larg = len(tr(titre))*ec*(.525 if petit else .565) + (36 if num or icone else 0) + 20
    r = f'<rect class="zone" data-k="{titre}" x="{x}" y="{y}" width="{x2-x}" height="{y2-y}" rx="12" fill="{fond}" stroke="{BLEU}" stroke-width="{1.6 if petit else 2.2}" stroke-dasharray="{"3 4" if petit else "7 5"}"/>'
    r += f'<rect x="{tx}" y="{y-15}" width="{larg:.0f}" height="30" fill="var(--fond,#fff)" rx="6"/>'
    d = tx + 10
    if num: r += f'<circle cx="{d+13}" cy="{y}" r="14" fill="{BLEU}"/>' + txt(d+13, y+6, num, "n", fill="var(--sur,#fff)", font_size="17px"); d += 36
    if icone: r += ico(icone, d+12, y, 26); d += 32
    return r + txt(d, y+(6 if petit else 8), titre, "z", "start", font_size=f"{ec}px")

def fl(pts, c=ENCRE, tirets=False, e=2.4, k=""):
    """Flèche à angles droits, coins arrondis."""
    r, d = 9, f"M{pts[0][0]} {pts[0][1]}"
    s = lambda a, b: (a > b) - (a < b)
    for (x0, y0), (x, y), (x1, y1) in zip(pts, pts[1:], pts[2:]):
        d += f" L{x-r*s(x,x0)} {y-r*s(y,y0)} Q{x} {y} {x+r*s(x1,x)} {y+r*s(y1,y)}"
    (x0, y0), (x, y) = pts[-2:]
    u, v = s(x, x0), s(y, y0)
    d += f" L{x-9*u} {y-9*v}"
    p = f"M{x} {y}L{x-13*u-7*v} {y-13*v-7*u}L{x-13*u+7*v} {y-13*v+7*u}Z"
    return f'<path data-f="{k}" d="{d}" fill="none" stroke="{c}" stroke-width="{e}"{" stroke-dasharray=\"7 5\"" if tirets else ""}/><path d="{p}" fill="{c}"/>'

def note(x, y, s, c=ENCRE, a="middle"):
    sur_trait = s.startswith(("PASS", "FAIL", "nouvelle", "effet"))  # fond plein : le trait passe dessous
    l = len(tr(s))*7.7 + 10
    fond = f'<rect x="{x-l/2:.0f}" y="{y-14}" width="{l:.0f}" height="18" fill="{"var(--zone,#F8FBFF)" if s.startswith("effet") else "var(--fond,#fff)"}"/>' if sur_trait else ""
    return fond + txt(x, y, s, "f", a, fill=c)
