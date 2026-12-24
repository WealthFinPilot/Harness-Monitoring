-- Titres, sous-titres et notes de bas de page, une ligne par bloc du rapport. Ils disent ce que
-- les données disent ce jour-là : composés ici, jamais tapés dans le rapport. Une phrase au plus
-- par idée : le lecteur regarde d'abord les chiffres.
with c as (
    select * from {{ ref('int_mois') }}
),

r as (
    select * from {{ ref('dim_regles') }}
),

m as (
    select * from {{ ref('dim_maintenant') }}
),

kpi as (
    select * from {{ ref('fait_kpi') }} where fenetre = 'apres'
),

-- Livrables clos sans vérification, mois par mois : hors du taux, donc dits à côté.
non_verifies as (
    select string_agg(sans_verification || ' en ' || lower(mois_libelle), ', ' order by mois) as mois
    from {{ ref('fait_validation') }}
    where sans_verification > 0
),

-- Mesures de conduite dont le script annonce le changement le mois en cours.
derives as (
    select
        count(*) as n,
        list(x.article order by x.ordre) as articles
    from {{ ref('fait_mois') }} as f
    join m on f.mois = m.mois_courant
    join (values ('prefixe', 'le texte lu au démarrage', 1), ('contexte', 'le texte relu à chaque requête', 2),
                 ('cout_appel', 'le coût d''une requête', 3),
                 ('effort_fort', 'la part de réflexion poussée', 4)) as x (mesure, article, ordre)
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
        sum(demandes) as demandes,
        sum(connues) as connues,
        sum(refusees) as refusees
    from {{ ref('fait_barrieres_hooks') }}
),

pages_v3 as (
    select coalesce(sum(pages), 0) as n from {{ ref('fait_trajectoire') }}
),

titres as (
    select 'synthese' as cle,
        'Ce que coûtent et livrent mes assistants IA' || chr(160) || ': ' || c.mois_courant_titre as titre,
        'Livrable' || chr(160) || ': un résultat fini. Exigence' || chr(160) || ': une condition écrite d''avance, à prouver. '
            || 'Un agent de revue indépendant valide chaque livrable vérifié.' as sous_titre,
        {{ mention_api() }} as pied
    from c

    union all

    select 'synthese_indice', 'Combien coûte une exigence validée (médiane)',
        'Incertitude ' || {{ pct('r.niveau_intervalle') }}, null
    from r

    union all

    select 'synthese_validation', 'Comment les livrables ont été validés',
        'Min et max' || chr(160) || ': variation normale autour de l''objectif.'
            || coalesce(' Non vérifiés, hors calcul' || chr(160) || ': ' || n.mois || '.', ''),
        'objectif ' || {{ pct('r.cible_sans_arbitrage') }}
    from r cross join non_verifies as n

    union all

    select 'vue',
        case when k.part_jalons is null then 'Pas encore assez de semaines closes pour comparer.'
             else 'Les livrables de projet portent ' || {{ pct('k.part_jalons') }} || ' de la dépense.' end,
        k.semaine_debut || ' à ' || k.semaine_fin || ', face aux ' || c.fenetre_semaines || ' semaines précédentes.'
            || case when k.part_jalons_sans_pages is null then ''
                    else ' Sans les pages du site, livrées sans vérification' || chr(160) || ': '
                         || {{ pct('k.part_jalons_sans_pages') }}
                         || case when k.part_jalons_sans_pages < r.plancher_jalons then ', sous le plancher.' else '.' end end,
        {{ mention_api() }} || ' Semaines closes, numérotées selon le calendrier.'
    from c cross join r cross join kpi as k

    union all

    select 'vue_cumul', 'Consommation cumulée', 'Dépense des semaines closes, par poste.', null

    union all

    select 'vue_trajectoire', 'Trajectoire des livrables',
        'Livrables de projet terminés, dont ' || cast(v.n as bigint) || ' pages du site. Courbe qui s''aplatit' || chr(160)
            || ': des livrables plus chers.',
        null
    from pages_v3 as v

    union all

    select 'vue_cout_jalon', 'Coût par livrable',
        'Médiane sur ' || c.fenetre_semaines || ' semaines glissantes, pages du site exclues ; entre parenthèses, '
            || 'le nombre de livrables.',
        null
    from c

    union all

    select 'consommation',
        case d.n
            when 0 then 'Les échanges avec l''IA ne se sont pas alourdis nettement en ' || c.mois_courant_nom || '.'
            when 1 then {{ majuscule('d.articles[1]') }} || ' a changé en ' || c.mois_courant_nom || '.'
            -- list_aggregate joint tous les articles sauf le dernier par des virgules.
            else {{ majuscule("array_to_string(d.articles[1:d.n - 1], ', ')") }} || ' et ' || d.articles[d.n]
                 || ' ont changé en ' || c.mois_courant_nom || '.'
        end,
        c.mois_courant_titre || chr(160) || ': ' || {{ usd('c.total') }} || '. '
            || c.mois_clos_titre || chr(160) || ': ' || {{ usd('c.total_avant') }} || '.',
        {{ mention_api() }} || ' Une évolution est annoncée par un test statistique.'
    from c cross join derives as d

    union all

    select 'conduite', 'Les échanges avec l''IA deviennent-ils plus lourds' || chr(160) || '?',
        'Requête' || chr(160) || ': un aller-retour avec le modèle. Jeton' || chr(160)
            || ': le morceau de mot qui sert d''unité de facturation.',
        null

    union all

    select 'pareto', 'Où part la dépense · ' || k.semaine_debut || ' à ' || k.semaine_fin, null, null
    from kpi as k

    union all

    select 'pareto_projets', 'Projets',
        'Projets sous pseudonyme ; en orange, l''outillage. Au-delà de ' || {{ pct('r.pareto_repere') }}
            || ' cumulés, les barres sont estompées.', null
    from r

    union all

    select 'pareto_sous_agents', 'Sous-agents',
        {{ pct('a.total_agents / a.total', 1) }} || ' de la dépense. Au-dessus de ' || {{ pct('r.materialite') }}
            || ' du total à eux seuls' || chr(160) || ': ' || coalesce(a.forts, 'aucun') || '.',
        null
    from agents as a cross join r

    union all

    select 'pareto_skills', 'Skills', 'En nombre d''utilisations' || chr(160) || ': leur coût n''est pas mesuré.', null

    union all

    select 'barrieres',
        case when b.connues is null or b.connues = 0 then 'Aucune demande d''accord suivie jusqu''à sa réponse.'
             when b.refusees = 0 then cast(b.demandes as bigint) || ' demandes d''accord, aucun refus connu.'
             else cast(b.demandes as bigint) || ' demandes d''accord, ' || {{ pluriel('cast(b.refusees as bigint)', 'refus', '') }} || '.'
        end,
        'Un garde-fou arrête l''IA avant une action risquée, ou l''oblige à demander mon accord.',
        'Suivi depuis le ' || strftime(m.barrieres_depuis, '%Y-%m-%d') || '. Proposition fondée sur les '
            || r.demandes_sans_refus || ' dernières demandes de chaque garde-fou.'
    from barrieres as b cross join m cross join r

    union all

    select 'barrieres_note', 'Note', 'Une proposition n''est pas une décision' || chr(160) || ': un accord toujours donné peut rester utile.', null

    union all

    select 'detail', 'Projet', 'Ce que ce projet a coûté et livré.', {{ mention_api() }}
)

select * from titres
order by cle
