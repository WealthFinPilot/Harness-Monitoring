-- Les cartes du rapport, une ligne par page et rang : titre, grand chiffre, deux lignes de détail,
-- badge et sa couleur (vert | orange | rouge | gris). Tout texte et tout chiffre est composé ici,
-- depuis les mesures et les seuils : le rapport ne fait que dessiner.
with c as (
    select * from {{ ref('int_controle') }}
),

r as (
    select * from {{ ref('dim_regles') }}
),

p as (
    select * from {{ ref('int_premier_passage') }}
),

refus as (
    select
        c.corriges,
        c.tranches,
        {{ feu_inferieur('c.corriges', '(c.corriges + c.tranches)', 'r.refus_part_corrigee',
                         'r.alerte_orange', 'r.alerte_rouge') }} as feu
    from c cross join r
),

vue as (
    select
        max(case when fenetre = 'apres' then usd_semaine end) as usd,
        max(case when fenetre = 'avant' then usd_semaine end) as usd_avant,
        max(case when fenetre = 'apres' then part_jalons end) as jalons,
        max(case when fenetre = 'avant' then part_jalons end) as jalons_avant,
        max(case when fenetre = 'apres' then part_jalons_sans_pages end) as sans_pages,
        max(case when fenetre = 'apres' then part_outillage end) as outillage,
        max(case when fenetre = 'avant' then part_outillage end) as outillage_avant,
        max(case when fenetre = 'apres' then mediane_jalon end) as mediane,
        max(case when fenetre = 'avant' then mediane_jalon end) as mediane_avant,
        max(case when fenetre = 'apres' then jalons end) as n,
        max(case when fenetre = 'avant' then jalons end) as n_avant
    from {{ ref('fait_kpi') }}
),

