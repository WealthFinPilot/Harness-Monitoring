-- Page de synthèse : une ligne par tuile (question, feu, phrase-réponse, règle, action), avec
-- les nombres que la tuile affiche. Méthode : powerbi/_brief/methode-feux.md. Les poids et les
-- constantes viennent du seed reglage_feux, les actions du seed actions_feux ; le temps vient
-- de dim_maintenant (date d'arrêt des données), jamais de la date du jour.
with m as (
    select * from {{ ref('dim_maintenant') }}
),

reglage as (
    select
        max(case when cle = 'consommation_tolerance' then valeur end) as tolerance,
        max(case when cle = 'controle_cible_premier_coup' then valeur end) as cible_premier_coup,
        max(case when cle = 'barrieres_cible_pour_10_sessions' then valeur end) as cible_demandes,
        max(case when cle = 'entretien_plafond' then valeur end) as plafond,
        max(case when cle = 'alerte_orange' then valeur end) as orange,
        max(case when cle = 'alerte_rouge' then valeur end) as rouge
    from {{ ref('reglage_feux') }}
),

-- ── Tuile 1 : consommation ───────────────────────────────────────────────────────────────────
semaines_closes as (
    -- Semaines closes ET entièrement couvertes par la mesure (lundi ≥ premier jour mesuré).
    -- Une semaine couverte sans session vaut un vrai zéro.
    select cast(unnest(generate_series(
        cast(date_trunc('week', m.periode_debut) as date), m.derniere_close_debut, interval 7 day))
        as date) as lundi
    from m
),

conso_semaine as (
    select
        sc.lundi,
        coalesce(sum(s.cout_total_m), 0) as conso_m,
        row_number() over (order by sc.lundi desc) as recul  -- 1 = dernière semaine close
    from semaines_closes as sc
    cross join m
    left join {{ ref('fait_cout_sessions') }} as s
        on s.jour between sc.lundi and sc.lundi + interval 6 day
    where sc.lundi >= m.periode_debut
    group by sc.lundi
),

conso as (
    -- Toujours une ligne, partie de m : sans aucune semaine close, la tuile reste présente, en
    -- gris (0 semaine), au lieu de disparaître de la synthèse.
    select
        max(case when cs.recul = 1 then cs.lundi end) as lundi,
        max(case when cs.recul = 1 then cs.conso_m end) as conso_m,
        -- Médiane des N semaines closes qui précèdent la dernière (N = fenetre_semaines).
        median(case when cs.recul between 2 and m.fenetre_semaines + 1 then cs.conso_m end) as mediane_m,
        count(cs.lundi) as semaines_couvertes,
        m.fenetre_semaines
    from m
    left join conso_semaine as cs on true
    group by m.fenetre_semaines
),

principal_fenetre as (
    select element, part from {{ ref('fait_pareto_fenetre') }} where axe = 'Projets' and rang = 1
),

tete_semaine as (
    -- Projet le plus consommateur de la dernière semaine close (question du lecteur de la tuile),
    -- sous son nom actuel s'il a été renommé.
    select d.projet_actuel as projet, sum(s.cout_total_m) as conso_m
    from {{ ref('fait_cout_sessions') }} as s
    inner join {{ ref('dim_projet') }} as d on d.projet = s.projet
    cross join m
    where s.jour between m.derniere_close_debut and m.derniere_close_fin
    group by d.projet_actuel
    order by conso_m desc, d.projet_actuel
    limit 1
),

tuile_conso as (
    select
        'consommation' as tuile,
        1 as ordre,
        'Où part la consommation du harness ?' as question,
        case when c.semaines_couvertes < c.fenetre_semaines + 1 then 'gris'
             else {{ feu_ratio('c.conso_m', 'c.mediane_m', 'r.tolerance') }} end as feu,
        cast(null as varchar) as motif,
        c.conso_m / c.mediane_m as valeur,
        c.mediane_m as reference,
        cast(c.semaines_couvertes as integer) as effectif,
        cast(null as double) as probabilite,
        case when c.semaines_couvertes < c.fenetre_semaines + 1 then
            'Pas encore jugeable : ' || c.semaines_couvertes || ' semaines complètes, il en faut '
            || (c.fenetre_semaines + 1) || '.'
        else
            'Semaine ' || strftime(c.lundi, '%V') || ' : ' || {{ fr('c.conso_m', 1) }} || ' M, soit '
            || {{ fr('100 * c.conso_m / c.mediane_m') }} || ' % de la médiane des '
            || c.fenetre_semaines || ' semaines précédentes. Sur les ' || c.fenetre_semaines
            || ' dernières semaines, ' || p.element || ' en porte ' || {{ fr('100 * p.part') }} || ' %.'
        end as phrase,
        'Vert jusqu''à médiane + ' || {{ fr('100 * r.tolerance') }} || ' %, orange jusqu''à + '
            || {{ fr('200 * r.tolerance') }} || ' %.' as regle,
        'S' || strftime(c.lundi, '%V') as semaine,
        c.conso_m,
        p.element as element_principal,
        p.part as part_element_principal,
        -- Chiffre clé de la tuile, en gros, et sa précision à droite.
        case when c.semaines_couvertes < c.fenetre_semaines + 1 then '—'
             else {{ fr('100 * c.conso_m / c.mediane_m') }} || ' %' end as chiffre,
        case when c.semaines_couvertes < c.fenetre_semaines + 1 then
            'il faut ' || (c.fenetre_semaines + 1) || ' semaines complètes'
        else 'de la médiane (' || {{ fr('c.mediane_m', 1) }} || ' M)' end as chiffre_detail,
        ts.projet as tete_semaine,
        ts.conso_m as tete_semaine_m
    from conso as c
    cross join reglage as r
    left join principal_fenetre as p on true
    left join tete_semaine as ts on true
),

-- ── Tuile 2 : contrôle de fin de jalon ───────────────────────────────────────────────────────
issues as (
    -- Une issue par contrat évalué et non ouvert, classée dans fait_contrats (source unique).
    -- « indeterminee » est comptée à part et sort de la base du feu.
    select issue
    from {{ ref('fait_contrats') }}
    where issue is not null
),

controle_comptes as (
    select
        count(*) filter (where issue = 'premier_coup') as pc,
        count(*) filter (where issue = 'apres_correction') as ac,
        count(*) filter (where issue = 'tranche') as tr,
        count(*) filter (where issue = 'indeterminee') as ind
    from issues
),

controle_probas as (
    select
        k.*,
        k.pc + k.ac + k.tr as n,
        r.cible_premier_coup,
        r.orange,
        r.rouge,
        {{ binomiale_inf('k.pc', 'k.pc + k.ac + k.tr', 'r.cible_premier_coup') }} as p_bas,
        {{ binomiale_sup('k.pc', 'k.pc + k.ac + k.tr', 'r.cible_premier_coup') }} as p_haut,
        -- Parmi les refus, les corrections doivent l'emporter sur les arbitrages (test contre 50 %).
        case when k.ac + k.tr = 0 then 1.0
             else {{ binomiale_inf('k.ac', 'k.ac + k.tr', '0.5') }} end as p_refus
    from controle_comptes as k
    cross join reglage as r
),

controle_feux as (
    select
        *,
        {{ feu_probabilite('least(p_bas, p_haut)', 'orange', 'rouge') }} as feu_premier,
        case when p_bas < p_haut then 'premier_coup_bas' else 'premier_coup_haut' end as motif_premier,
        {{ feu_probabilite('p_refus', 'orange', 'rouge') }} as feu_refus
    from controle_probas
),

controle as (
    -- Le feu retenu est le pire des deux tests ; à égalité, celui du premier coup.
    select
        *,
        case when n = 0 then 'gris'
             when {{ rang_feu('feu_refus') }} > {{ rang_feu('feu_premier') }} then feu_refus
             else feu_premier end as feu,
        case when n = 0 then null
             when {{ rang_feu('feu_refus') }} > {{ rang_feu('feu_premier') }} then 'refus_non_corriges'
             when feu_premier = 'vert' then null
             else motif_premier end as motif,
        case when {{ rang_feu('feu_refus') }} > {{ rang_feu('feu_premier') }} then p_refus
             else least(p_bas, p_haut) end as probabilite
    from controle_feux
),

tuile_controle as (
    select
        'controle',
        2,
        'Le contrôle de fin de jalon fonctionne-t-il ?',
        feu,
        motif,
        case when n > 0 then pc / n end,
        cible_premier_coup,
        cast(n as integer),
        probabilite,
        case
            when feu = 'gris' then 'Aucun jalon contrôlé pour l''instant.'
            when feu = 'vert' then 'Le contrôle détecte et ses refus aboutissent : rien d''anormal sur '
                || n || ' jalons.'
            when motif = 'premier_coup_bas' then {{ fr('100 * pc / n') }} || ' % de jalons validés du premier coup sur '
                || n || ', sous la cible de ' || {{ fr('100 * cible_premier_coup') }} || ' % : le travail livré n''est pas au niveau.'
            when motif = 'premier_coup_haut' then {{ fr('100 * pc / n') }} || ' % de jalons validés du premier coup sur '
                || n || ' : l''évaluateur ne détecte presque plus rien.'
            else 'Sur ' || (ac + tr) || ' refus, ' || tr || ' tranchés pour ' || ac
                || ' corrigés : les refus aboutissent trop peu.'
        end,
        'Écart à la cible de ' || {{ fr('100 * cible_premier_coup') }}
            || ' % jugé selon l''effectif (loi binomiale exacte).',
        cast(null as varchar),
        cast(null as double),
        cast(null as varchar),
        cast(null as double),
        case when n = 0 then '—' else {{ fr('100 * pc / n') }} || ' %' end,
        case when n = 0 then 'aucun jalon contrôlé'
             else 'validés du premier coup · cible ' || {{ fr('100 * cible_premier_coup') }} || ' % · '
                  || tr || ' tranchés pour ' || ac || ' corrigés' end,
        cast(null as varchar),
        cast(null as double)
    from controle
),

-- ── Tuile 3 : barrières ──────────────────────────────────────────────────────────────────────
barrieres_comptes as (
    select
        (select count(*) from {{ ref('fait_cout_sessions') }} as s
         where s.jour between m.barrieres_depuis and m.maintenant) as sessions,
        (select count(*) from {{ ref('fait_barrieres') }} as b
         where b.decision = 'demande' and b.jour between m.barrieres_depuis and m.maintenant) as demandes
    from m
),

hook_principal as (
    select b.hook, count(*) as n
    from {{ ref('fait_barrieres') }} as b
    cross join m
    where b.decision = 'demande' and b.jour between m.barrieres_depuis and m.maintenant
    group by b.hook
    order by n desc, b.hook
    limit 1
),

barrieres as (
    select
        k.sessions,
        k.demandes,
        r.cible_demandes,
        r.cible_demandes / 10.0 * k.sessions as attendues,
        {{ poisson_sup('k.demandes', 'r.cible_demandes / 10.0 * k.sessions') }} as probabilite,
        r.orange,
        r.rouge,
        h.hook,
        h.n / k.demandes as part_hook
    from barrieres_comptes as k
    cross join reglage as r
    left join hook_principal as h on true
),

tuile_barrieres as (
    select
        'barrieres',
        3,
        'Les barrières gênent-elles le travail ?',
        case when sessions = 0 then 'gris'
             else {{ feu_probabilite('probabilite', 'orange', 'rouge') }} end as feu,
        cast(null as varchar),
        case when sessions > 0 then 10.0 * demandes / sessions end,
        cible_demandes,
        cast(sessions as integer),
        probabilite,
        case
            when sessions = 0 then 'Pas encore jugeable : aucune session depuis le début de la collecte.'
            when {{ feu_probabilite('probabilite', 'orange', 'rouge') }} = 'vert' then 'Non : '
                || {{ fr('10.0 * demandes / sessions', 1) }} || ' demandes pour 10 sessions, sans excès significatif sur la cible de '
                || {{ fr('cible_demandes') }} || '.'
            else (case when {{ feu_probabilite('probabilite', 'orange', 'rouge') }} = 'rouge' then 'Oui : ' else 'À surveiller : ' end)
                || {{ fr('10.0 * demandes / sessions', 1) }} || ' demandes pour 10 sessions, pour une cible de '
                || {{ fr('cible_demandes') }} || ' ; ' || {{ fr('100 * part_hook') }} || ' % viennent de ' || hook || '.'
        end,
        'Cible de ' || {{ fr('cible_demandes') }}
            || ' pour 10 sessions ; excès jugé selon l''effectif (loi de Poisson exacte).',
        cast(null as varchar),
        cast(null as double),
        hook,
        part_hook,
        case when sessions = 0 then '—' else cast(demandes as varchar) end,
        case when sessions = 0 then 'aucune session depuis le début de la collecte'
             else 'demandes pour ' || sessions || ' sessions · ' || {{ fr('attendues') }} || ' attendues' end,
        cast(null as varchar),
        cast(null as double)
    from barrieres
),

-- ── Tuile 4 : entretien ──────────────────────────────────────────────────────────────────────
tuile_entretien as (
    -- Gris, avec la raison : l'export v4 distingue l'entretien (`nature`, D25), mais la part sur un
    -- mois clos n'est pas encore calculée (itération dédiée).
    select
        'entretien',
        4,
        'L''entretien du harness reste-t-il sous ' || {{ fr('100 * r.plafond') }} || ' % ?',
        'gris',
        cast(null as varchar),
        cast(null as double),
        r.plafond,
        cast(null as integer),
        cast(null as double),
        'Pas encore calculé : l''export distingue désormais l''entretien, la part sur un mois clos reste à construire.',
        'Jugé sur un mois complet, plafond de ' || {{ fr('100 * r.plafond') }} || ' %.',
        cast(null as varchar),
        cast(null as double),
        cast(null as varchar),
        cast(null as double),
        '—',
        'plafond : ' || {{ fr('100 * r.plafond') }} || ' % · de la consommation du mois',
        cast(null as varchar),
        cast(null as double)
    from reglage as r
),

tuiles as (
    select * from tuile_conso
    union all select * from tuile_controle
    union all select * from tuile_barrieres
    union all select * from tuile_entretien
)

select
    t.*,
    a.action,
    k.pc as premier_coup,
    k.ac as apres_correction,
    k.tr as tranche,
    k.ind as indeterminee,
    b.demandes,
    b.attendues
from tuiles as t
left join {{ ref('actions_feux') }} as a
    on a.tuile = t.tuile and a.feu = t.feu and coalesce(a.motif, '') = coalesce(t.motif, '')
left join controle_comptes as k on t.tuile = 'controle'
left join barrieres as b on t.tuile = 'barrieres'
order by t.ordre
