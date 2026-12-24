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
        sum(refusees) as refusees,
        count(*) filter (where demande and connues > 0 and refusees = 0) as jamais_contredites,
        count(*) filter (where proposition <> '—') as a_noter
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
        'Ce que coûte et livre un assistant IA (Claude Code) sur mes projets personnels. '
            || c.mois_courant_titre || ' est en cours' || chr(160) || ': '
            || case c.decisions_courantes
                   when 0 then 'aucune décision ne s''annonce.'
                   when 1 then '1 décision s''annonce, à trancher une fois le mois clos.'
                   else c.decisions_courantes
                        || ' décisions s''annoncent, à trancher une fois le mois clos.' end as sous_titre,
        {{ mention_api() }} || ' Seule une baisse de l''ordre de ' || {{ pct('r.baisse_detectable') }}
            || ' du coût d''une exigence se détecte' || chr(160)
            || ': un écart plus petit ne prouve pas un gain.' as pied
    from c cross join r

    union all

    -- Le trait est l'intervalle de la médiane publié par le script : une incertitude, pas une
    -- distribution. La phrase le dit, sans quoi il se lit comme l'étendue des coûts.
    select 'synthese_indice', 'Combien coûte une exigence validée' || chr(160) || '?',
        'Point' || chr(160) || ': le livrable médian du mois. Trait' || chr(160)
            || ': la marge d''incertitude à ' || {{ pct('r.niveau_intervalle') }}
            || ' sur cette médiane, pas l''étendue des coûts. Plus le trait est long, moins la mesure est sûre · '
            || coalesce({{ fr('c.indice_n_clos') }}, '0') || ' livrables en ' || c.mois_clos_nom
            || ', ' || coalesce({{ fr('c.indice_n') }}, '0') || ' en ' || c.mois_courant_nom
            || case when c.mention_partiel <> '' then ' (partiel)' else '' end
            || ' · ' || coalesce('changement annoncé en ' || i.mois, 'aucun changement annoncé'),
        null
    from c cross join r cross join indice_change as i

    union all

    -- Lexique de la Synthèse, une définition par ligne (« terme : définition »).
    select 'lexique', 'Les mots du rapport',
        array_to_string([
            'Livrable' || chr(160) || ': un résultat fini, une page, un outil, une analyse, défini avant de commencer.',
            'Exigence' || chr(160) || ': une condition écrite d''avance, à prouver pour valider le livrable.',
            'Du premier coup' || chr(160) || ': validé sans correction par un second agent IA, étranger au travail. '
                || 'Dépenser moins ne doit pas faire baisser ce taux.',
            'Outillage' || chr(160) || ': les règles, contrôles et agents bâtis autour de l''IA, réutilisés par tous les projets.'
        ], chr(10)),
        null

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
             else 'Les livrables de projet portent ' || {{ pct('k.part_jalons') }} || ' de la dépense.' end,
        c.fenetre_semaines || ' semaines closes (' || k.semaine_debut || ' à ' || k.semaine_fin
            || ') face aux ' || c.fenetre_semaines || ' précédentes.'
            || coalesce(' Sans les pages du site, livrées sans vérification, cette part serait de '
                        || case when k.part_jalons_sans_pages is not null
                                then {{ pct('k.part_jalons_sans_pages') }} end
                        || case when k.part_jalons_sans_pages < r.plancher_jalons
                                then ', sous le plancher.' else '.' end, ''),
        {{ mention_api() }} || ' Semaines numérotées selon le calendrier (S' || strftime(cast('{{ var("debut_vues") }}' as date), '%V')
            || ' = semaine ' || strftime(cast('{{ var("debut_vues") }}' as date), '%V') || ' de l''année), closes ; avant S'
            || strftime(cast('{{ var("debut_vues") }}' as date), '%V') || ', hors comparaison.'
    from c cross join r cross join kpi as k

    union all

    select 'vue_cumul', 'Consommation cumulée',
        'Toute la dépense des semaines closes, par poste. Montre l''ampleur, pas le rendement.', null

    union all

    select 'vue_trajectoire', 'Trajectoire des livrables',
        'Livrables de projet terminés depuis S' || strftime(cast('{{ var("debut_vues") }}' as date), '%V')
            || ', dont ' || cast(v.n as bigint) || ' pages du site, selon leur coût cumulé. Si la courbe s''aplatit, '
            || 'chaque livrable coûte plus cher.',
        null
    from pages_v3 as v

    union all

    select 'vue_cout_jalon', 'Coût par livrable',
        'Coût médian d''un livrable de projet sur ' || c.fenetre_semaines
            || ' semaines glissantes ; entre parenthèses, le nombre de livrables. Les pages du site, livrées sans '
            || 'vérification, sont exclues.',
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
        c.mois_clos_titre || ', mois clos' || chr(160) || ': ' || {{ usd('c.total_clos') }} || '. '
            || c.mois_courant_titre || c.mention_partiel || chr(160) || ': ' || {{ usd('c.total') }} || '.',
        {{ mention_api() }} || ' Une évolution est annoncée par un test statistique ; changer de type de projet '
            || 'd''un mois à l''autre peut suffire à la provoquer.'
    from c cross join derives as d

    union all

    select 'conduite', 'Les échanges avec l''IA deviennent-ils plus lourds' || chr(160) || '?',
        'Requête' || chr(160) || ': un aller-retour avec le modèle. Une seule question peut en déclencher des dizaines, et '
            || 'chacune relit la conversation. Jeton' || chr(160) || ': le morceau de mot qui sert d''unité de facturation.',
        null

    union all

    select 'pareto',
        'Où part la dépense, du plus lourd au plus léger · ' || c.fenetre_semaines || ' semaines closes ('
            || f.semaines || ')',
        null, null
    from c cross join fenetre as f

    union all

    select 'pareto_projets', 'Projets',
        'Projets sous pseudonyme. En orange, l''outillage' || chr(160) || ': harness (règles et contrôles de l''IA) et wiki '
            || '(base de connaissances). La ligne cumule les parts ; au-delà de ' || {{ pct('r.pareto_repere') }}
            || ', les barres sont estompées.', null
    from r

    union all

    select 'pareto_sous_agents', 'Sous-agents',
        'Agents secondaires à qui l''IA principale confie une tâche' || chr(160) || ': '
            || {{ pct('a.total_agents / a.total', 1) }} || ' de la dépense. Au-dessus de ' || {{ pct('r.materialite') }}
            || ' du total à eux seuls' || chr(160) || ': ' || coalesce(a.forts, 'aucun') || '.',
        null
    from agents as a cross join r

    union all

    select 'pareto_skills', 'Skills', 'Modes d''emploi que l''IA ouvre pour une tâche précise, en nombre d''utilisations'
        || chr(160) || ': leur coût n''est pas mesuré.', null

    union all

    select 'controle',
        case
            when p.feu is null then 'Pas assez de livrables vérifiés pour juger.'
            when p.feu = 'vert' then 'Validés du premier coup' || chr(160) || ': compatible avec l''objectif de ' || {{ pct('p.cible') }}
            when p.k < p.cible * p.n then 'Validés du premier coup' || chr(160) || ': sous l''objectif de ' || {{ pct('p.cible') }}
            else 'Validés du premier coup' || chr(160) || ': au-dessus de l''objectif de ' || {{ pct('p.cible') }}
        end || case when p.feu is null then ''
                    when p.alerte then ' et sous le seuil d''alerte.'
                    when not p.alerte then ', sans alerte.'
                    else '.' end,
        'Un second agent IA, étranger au travail, vérifie les livrables. '
            || c.mois_courant_titre || ' est ' || case when c.mention_partiel <> '' then 'partiel' else 'clos' end
            || '. Le feu juge l''objectif de l''auteur ; le seuil d''alerte, distinct et plus bas, '
            || case when p.alerte then 'est franchi.'
                    when not p.alerte then 'ne l''est pas.'
                    else 'se juge à partir de ' || p.jalons_premier_passage || ' livrables.' end,
        'Les pages du site, livrées sans vérification, ne figurent pas ici. Projets sous pseudonyme ; harness et wiki sont '
            || 'l''outillage. Un projet renommé est compté sous son nom actuel.'
    from c cross join p

    union all

    select 'barrieres',
        case when b.connues is null or b.connues = 0 then 'Aucune demande d''accord suivie jusqu''à sa réponse.'
             when b.refusees = 0 then cast(b.demandes as bigint) || ' demandes d''accord, aucun refus connu.'
             else cast(b.demandes as bigint) || ' demandes d''accord, ' || {{ pluriel('cast(b.refusees as bigint)', 'refus', '') }} || '.'
        end,
        'Un garde-fou arrête l''IA avant une action risquée, ou l''oblige à demander mon accord. '
        || case when b.jamais_contredites = 0
                then 'Chaque demande a déjà été refusée au moins une fois, ou n''a pas de réponse connue.'
                else {{ pluriel('b.jamais_contredites', 'type') }} || ' de demande n''' || case when b.jamais_contredites > 1 then 'ont' else 'a' end
                     || ' reçu que des accords' || case when b.a_noter = 0 then '.'
                          else chr(160) || '; l''outil propose de noter '
                               || case when b.a_noter = b.jamais_contredites then 'ces actions' else b.a_noter || ' de ces actions' end || ' sans demander.' end end,
        'Suivi depuis le ' || strftime(m.barrieres_depuis, '%Y-%m-%d') || '. La proposition se fonde sur les '
            || r.demandes_sans_refus || ' dernières demandes de chaque garde-fou.'
    from barrieres as b cross join m cross join r

    union all

    select 'barrieres_note', 'Note',
        'Une proposition n''est pas une décision' || chr(160)
            || ': relire avant de publier est une règle que je me suis fixée. Un accord toujours donné n''est pas '
            || 'forcément inutile.',
        null

    union all

    select 'detail', 'Projet', 'Ce que ce projet a coûté et livré. Page ouverte par un clic droit sur un projet, puis « Extraire ».',
        {{ mention_api() }}
)

select * from titres
order by cle
