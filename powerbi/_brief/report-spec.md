# Spécification du rapport — « Pilotage du harness Claude Code »

Spécification du jalon 4 (« Synthèse décisionnelle »), complétée au jalon 5 par la page « Vue
d'ensemble » : une page de synthèse en tuiles, une page descriptive, trois pages thème en annexe,
une page de détail par extraction. La
maquette validée avant construction fait foi pour l'habillage ; ce document fixe la structure,
que `outils/controle_rapport.py` vérifie sur le PBIR.

## Identité du rapport
- Nom : HarnessMonitoring (PBIP : rapport PBIR et modèle sémantique TMDL, Import, Parquet).
- Public : l'auteur pour le pilotage du harness ; recruteurs et lecteurs du portfolio, sur la
  version pseudonymisée.
- But : depuis la Synthèse, sans aide, donner en 3 minutes au plus la réponse, la couleur du feu
  et l'action attendue pour chacune des 4 questions ; trouver le projet le plus coûteux de la
  dernière semaine close en 2 clics au plus (critère C4 du jalon 4).
- Livraison : PBIP local ; aucune publication sur le service.

## Liaison au modèle sémantique
- Modèle local `HarnessMonitoring`, liaison `byPath` → `../HarnessMonitoring.SemanticModel`.
- Paramètres Power Query : `Dossier des marts` (chemin local de `donnees/mart/`) et
  `Fichier des noms réels` (facultatif, fichier privé hors dépôt) ; tous deux neutralisés au
  commit par le filtre git `chemin-neutre`.

## Décisions et contraintes
- Une question par tuile, une phrase-réponse, un feu, une action. Les phrases, les feux, les
  règles et les actions viennent des marts (`fait_synthese`, seeds `reglage_feux`,
  `actions_feux`) : aucun poids ni seuil de feu écrit en DAX ou dans un texte du rapport. Seule
  constante de définition : le seuil de 80 % du Pareto (`fait_pareto_fenetre`, mesure `Seuil des
  80 %`).
- Feux : vert « rien d'anormal détectable », orange, rouge « action requise », gris « non
  mesurable » ; limites selon l'effectif (lois binomiale et de Poisson exactes, tuile 1 sur
  l'écart à la médiane des 4 semaines précédentes). Le statut est toujours écrit en mots à côté
  de la couleur.
