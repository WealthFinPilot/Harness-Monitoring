# Spécification du rapport — page 1 « Où part le coût d'usage du harness ? »

Spécification verrouillée avant construction (skill `powerbi-report-cli`, mode planification).
Le bloc YAML final est le contrat d'implémentation ; le texte qui le précède sert à la validation.

## Identité du rapport
- Nom du rapport : HarnessMonitoring
- Modèle sémantique : `powerbi/HarnessMonitoring.SemanticModel` (TMDL, Import, 5 tables Parquet)
- Public : recruteurs et lecteurs du portfolio (analyse qualité / data), l'auteur pour le pilotage
- But : nommer en moins de 30 s les deux projets les plus coûteux et la part des sous-agents
  (critère C4)
- Livraison : PBIP local uniquement ; aucune publication sur le service

## Liaison au modèle sémantique
- Mode d'entrée : modèle local
- Nom du modèle : HarnessMonitoring
- Liaison : `byPath` → `../HarnessMonitoring.SemanticModel`

## Décisions et contraintes
- Périmètre : une page, celle du coût. Qualité du harness, barrières, coût par modèle et
  construction / boucle sont hors périmètre (contrat du jalon 1).
- Interactivité : aucun segment ni navigation ; filtrage croisé natif entre visuels (un clic
  sur un projet du Pareto filtre les autres visuels).
- Unités : coût en millions d'équivalents tokens d'entrée, jamais en dollars ; appels par modèle
  en nombre d'appels (l'export v1 ne porte pas de coût par modèle).
- Accessibilité : texte alternatif sur chaque visuel ; paire de couleurs sûre pour les
  daltoniens (Okabe-Ito) ; contraste AA.
- Réserves sur les données : rien avant le 2026-10-17 ; projets pseudonymisés ; libellé
  `<synthetic>` (0,04 % des appels) en famille « autre ».

## Récit
- Histoire : la consommation se concentre sur peu de projets ; les sous-agents en portent une
  part minoritaire ; elle évolue par semaine.
- Questions : quels projets concentrent 80 % du coût ? Quelle part pour les sous-agents, et quels
  types ? Quelles familles de modèles servent la session principale et les sous-agents ? Quelle
  tendance hebdomadaire ?

## Identité visuelle
- Ton : revue qualité sobre — fond gris clair, texte anthracite, densité moyenne.
- Signature : une seule paire sémantique sur toute la page — bleu = session principale,
  vermillon = sous-agents — dans la décomposition, la tendance et les appels par famille.