cartes as (
    -- ── Synthèse (mois en cours) ────────────────────────────────────────────────────────────
    select 'synthese' as page, 1 as rang,
        'Validés du premier coup, ' || c.mois_courant_court as titre,
        p.resultat as valeur,
        'derniers livrables sans correction ; objectif de l''auteur' || chr(160) || ': ' || {{ pct('p.cible') }} as detail,
        'Seuil d''alerte, distinct' || chr(160) || ': sous ' || p.reussites_minimum as detail_2,
        p.verdict as badge,
        coalesce(p.feu, 'gris') as couleur
    from c cross join p

    union all

    select 'synthese', 2,
        'Défauts après validation, ' || c.mois_courant_court,
        coalesce({{ fr('c.defauts') }}, '—'),
        'découvert sur un livrable déjà validé ; ' || c.suivis || ' livrables suivis sur ' || coalesce({{ fr('c.clos') }}, '0'),
        null, c.defauts_verdict, 'gris'
    from c

    union all

    select 'synthese', 3,
        'Investissement outillage, ' || c.mois_courant_court,
        {{ pct('c.outillage') }},
        'du coût du mois, pour servir ensuite à tous les projets ; repère à ' || {{ pct('r.plafond_outillage') }},
        'Retour à mesurer sur les prochains mois',
        case when c.outillage is null then 'Pas encore jugé'
             when c.outillage > r.plafond_outillage then 'Au-dessus du repère, non bloquant'
             else 'Sous le repère' end,
        case when c.outillage is null then 'gris'
             when c.outillage > r.plafond_outillage then 'orange' else 'vert' end
    from c cross join r

    union all

    -- Le retour attendu de l'outillage se lit sur ce coût : les deux cartes se font face.
    select 'synthese', 4, 'Coût médian d''un livrable', {{ usd('v.mediane', 2) }},
        case when v.mediane is null
             then 'moins de ' || r.jalons_indice_minimum || ' livrables clos sur la fenêtre'
             else 'sur ' || c.fenetre_semaines || ' semaines closes ; ' || {{ usd('v.mediane_avant', 2) }}
                  || ' les ' || c.fenetre_semaines || ' précédentes' end,
        'L''effet de l''outillage devra se lire ici', 'Suivi, sans objectif', 'gris'
    from vue as v cross join r cross join c

    union all

    -- ── Vue d'ensemble (fenêtres de semaines closes) ────────────────────────────────────────
    select 'vue', 1, 'Dépense par semaine', {{ usd('v.usd') }},
        {{ usd('v.usd_avant') }} || ' les ' || c.fenetre_semaines || ' semaines précédentes',
        null, 'Sans repère', 'gris'
    from vue as v cross join c

    union all

    select 'vue', 2, 'Part des livrables de projet', {{ pct('v.jalons', 1) }},
        {{ pct('v.jalons_avant', 1) }} || ' auparavant',
        'sans les pages du site' || chr(160) || ': ' || {{ pct('v.sans_pages', 1) }},
        case when v.jalons is null then 'Pas encore jugé'
             else 'Plancher de ' || {{ pct('r.plancher_jalons') }}
                  || case when v.jalons >= r.plancher_jalons then ' tenu' else ' non tenu' end
                  || ' · objectif de l''auteur' end,
        case when v.jalons is null then 'gris'
             when v.jalons >= r.plancher_jalons then 'vert' else 'orange' end
    from vue as v cross join r

    union all

    select 'vue', 3, 'Part de l''outillage', {{ pct('v.outillage', 1) }},
        {{ pct('v.outillage_avant', 1) }} || ' auparavant',
        'ensuite, entretien plafonné à ' || {{ pct('r.plafond_entretien') }}, 'Repère ' || {{ pct('r.plafond_outillage') }} || ', jugé au mois', 'gris'
    from vue as v cross join r

    union all

    select 'vue', 4, 'Coût médian d''un livrable', {{ usd('v.mediane', 2) }},
        case when v.mediane is null
             then 'moins de ' || r.jalons_indice_minimum || ' livrables clos sur la fenêtre'
             else {{ usd('v.mediane_avant', 2) }} || ' auparavant' end,
        coalesce(v.n, 0) || ' livrables contre ' || coalesce(v.n_avant, 0),
        'Sans repère · pages du site exclues', 'gris'
    from vue as v cross join r

    union all

    -- ── Contrôle ────────────────────────────────────────────────────────────────────────────
    select 'controle', 1,
        'Validés du premier coup',
        p.resultat,
        'derniers livrables ; objectif de l''auteur ' || {{ pct('p.cible') }} || chr(160) || ': '
            || case
                   when p.borne_basse is not null and p.borne_haute is not null
                       then 'orange à ' || p.borne_basse || ' ou moins et à ' || p.borne_haute || ' ou plus'
                   when p.borne_basse is not null then 'orange à ' || p.borne_basse || ' ou moins'
                   else 'aucun seuil à cet effectif' end,
        'Seuil d''alerte, distinct' || chr(160) || ': sous ' || p.reussites_minimum,
        p.verdict,
        coalesce(p.feu, 'gris')
    from p

    union all

    select 'controle', 2, 'Refus corrigés',
        x.corriges || ' sur ' || (x.corriges + x.tranches),
        'refusés par le vérificateur, corrigés puis validés ; ' || x.tranches || ' tranchés par l''auteur',
        null,
        case x.feu when 'vert' then 'Rien d''anormal' when 'orange' then 'À surveiller'
                   when 'rouge' then 'Trop d''arbitrages' else 'Aucun refus' end,
        coalesce(x.feu, 'gris')
    from refus as x

    union all

    select 'controle', 3, 'Défauts après validation, ' || c.mois_courant_nom,
        coalesce({{ fr('c.defauts') }}, '—'),
        'découvert sur un livrable déjà validé ; ' || c.suivis || ' livrables suivis',
        null, c.defauts_verdict, 'gris'
    from c

    union all

    select 'controle', 4, 'Mes interventions par livrable',
        coalesce({{ fr('c.interventions') }}, '—'),
        'médiane en ' || c.mois_courant_nom || ' ; ' || c.mois_clos_nom || ' '
            || coalesce({{ fr('c.interventions_clos') }}, '—'),
        null, 'Suivi, sans seuil', 'gris'
    from c
)

select * from cartes
order by page, rang