- Temps : jour UTC et semaine ISO ; toute date se lit dans la table `Repère` (mart
  `dim_maintenant` : date d'arrêt des données, semaine close, fenêtre active), jamais la date
  du jour.
- Coût en millions d'équivalents tokens d'entrée (M), jamais en dollars.
- Projets pseudonymisés ; le nom réel ne s'affiche que si le fichier privé de correspondance est
  désigné, sinon repli sur le pseudonyme ; un projet non attribué s'affiche « projet non
  identifié ».
- Chiffres : jamais en dur dans une zone de texte (seule date admise : 2026-10-17, début de la
  collecte) ; tout chiffre affiché vient d'une mesure.

## Récit
1. Consommation — Où part la consommation du harness ? Semaine close comparée à sa référence,
   puis qui consomme sur la fenêtre active (Pareto), le cumul ne venant qu'en second.
2. Contrôle — Le contrôle de fin de jalon fonctionne-t-il ? Répartition des issues (premier
   coup, après correction, tranché par Sébastien) contre la cible, jamais un taux seul.
3. Barrières — Les barrières gênent-elles le travail ? Demandes de confirmation pour 10
   sessions contre la cible ; seul l'excès est une gêne.
4. Entretien — L'entretien du harness reste-t-il sous 2 % ? Gris tant que la part sur un mois
   clos n'est pas calculée ; l'export v4 distingue les sessions d'entretien.

La Vue d'ensemble ne répond à aucune question et ne porte aucun feu : elle décrit toute la période
mesurée. Ses médianes sont calculées en dbt, jamais en DAX, et ne réagissent à aucun segment.

## Identité visuelle
- Console sombre aux couleurs d'Anthropic (gris chauds) : fenêtre de terminal avec ses trois
  points, chemin `~/harness-monitoring › page`, robot en pixels original (pas la mascotte
  officielle), mention « projet personnel, non affilié à Anthropic ».
- Séries : argile `#D97757` (série principale), ciel `#5B9AD9`, avoine `#E3DACC`, validées sur
  fond sombre ; feux : vert `#0AAC23`, orange `#D29922`, rouge, gris.
- Fonds : `#141413` (page), `#1F1E1D` (fenêtre et blocs), `#262624` (cartes), `#30302E` (boîtes
  d'icône) ; texte `#FAF9F5`, secondaire `#9C9A92`.
- Typographie : Segoe UI ; Consolas pour les titres et la phrase-réponse des pages thème.

## Plan des pages (1920 × 1080)
| Page | Contenu | Interactions |
|---|---|---|
| Synthèse (première, active) | Titre, date d'arrêt des données, bilan des feux ; 4 tuiles : icône et thème, question, feu en mots, phrase-réponse, chiffre clé avec seuil et tendance, règle d'une ligne, action, lien | lien « Voir le détail → » vers la page thème (Entretien : pas de page, la tuile dit pourquoi) |
| Vue d'ensemble | Phrase du portrait en titre, sans feu ; 4 cartes (consommation cumulée, session typique, semaine typique, base de connaissances) ; rendement par semaine, graphique combiné à deux axes visibles et quatre vues (Cumul : consommation et jalons acceptés cumulés ; Croissance : croissance des deux totaux d'une semaine à l'autre, base minimale d'une semaine typique ; Coût par jalon depuis le début, part non attribuée en sous-titre ; Coût d'une heure : M par heure active), formats dynamiques selon la vue, légende en image, unité sur chaque chiffre, semaine en cours marquée et hors des ratios ; pages créées et consultations par semaine ; cinq premiers sous-agents (M) et cinq premiers skills (appels), depuis le début de la mesure | segment Cumul / Croissance / Coût par jalon / Coût d'une heure (table de choix sans relation) ; page descriptive ; « — » si l'historique de la base n'a pas été lu à l'export |
| Consommation | Feu et phrase-réponse en titre ; 4 cartes (semaine close, fenêtre active, part des sous-agents, projets à 80 %) ; Pareto de la fenêtre active ; consommation par semaine ; cumul top 3 | segment Projets / Skills / Types de sous-agent ; extraction depuis le cumul |
| Contrôle | Titre ; 4 cartes (jalons contrôlés, premier coup, après correction, tranchés) ; issues par projet ; répartition contre la cible ; issues par semaine d'ouverture | extraction depuis les issues par projet |
| Barrières | Titre ; 4 cartes (demandes, actions bloquées, signalements, barrières jamais déclenchées) ; déclenchements pour 10 sessions par barrière ; demandes par semaine ; demandes par projet (top 5) | extraction depuis les demandes par projet |
| Détail (masquée) | Titre lié au projet extrait ; 4 cartes ; consommation par semaine, jalons par issue, événements par hook | page d'extraction sur `Projet[Nom affiché]`, bouton retour |

Chaque page thème et la page de détail portent : retour à la Synthèse (ou à la page
précédente), onglets des pages thème, bouton « ⓘ Règles de lecture » dont l'info-bulle porte les
règles (aucun pavé de texte sur la page). Au plus 4 cartes et 4 autres visuels de données par
page thème.

## Besoins côté modèle
- Tables `Synthèse` (une ligne par tuile), `Séries hebdomadaires`, `Pareto de la fenêtre`,
  `Repère` (table Maintenant), `Portrait`, `Portrait par semaine` et `Portrait par élément` (Vue
  d'ensemble, sans relation : aucun segment ne les filtre), `Indicateurs` (mesures des cartes et des graphiques SVG).
- `Contrats` : colonnes `Issue` (libellé de `fait_contrats.issue`, triée) et `Semaine
  d'ouverture`.
- Cartes, courbes et barres de seuil en SVG (`dataCategory: ImageUrl`) : coordonnées formatées
  `en-US`, textes `fr-FR`, espace insécable avant `? % : ;`.

## Notes d'implémentation
- Génération : `outils/generer_page_synthese.py`, `outils/generer_mesures_pages.py` (table
  `Indicateurs`), `outils/generer_pages_theme.py` ; habillage et aides PBIR communes dans
  `outils/charte_console.py`. Les identifiants de page sont stables (liens et extraction).
- Contrôles : `outils/controle_rapport.py` (structure, critère C3) ; `outils/recoupement_synthese.py`
  et `outils/recoupement_vue_ensemble.py` (valeurs, feux et phrases recalculés en Python pur) ; `outils/controle_publication.sh` avant
  tout push.
- Aperçu et captures : `powerbi-report-author preview --host desktop` (Desktop Store 2.161 ;
  `PBI_DESKTOP_PATH` sur le `PBIDesktop.exe` du paquet, l'alias `PBIDesktopStore.exe` n'étant plus reconnu).
- Limites connues de Desktop : le `cardVisual` centre son texte verticalement (alignement haut
  non exposé) ; l'arrondi `roundEdge` des formes est hors d'échelle, les blocs restent à angles
  droits ; un enregistrement par Desktop re-sérialise les pages générées (bruit à écarter avant
  commit).