## Plan de page
1. Où part le coût d'usage du harness ?
   - Archétype : Executive Summary, variante B (bandeau d'indicateurs + règles, Pareto en héros)
   - Visuels : 3 cartes (coût total, part des sous-agents, sessions) ; règles de lecture ;
     Pareto par projet ; principal contre sous-agents ; coût par type de sous-agent ; tendance
     par semaine ISO empilée principal / sous-agents ; appels par famille et rôle.
   - Segments : aucun.

## Système visuel
- Thème : `base.json` du skill, adapté (fond `#F3F2F1`, texte `#252423`).
- Couleurs : Coût total `#3B4B5C` ; Coût principal `#0072B2` ; Coût sous-agents et Coût par type
  de sous-agent `#D55E00` ; Part cumulée `#E69F00` ; Repère 80 % `#8A8A8A` en tirets.
- Typographie : Segoe UI (Semibold pour les titres, Regular pour le corps).
- Grille : 12 × 12, marge 32, gouttière 24, FHD 1920 × 1080.

## Besoins côté modèle
- Mesures existantes : toutes celles du bloc ci-dessous, déjà créées dans le modèle.
- Aucune mesure, colonne calculée ou relation à ajouter.

## Contrat de design canonique

```yaml
Design Brief:
  generated_by: powerbi-report-cli
  contract_version: 1
  mode: greenfield
  design_identity:
    tone: "Revue qualité sobre : fond gris clair, anthracite, densité moyenne, aucun ornement"
    signature: "Paire sémantique unique bleu = principal / vermillon = sous-agents, répétée sur chaque visuel qui distingue les deux"
  archetype: Executive Summary
  navigation_model: none
  color_map:
    - measure: "'Coût des sessions'[Coût total]"
      color: "#3B4B5C"
      tint: "#E3E7EB"
    - measure: "'Coût des sessions'[Coût principal]"
      color: "#0072B2"
      tint: "#DEEFFF"
    - measure: "'Coût des sessions'[Coût sous-agents]"
      color: "#D55E00"
      tint: "#FFE8D5"
    - measure: "'Coût des sous-agents'[Coût par type de sous-agent]"
      color: "#D55E00"
      tint: "#FFE8D5"
    - measure: "'Coût des sessions'[Part cumulée du coût]"
      color: "#E69F00"
      tint: "#FFF1D6"
    - measure: "'Coût des sessions'[Repère 80 %]"
      color: "#8A8A8A"
      tint: "#EDEDED"
    - measure: "'Coût des sessions'[Part des sous-agents]"
      color: "#D55E00"
      tint: "#FFE8D5"
    - measure: "'Coût des sessions'[Sessions]"
      color: "#3B4B5C"
      tint: "#E3E7EB"
  pages:
    - name: "Où part le coût"
      role: landing
      archetype: Executive
      layout_variant: B
      variant_rationale: "Une seule question (où se concentre le coût), donc le Pareto prend le héros et les vues de décomposition l'entourent."
      navigation: []
      page_background: "#F3F2F1"
      layout_summary: "Titre pleine largeur ; bandeau de trois cartes à gauche et règles de lecture à droite ; Pareto en héros à gauche, décomposition principal / sous-agents puis par type à droite ; tendance hebdomadaire et appels par famille en bas."
      layout_contract:
        canvas:
          width: 1920
          height: 1080
          margin: 32
          gutter: 24
          snap: 8
        grid:
          columns: 12
          rows: 12
          regions:
            header:          [1,  1, 13,  2]
            kpis:            [1,  2,  7,  4]
            regles:          [7,  2, 13,  4]
            hero:            [1,  4,  8, 10]
            split_principal: [8,  4, 13,  6]
            par_type:        [8,  6, 13, 10]
            trend:           [1, 10,  8, 13]
            modeles:         [8, 10, 13, 13]
        placements:
          - id: page_title
            region: header
            kind: textbox
            text: "Où part le coût d'usage du harness ?"
            purpose: "Poser la question du critère C4 ; le titre reste juste quand l'export change, contrairement à un chiffre figé."
          - id: carte_cout_total
            region: kpis
            kind: cardVisual
            purpose: "Quel est le coût total mesuré ?"
            field_bindings: "'Coût des sessions'[Coût total]"
            color_strategy: measure_match
            slot: 1
            of: 3
          - id: carte_part_sous_agents
            region: kpis
            kind: cardVisual
            purpose: "Quelle part du coût portent les sous-agents ?"
            field_bindings: "'Coût des sessions'[Part des sous-agents]"
            color_strategy: measure_match
            slot: 2
            of: 3
          - id: carte_sessions
            region: kpis
            kind: cardVisual
            purpose: "Sur combien de sessions ?"
            field_bindings: "'Coût des sessions'[Sessions]"
            color_strategy: measure_match
            slot: 3
            of: 3
          - id: regles_de_lecture
            region: regles
            kind: textbox
            text: "Règles de lecture — 1. Coût en millions d'équivalents tokens d'entrée (entrée 1, cache écrit 1,25 ou 2, cache relu 0,1, sortie 5) : un indicateur comparatif, pas des dollars. 2. Aucune donnée avant le 2026-10-17 (purge des transcripts à 120 jours) : une semaine absente n'est pas un coût nul. 3. Projets pseudonymisés (P01, P02…) ; « harness » est le dépôt de configuration lui-même."
            purpose: "Afficher les trois règles exigées par C4, à côté des chiffres qu'elles conditionnent."
            insight_basis: "Règles d'interprétation, absentes de tout visuel voisin."
          - id: pareto_projets
            region: hero
            kind: lineClusteredColumnComboChart
            purpose: "Quels projets concentrent 80 % du coût ?"
            field_bindings:
              Category: "Projet[Projet]"
              Y: "'Coût des sessions'[Coût total]"
              Y2: ["'Coût des sessions'[Part cumulée du coût]", "'Coût des sessions'[Repère 80 %]"]
            sort_policy: value_desc
            color_strategy: measure_match
          - id: principal_contre_sous_agents
            region: split_principal
            kind: barChart
            purpose: "Combien coûte la session principale face aux sous-agents ?"
            field_bindings:
              Y: ["'Coût des sessions'[Coût principal]", "'Coût des sessions'[Coût sous-agents]"]
            sort_policy: none
            color_strategy: measure_match
          - id: cout_par_type
            region: par_type
            kind: barChart
            purpose: "Quels types de sous-agents portent ce coût ?"
            field_bindings:
              Category: "'Coût des sous-agents'[Type de sous-agent]"
              Y: "'Coût des sous-agents'[Coût par type de sous-agent]"
            sort_policy: value_desc
            color_strategy: measure_match
          - id: tendance_semaine
            region: trend
            kind: columnChart
            purpose: "Comment le coût évolue-t-il par semaine ISO, et avec quelle part de sous-agents ?"
            field_bindings:
              Category: "Calendrier[Semaine ISO]"
              Y: ["'Coût des sessions'[Coût principal]", "'Coût des sessions'[Coût sous-agents]"]
            sort_policy: natural_order
            color_strategy: measure_match
          - id: appels_par_famille
            region: modeles
            kind: clusteredColumnChart
            purpose: "Quelles familles de modèles servent la session principale et les sous-agents ?"
            field_bindings:
              Category: "'Appels par modèle'[Famille]"
              Series: "'Appels par modèle'[Rôle]"
              Y: "'Appels par modèle'[Appels]"
            sort_policy: value_desc
            color_strategy: semantic
        space_audit:
          content_cell_count: 132
          placed_cell_count: 132
          empty_cell_pct: 0
          unplaced_regions: []
          largest_region:
            name: hero
            pct_of_content: 32
          balance_rationale: "Le Pareto répond à la question du titre et prend la plus grande région (27 %) ; les quatre vues de décomposition restent lisibles (au moins 5 colonnes × 2 lignes) ; les règles de lecture partagent le bandeau des cartes parce que C4 les exige à l'écran."
  interaction_pattern:
    drill_targets: []
    cross_filter_rules: "Filter par défaut entre tous les visuels ; aucune interaction désactivée."
  accessibility:
    alt_text_strategy: "chart+structure : nom du visuel, mesure, unité (M d'équivalents tokens), axe"
    contrast_notes: "Bleu #0072B2 et vermillon #D55E00 (Okabe-Ito) distinguables en deutéranopie ; texte #252423 sur #F3F2F1 au-dessus de AA."
  theme:
    base: "references/design/assets/base.json adapté"
    user_overrides: "aucun thème existant"
```

## Révision après premier rendu (2026-11-27)

- Grille : Pareto sur 6 rangées, coût par type sur 4 (10 types, aucun masqué), tendance et appels
  sur 3 rangées alignées en bas.
- Trois cartes réunies en un `cardVisual` à trois valeurs (consigne du skill).
- Appels par famille : deux mesures (Appels principal, Appels sous-agents) au lieu du rôle en
  légende, pour une couleur fiable par mesure ; thème de base Fluent 2 conservé, couleurs
  imposées par visuel.

## Notes d'implémentation
- Modèle : aucune modification ; mesures déjà présentes dans le TMDL.
- PBIR : `powerbi/HarnessMonitoring.Report`, `definition.pbir` en `byPath`, page unique.
- Validation : validateur de la CLI `powerbi-report-author`, puis ouverture dans Power BI Desktop
  (version Store 2.160) avec le paramètre `Dossier des marts` réglé sur le chemin local.
- Captures d'écran : par la CLI si l'aperçu Desktop est automatisable, sinon par l'auteur.
- Publication : aucune.
- Risques : chemin de poste écrit dans `expressions.tmdl` par Desktop à l'enregistrement →
  contrôle C5 avant tout commit ; tri du Pareto à vérifier à l'écran (tri sur Coût total décroissant).
