-- Titres, sous-titres et notes de bas de page, une ligne par bloc du rapport. Ils disent ce que
-- les données disent ce jour-là : composés ici, jamais tapés dans le rapport.
with c as (
    select * from {{ ref('int_controle') }}
),

r as (
    select * from {{ ref('dim_regles') }}
),

m as (
    select * from {{ ref('dim_maintenant') }}
),

p as (
    select * from {{ ref('int_premier_passage') }}
),

kpi as (
    select * from {{ ref('fait_kpi') }} where fenetre = 'apres'
),

-- Mois clos et mois en cours où l'indice annonce un changement (lu, jamais recalculé).
indice_change as (
    select string_agg(lower(f.mois_nom), ' et ' order by f.mois) as mois
    from {{ ref('fait_mois') }} as f
    cross join m
    where f.mesure = 'indice' and f.changement and f.mois in (m.mois_clos, m.mois_courant)
),

-- Mesures de conduite dont le script annonce le changement le mois en cours.
derives as (
    select
        count(*) as n,
        list(x.article order by x.ordre) as articles
    from {{ ref('fait_mois') }} as f
    join m on f.mois = m.mois_courant
    join (values ('prefixe', 'le préfixe', 1), ('contexte', 'le contexte', 2),
                 ('cout_appel', 'le coût par appel', 3),
                 ('effort_fort', 'la part au-dessus de high', 4)) as x (mesure, article, ordre)
        on x.mesure = f.mesure
    where f.changement
),

agents as (
    select
        sum(a.usd) as total_agents,
        max(t.total) as total,
        -- Sous-agents au-dessus du seuil de matérialité du total à eux seuls.
        string_agg(a.type_sous_agent || ' (' || {{ pct('a.usd / t.total', 1) }} || ')', ', '
                   order by a.usd desc, a.type_sous_agent)
            filter (where a.usd / t.total > r.materialite) as forts
    from (
        select a.type_sous_agent, cast(sum(a.usd) as double) as usd
        from {{ ref('stg_sous_agents') }} as a
        join {{ ref('fait_sessions') }} as s on s.session = a.session
        cross join m
        where s.jour between m.fenetre_debut and m.fenetre_fin
        group by a.type_sous_agent
    ) as a
    cross join (
        select sum(s.usd_total) as total
        from {{ ref('fait_sessions') }} as s
        cross join m
        where s.jour between m.fenetre_debut and m.fenetre_fin
    ) as t
    cross join r
),

barrieres as (
    select
        sum(connues) as connues,
        sum(refusees) as refusees,
        count(*) filter (where demande and connues > 0 and refusees = 0) as jamais_contredites,
        count(*) filter (where proposition like 'journaliser%') as a_journaliser
    from {{ ref('fait_barrieres_hooks') }}
),

pages_v3 as (
    select coalesce(sum(pages), 0) as n from {{ ref('fait_trajectoire') }}
),

fenetre as (
    select semaine_debut || ' à ' || semaine_fin as semaines from kpi
),

