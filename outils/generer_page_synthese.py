"""Génère la page d'accueil « Synthèse » du rapport PBIR (jalon 4, critère C3 a et f).

Quatre tuiles, une par question du projet : icône du thème et libellé, question, feu (symbole et
statut en mots), phrase-réponse, chiffre clé et tendance, règle du feu, action attendue, lien vers
la page thème. Chaque visuel d'une tuile filtre Synthèse[Tuile] ; toutes les valeurs viennent des
mesures de la table Synthèse (donc du mart fait_synthese).

Géométrie : celle de la maquette validée (1600 × 900) mise à l'échelle 1,2. Les images SVG des
mesures sont dessinées à la taille de leur visuel : TUILE_L, INTERIEUR_L et les hauteurs ci-dessous
doivent rester égales à celles écrites dans la table Synthèse du modèle (Fond de tuile 438 × 876,
En-tête 386 × 58, Badge 386 × 28, Graphique 386 × 250, Bilan des feux 640 × 40).

Usage : python outils/generer_page_synthese.py   (puis powerbi-report-author validate)
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from charte_console import (GRIS_MOYEN, GRIS_TEXTE, IVORY, LARGEUR,  # noqa: E402
                            PAGE_BARRIERES, PAGE_CONSOMMATION, PAGE_CONTROLE, PAGE_SYNTHESE, PAGE_VUE,
                            POLICE_CONSOLE, CLAY, barre_console, bouton, carte_texte,
                            couleur_mesure, ecrire_ordre_pages, ecrire_page, ecrire_theme, filtre_egal,
                            image_mesure, zone_texte)

S = "Synthèse"
MARGE, ECART = 48, 24
TUILE_L, TUILE_H, TUILE_Y = 438, 876, 184
PADDING = 26
INTERIEUR_L = TUILE_L - 2 * PADDING  # 386

TUILES = [  # (clé, page cible ou None, libellé pour les textes alternatifs)
    ("consommation", PAGE_CONSOMMATION, "Consommation"),
    ("controle", PAGE_CONTROLE, "Contrôle"),
    ("barrieres", PAGE_BARRIERES, "Barrières"),
    ("entretien", None, "Entretien"),
]


def tuile(rang: int, cle: str, cible: str | None, libelle: str) -> dict[str, dict]:
    """Les visuels d'une tuile, empilés de haut en bas comme dans la maquette."""
    x0 = MARGE + rang * (TUILE_L + ECART)
    xi = x0 + PADDING
    f = [filtre_egal(f"synthese/{cle}", S, "Tuile", cle)]
    alt = f"Tuile {libelle} : "
    v: dict[str, dict] = {}
    v[f"{cle}_fond"] = image_mesure(S, "Fond de tuile", alt + "fond, bandeau à la couleur du feu",
                                    ajustement="Stretch", position=(x0, TUILE_Y, TUILE_L, TUILE_H), filtres=f)
    v[f"{cle}_entete"] = image_mesure(S, "En-tête de tuile", alt + "icône du thème et libellé",
                                      position=(xi, TUILE_Y + 30, INTERIEUR_L, 58), filtres=f)
    v[f"{cle}_question"] = carte_texte(S, "Question de la tuile", alt + "question", 15, IVORY, gras=True,
                                       position=(xi, TUILE_Y + 100, INTERIEUR_L, 76), filtres=f)
    v[f"{cle}_feu"] = image_mesure(S, "Badge du feu", alt + "feu et statut en mots",
                                   position=(xi, TUILE_Y + 184, INTERIEUR_L, 28), filtres=f)
    v[f"{cle}_reponse"] = carte_texte(S, "Réponse", alt + "phrase-réponse", 15, IVORY,
                                      position=(xi, TUILE_Y + 222, INTERIEUR_L, 150), filtres=f)
    v[f"{cle}_graphique"] = image_mesure(S, "Graphique de la tuile", alt + "chiffre clé, seuil et tendance",
                                         position=(xi, TUILE_Y + 380, INTERIEUR_L, 250), filtres=f)
    v[f"{cle}_regle"] = carte_texte(S, "Règle du feu", alt + "règle du feu", 10.5, GRIS_TEXTE,
                                    position=(xi, TUILE_Y + 638, INTERIEUR_L, 64), filtres=f)
    v[f"{cle}_action"] = carte_texte(S, "Action attendue", alt + "action attendue", 12, IVORY, gras=True, marge=10,
                                     fond=couleur_mesure(S, "Fond de l'action"),
                                     position=(xi, TUILE_Y + 710, INTERIEUR_L, 80), filtres=f)
    if cible:
        v[f"{cle}_lien"] = bouton("Voir le détail →", f"Aller à la page {libelle}", cible=cible, taille=12,
                                  couleur_texte=CLAY, position=(xi, TUILE_Y + 812, INTERIEUR_L, 40))
    else:
        v[f"{cle}_lien"] = carte_texte(S, "Lien de la tuile", alt + "pas de page de détail", 11, GRIS_MOYEN,
                                       position=(xi, TUILE_Y + 812, INTERIEUR_L, 40), filtres=f)
    return v


def visuels() -> dict[str, dict]:
    v = barre_console("synthese")
    v["robot"] = image_mesure("Repère", "Robot Claude Code", "Robot du terminal de Claude Code",
                              position=(MARGE, 78, 64, 40))
    v["titre"] = zone_texte([("Pilotage du harness Claude Code", 36, IVORY, True, POLICE_CONSOLE)],
                            "Titre de la page", position=(MARGE + 76, 66, 900, 60))
    v["date_arret"] = carte_texte("Repère", "Date d'arrêt (texte)", "Date d'arrêt des données", 12.5, GRIS_TEXTE,
                                  position=(MARGE, 126, 700, 34))
    v["bilan"] = image_mesure(S, "Bilan des feux", "Bilan des quatre feux en pastilles",
                              position=(LARGEUR - MARGE - 640, 116, 640, 40))
    v["lien_vue"] = bouton("Vue d’ensemble →", "Aller à la page Vue d’ensemble", cible=PAGE_VUE, taille=12,
                           couleur_texte=CLAY, alignement="right", position=(LARGEUR - MARGE - 240, 64, 240, 40))
    for rang, (cle, cible, libelle) in enumerate(TUILES):
        v.update(tuile(rang, cle, cible, libelle))
    return v


def ecrire() -> None:
    ecrire_theme()
    ecrire_page(PAGE_SYNTHESE, "Synthèse", visuels())
    ecrire_ordre_pages()


if __name__ == "__main__":
    ecrire()
    print(f"Page Synthèse générée : {len(visuels())} visuels")
