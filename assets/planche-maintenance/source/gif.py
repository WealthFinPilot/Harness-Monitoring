"""Convertit la planche animée en GIF : python gif.py fr [sombre] [largeur]

Dépendances : playwright (avec Edge) et imageio-ffmpeg.
L'image à l'instant t ne dépend que de t (planche.voir) : chaque processus capture donc sa part
des images, sans temps réel ni image sautée, et la dernière s'enchaîne avec la première.
"""
import subprocess, sys, tempfile
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import imageio_ffmpeg
from playwright.sync_api import sync_playwright

PAS = 8          # centièmes de seconde par image, l'unité du format GIF : 8 = 12,5 images par seconde
PROCESSUS = 7
L, H = 1920, 1374


def ouvrir(p, page, sombre, largeur):
    b = p.chromium.launch(channel="msedge")
    g = b.new_page(viewport={"width": L, "height": H + 66}, device_scale_factor=largeur / L, reduced_motion="reduce")
    g.goto(page.as_uri() + ("#sombre" if sombre else ""))
    g.evaluate("document.fonts.ready")
    # Les fondus CSS suivent l'horloge réelle, pas t ; la barre de lecture n'a pas de sens dans un GIF
    g.add_style_tag(content="*{transition:none!important}.barre{display:none!important}body{display:block!important}")
    return b, g


def capturer(page, sombre, largeur, dossier, n, part):
    with sync_playwright() as p:
        b, g = ouvrir(p, page, sombre, largeur)
        for i in range(part, n, PROCESSUS):
            g.evaluate("t => planche.voir(t)", i / n * g.evaluate("planche.fin"))
            g.locator("svg.p").screenshot(path=str(Path(dossier) / f"{i:05d}.png"))
        b.close()


if __name__ == "__main__":
    langue, sombre = sys.argv[1], "sombre" in sys.argv[2:]
    largeur = next((int(a) for a in sys.argv[2:] if a.isdigit()), 1200)
    page = Path(__file__).resolve().parent.parent / langue / "planche-animee.html"
    sortie = page.with_name("planche-animee-sombre.gif" if sombre else "planche-animee.gif")
    with sync_playwright() as p:
        b, g = ouvrir(p, page, sombre, largeur)
        n = round(g.evaluate("planche.fin / planche.rythme") * 100 / PAS)
        b.close()
    with tempfile.TemporaryDirectory() as d:
        with ProcessPoolExecutor(PROCESSUS) as pool:
            for f in [pool.submit(capturer, page, sombre, largeur, d, n, k) for k in range(PROCESSUS)]:
                f.result()
        # Une palette commune à toute l'animation, sans tramage : aplats nets et fichier léger
        subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(), "-y", "-v", "error", "-framerate", f"100/{PAS}", "-i", str(Path(d) / "%05d.png"),
                        "-filter_complex", "split[a][b];[a]palettegen=max_colors=256:stats_mode=full[p];[b][p]paletteuse=dither=none:diff_mode=rectangle",
                        "-loop", "0", str(sortie)], check=True)
    print(f"{sortie.name} : {n} images, {n * PAS / 100:.1f} s, {sortie.stat().st_size / 1e6:.1f} Mo")