titres as (
    select 'synthese' as cle,
        c.mois_clos_titre || ', dernier mois clos' || chr(160) || ': '
            || case when c.decisions_closes = 0 then 'rien à changer.'
                    else {{ pluriel('c.decisions_closes', 'décision') }} || ' à trancher.' end as titre,
        c.mois_courant_titre || ' est en cours' || chr(160) || ': '
            || case c.decisions_courantes
                   when 0 then 'aucune décision ne s''annonce.'
                   when 1 then '1 décision s''annonce, à trancher une fois le mois clos.'
                   else c.decisions_courantes
                        || ' décisions s''annoncent, à trancher une fois le mois clos.' end as sous_titre,
        {{ mention_api() }} || ' Seule une baisse de l''ordre de ' || {{ pct('r.baisse_detectable') }}
            || ' du coût par critère se détecte' || chr(160)
            || ': l''indice alerte, il ne prouve pas un gain.' as pied
    from c cross join r

    union all

    select 'synthese_indice', 'Coût par critère accepté',
        'Médiane des jalons clos dans le mois et intervalle à ' || {{ pct('r.niveau_intervalle') }}
            || ' · ' || coalesce({{ fr('c.indice_n_clos') }}, '0') || ' jalons en ' || c.mois_clos_nom
            || ', ' || coalesce({{ fr('c.indice_n') }}, '0') || ' en ' || c.mois_courant_nom
            || case when c.mention_partiel <> '' then ' (partiel)' else '' end
            || ' · ' || coalesce('changement annoncé en ' || i.mois, 'aucun changement annoncé'),
        null
    from c cross join r cross join indice_change as i

    union all

    select 'synthese_decisions',
        case
            when c.decisions_closes > 0
                then c.mois_clos_titre || chr(160) || ': ' || {{ pluriel('c.decisions_closes', 'décision') }}
                     || ' à trancher'
            when c.decisions_courantes > 0
                then c.mois_courant_titre || c.mention_partiel || chr(160) || ': '
                     || {{ pluriel('c.decisions_courantes', 'décision') }} || ' en vue'
            else c.mois_courant_titre || c.mention_partiel || chr(160) || ': aucune décision en vue'
        end,
        case when (case when c.decisions_closes > 0 then c.attente_close else c.attente_courante end) > 0
             then 'En attente, hors des ' || r.decisions_max || chr(160) || ': '
                  || (case when c.decisions_closes > 0 then c.attente_close else c.attente_courante end)
                  || '.' end,
        null
    from c cross join r

    union all

    select 'vue',
        case when k.part_jalons is null then 'Pas encore assez de semaines closes pour comparer.'
             else 'Les jalons de projet portent ' || {{ pct('k.part_jalons') }} || ' de la dépense.' end,
        c.fenetre_semaines || ' semaines closes (' || k.semaine_debut || ' à ' || k.semaine_fin
            || ') face aux ' || c.fenetre_semaines || ' précédentes.'
            || coalesce(' Sans les pages V3 du site, cette part serait de '
                        || case when k.part_jalons_sans_pages is not null
                                then {{ pct('k.part_jalons_sans_pages') }} end
                        || case when k.part_jalons_sans_pages < r.plancher_jalons
                                then ', sous le plancher.' else '.' end, ''),
        {{ mention_api() }} || ' Semaines ISO closes ; S'
            || strftime(cast('{{ var("debut_vues") }}' as date) - interval 7 day, '%V')
            || ' et avant hors comparaison.'
    from c cross join r cross join kpi as k

    union all

    select 'vue_cumul', 'Consommation cumulée',
        'Toute la consommation en dollars, par poste. Dit l''ampleur, pas le rendement.', null

    union all

    select 'vue_trajectoire', 'Trajectoire des jalons',
        'Jalons de projet terminés depuis S' || strftime(cast('{{ var("debut_vues") }}' as date), '%V')
            || ', ' || cast(v.n as bigint) || ' pages V3 comprises. Courbe qui s''aplatit' || chr(160)
            || ': chaque jalon coûte plus cher.',
        null
    from pages_v3 as v

    union all

    select 'vue_cout_jalon', 'Coût par jalon',
        'Médiane d''un jalon de projet sous contrat, ' || c.fenetre_semaines
            || ' semaines glissantes (nombre de jalons). Pages V3 exclues' || chr(160)
            || ': elles n''ont pas de contrat.',
        null
    from c

    union all

    select 'consommation',
        case d.n
            when 0 then 'Aucune dérive de conduite annoncée en ' || c.mois_courant_nom || '.'
            when 1 then {{ majuscule('d.articles[1]') }} || ' a changé en ' || c.mois_courant_nom || '.'
            -- list_aggregate joint tous les articles sauf le dernier par des virgules.
            else {{ majuscule("array_to_string(d.articles[1:d.n - 1], ', ')") }} || ' et ' || d.articles[d.n]
                 || ' ont changé en ' || c.mois_courant_nom || '.'
        end,
        c.mois_clos_titre || ', mois clos' || chr(160) || ': ' || {{ usd('c.total_clos') }} || '. '
            || c.mois_courant_titre || c.mention_partiel || chr(160) || ': ' || {{ usd('c.total') }} || '.',
        {{ mention_api() }} || ' Le test suppose les sessions échangeables' || chr(160)
            || ': un mois consacré à un autre projet peut déplacer une mesure.'
    from c cross join derives as d

    union all

    select 'pareto',
        'Où part la dépense · Pareto des ' || c.fenetre_semaines || ' dernières semaines closes ('
            || f.semaines || ')',
        null, null
    from c cross join fenetre as f

    union all

    select 'pareto_projets', 'Projets', 'Outillage (harness, wiki) en orange ; au-delà des '
        || {{ pct('r.pareto_repere') }} || ', estompé.', null
    from r

    union all

    select 'pareto_sous_agents', 'Sous-agents',
        'Parts de la dépense des sous-agents, qui pèsent ' || {{ pct('a.total_agents / a.total', 1) }}
            || ' du total. Au-dessus de ' || {{ pct('r.materialite') }} || ' du total à eux seuls'
            || chr(160) || ': ' || coalesce(a.forts, 'aucun') || '.',
        null
    from agents as a cross join r

    union all

    select 'pareto_skills', 'Skills', 'En appels' || chr(160) || ': l''export ne porte pas le coût d''un skill.', null

    union all

    select 'controle',
        case
            when p.feu is null then 'Pas assez de premiers passages pour juger.'
            when p.feu = 'vert' then 'Premier passage compatible avec l''objectif de ' || {{ pct('p.cible') }}
            when p.k < p.cible * p.n then 'Sous l''objectif de ' || {{ pct('p.cible') }}
            else 'Au-dessus de l''objectif de ' || {{ pct('p.cible') }}
        end || case when p.feu is null then ''
                    when p.alerte then ', et sous le seuil d''alerte du script.'
                    when not p.alerte then ', sans alerte du script.'
                    else '.' end,
        c.mois_courant_titre || ' est ' || case when c.mention_partiel <> '' then 'partiel' else 'clos' end
            || '. Le feu juge l''objectif de l''auteur ; le seuil d''alerte du script, plus bas, '
            || case when p.alerte then 'est franchi.'
                    when not p.alerte then 'ne l''est pas.'
                    else 'se juge à partir de ' || p.jalons_premier_passage || ' jalons.' end,
        'Les pages V3 du site, non évaluées, ne figurent pas sur cette page. Les passages faits sous un '
            || 'ancien nom de projet sont rattachés au contrat qui l''a repris.'
    from c cross join p

    union all

    select 'barrieres',
        case when b.connues is null or b.connues = 0 then 'Aucune réponse connue aux demandes.'
             when b.refusees = 0 then 'Aucun refus sur ' || cast(b.connues as bigint) || ' réponses connues.'
             else cast(b.refusees as bigint) || ' refus sur ' || cast(b.connues as bigint) || ' réponses connues.'
        end,
        case b.jamais_contredites
            when 0 then 'Chaque barrière qui demande a déjà été contredite, ou n''a pas de réponse connue.'
            when 1 then '1 barrière demande sans jamais être contredite'
            else b.jamais_contredites || ' barrières demandent sans jamais être contredites' end
        || case when b.jamais_contredites = 0 then ''
                when b.a_journaliser = 0 then '.'
                else chr(160) || ': le script propose d''en faire journaliser ' || b.a_journaliser || '.' end,
        'Collecte depuis le ' || strftime(m.barrieres_depuis, '%Y-%m-%d') || '. Les '
            || r.demandes_sans_refus
            || ' dernières demandes n''apparaissent que dans la preuve écrite par le script.'
    from barrieres as b cross join m cross join r

    union all

    select 'barrieres_note', 'Note',
        'Une proposition ne vaut pas accord' || chr(160)
            || ': confirmer-push est imposée par une règle écrite. Une demande toujours acceptée n''est '
            || 'pas forcément inutile.',
        null

    union all

    select 'detail', 'Projet', 'Page d''extraction' || chr(160)
        || ': elle s''ouvre par un clic droit sur un projet, jamais directement.',
        {{ mention_api() }}
)

select * from titres
order by cle
