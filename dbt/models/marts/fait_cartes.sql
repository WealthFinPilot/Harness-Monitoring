-- Les cartes du rapport, une ligne par page et rang : titre, grand chiffre, deux lignes de détail,
-- badge (facultatif) et sa couleur (vert | orange | rouge | gris). Tout texte et tout chiffre est
-- composé ici, depuis les mesures et les seuils : le rapport ne fait que dessiner.
with c as (
    select * from {{ ref('int_mois') }}
),

r as (
    select * from {{ ref('dim_regles') }}
),

v as (
    select
        x.*,
        a.taux as taux_avant
    from c
    left join {{ ref('fait_validation') }} as x on x.mois = c.mois_courant
    left join {{ ref('fait_validation') }} as a on a.mois = c.mois_clos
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
    -- ── Synthèse (mois en cours face au précédent) ──────────────────────────────────────────
    select 'synthese' as page, 1 as rang,
        'Livrables terminés' as titre,
        {{ fr('c.livrables') }} as valeur,
        case when c.pages > 0 then 'dont ' || {{ pluriel('c.pages', 'page') }} || ' du site' end as detail,
        cast(null as varchar) as detail_2,
        coalesce({{ evolution('c.livrables', 'c.livrables_avant') }} || ' par rapport à ' || c.mois_clos_nom,
                 'Pas de comparaison') as badge,
        'gris' as couleur
    from c

    union all

    -- Une médiane d'entiers tombe juste ou à la moitié : la décimale n'est écrite que si elle existe.
    select 'synthese', 2,
        'Exigences par livrable',
        coalesce(replace({{ fr('c.exigences', 1) }}, ',0', ''), '—'),
        'médiane', null,
        coalesce({{ evolution('c.exigences', 'c.exigences_avant') }} || ' par rapport à ' || c.mois_clos_nom,
                 'Pas de comparaison'),
        'gris'
    from c

    union all

    select 'synthese', 3,
        'Validés sans mon arbitrage',
        {{ pct('v.taux') }},
        'objectif ' || {{ pct('r.cible_sans_arbitrage') }}
            || coalesce(' · ' || v.k || ' livrables sur ' || v.n || ' vérifiés', ''),
        {{ evolution_points('v.taux', 'v.taux_avant') }} || ' par rapport à ' || c.mois_clos_nom,
        -- Sous l'objectif mais dans les bornes : l'écart peut n'être que du hasard à cet effectif.
        case when v.feu is null then 'Pas encore jugé'
             when v.k >= v.cible * v.n then 'Objectif tenu'
             when v.feu = 'vert' then 'Sous l''objectif, dans les bornes'
             else 'Sous l''objectif' end,
        case when v.feu is null then 'gris'
             when v.k >= v.cible * v.n then 'vert'
             when v.feu = 'vert' then 'gris'
             else v.feu end
    from c cross join r cross join v

    union all

    select 'synthese', 4,
        'Investissement outillage',
        {{ pct('c.outillage') }},
        'du coût du mois, pour le futur',
        'objectif' || chr(160) || ': ' || {{ pct('r.plafond_entretien') }} || ' de maintenance par mois',
        coalesce({{ evolution_points('c.outillage', 'c.outillage_avant') }} || ' par rapport à ' || c.mois_clos_nom,
                 'Pas de comparaison'),
        'gris'
    from c cross join r

    union all

    -- ── Vue d'ensemble (fenêtres de semaines closes) ────────────────────────────────────────
    select 'vue', 1, 'Dépense par semaine', {{ usd('v.usd') }},
        {{ usd('v.usd_avant') }} || ' les ' || c.fenetre_semaines || ' semaines précédentes',
        null, null, 'gris'
    from vue as v cross join c

    union all

    select 'vue', 2, 'Part des livrables de projet', {{ pct('v.jalons', 1) }},
        {{ pct('v.jalons_avant', 1) }} || ' auparavant',
        'sans les pages du site' || chr(160) || ': ' || {{ pct('v.sans_pages', 1) }},
        case when v.jalons is null then 'Pas encore jugé'
             else 'Plancher de ' || {{ pct('r.plancher_jalons') }}
                  || case when v.jalons >= r.plancher_jalons then ' tenu' else ' non tenu' end end,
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
        coalesce(v.n, 0) || ' livrables contre ' || coalesce(v.n_avant, 0) || ', pages du site exclues',
        null, 'gris'
    from vue as v cross join r
)

select * from cartes
order by page, rang
