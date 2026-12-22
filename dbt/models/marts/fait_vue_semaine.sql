-- Vue d'ensemble, par semaine ISO : consommation, cumul depuis le premier jour mesuré, pages créées
-- dans la base de connaissances et consultations (lancements du bibliothécaire). Depuis le jalon 6,
-- ce que la consommation livre : jalons acceptés, coût par jalon et intensité (M par heure active).
--
-- Jalon accepté : contrat au statut « accepté », compté dans la semaine de `clos`. Projet attribué :
-- projet (nom actuel, dim_projet) qui a au moins un jalon accepté sur toute la période ; le coût
-- par jalon ne divise que la consommation des projets attribués. Les deux ratios sont NULL pour la
-- semaine de Maintenant (incomplète) et quand leur dénominateur vaut zéro : jamais un zéro.
--
-- Rattachement au jour : `genere_le` est un jour local, les jours des CSV sont en UTC. Une session
-- lancée le soir de l'export peut donc porter le lendemain de Maintenant. Elle a bien eu lieu avant
-- l'arrêt des données : elle compte dans la semaine de Maintenant (least), sans quoi le cumul de la
-- dernière semaine serait plus petit que le total.
with m as (
    select * from {{ ref('dim_maintenant') }}
),

semaines as (
    select
        cast(unnest(generate_series(cast(date_trunc('week', m.periode_debut) as date),
                                    cast(date_trunc('week', m.maintenant) as date),
                                    interval 7 day)) as date) as lundi
    from m
),

projets_attribues as (
    select distinct d.projet
    from {{ ref('dim_projet') }} as d
    where d.projet_actuel in (
        select d2.projet_actuel
        from {{ ref('stg_contrats') }} as c
        inner join {{ ref('dim_projet') }} as d2 on d2.projet = c.projet
        where c.statut = 'accepté'
    )
),

conso as (
    -- Sessions de stg_sessions (actif_min n'est pas dans fait_cout_sessions) ; mêmes coûts.
    -- L'intensité ne retient que les sessions dont actif_min est connu, au numérateur comme au
    -- dénominateur : une session sans temps actif ne gonfle pas le ratio.
    select date_trunc('week', least(s.jour, m.maintenant)) as lundi, sum(s.cout_total_m) as conso_m,
           count(*) as sessions,
           sum(case when a.projet is not null then s.cout_total_m else 0 end) as conso_attribuee_m,
           sum(case when s.actif_min is not null then s.cout_total_m end) as conso_avec_actif_m,
           sum(s.actif_min) / 60.0 as heures_actives
    from {{ ref('stg_sessions') }} as s
    cross join m
    left join projets_attribues as a on a.projet = s.projet
    group by 1
),

jalons as (
    -- Bornée à la grille : un contrat clos avant le début de la mesure compte dans la première
    -- semaine, un jour UTC postérieur à Maintenant dans la semaine de Maintenant.
    select date_trunc('week', least(greatest(c.clos, m.periode_debut), m.maintenant)) as lundi,
           count(*) as jalons
    from {{ ref('stg_contrats') }} as c cross join m
    where c.statut = 'accepté' and c.clos is not null
    group by 1
),

pages as (
    select date_trunc('week', least(c.jour, m.maintenant)) as lundi, sum(c.notes) as pages
    from {{ ref('stg_connaissances') }} as c cross join m
    group by 1
),

consultations as (
    select date_trunc('week', least(a.jour, m.maintenant)) as lundi, sum(a.lancements) as consultations
    from {{ ref('fait_cout_sous_agents') }} as a cross join m
    where a.type_sous_agent = 'bibliothecaire'
    group by 1
),

grille as (
select
    strftime(s.lundi, '%G-W%V') as semaine_iso,
    s.lundi as debut_semaine,
    'S' || strftime(s.lundi, '%V') as semaine_courte,
    -- Libellé du graphique de rendement : la semaine de Maintenant y est dite « en cours ».
    'S' || strftime(s.lundi, '%V') || case when s.lundi = date_trunc('week', m.maintenant) then ' en cours' else '' end
        as semaine_affichee,
    s.lundi = date_trunc('week', m.maintenant) as en_cours,
    s.lundi < m.periode_debut or s.lundi + interval 6 day >= m.maintenant as partielle,
    coalesce(k.sessions, 0) as sessions,
    coalesce(k.conso_m, 0) as conso_m,
    sum(coalesce(k.conso_m, 0)) over (order by s.lundi) as cumul_m,
    -- Avant la première page (ou la première consultation), la base n'existait pas : NULL, pas zéro.
    -- Source non lue à l'export (notes NULL) : NULL partout.
    case when e.notes is not null and s.lundi >= (select min(lundi) from pages)
         then cast(coalesce(p.pages, 0) as bigint) end as pages_creees,
    case when s.lundi >= (select min(lundi) from consultations)
         then cast(coalesce(b.consultations, 0) as bigint) end as consultations,
    cast(coalesce(j.jalons, 0) as bigint) as jalons_acceptes,
    cast(sum(coalesce(j.jalons, 0)) over (order by s.lundi) as bigint) as jalons_cumul,
    coalesce(k.conso_attribuee_m, 0) as conso_attribuee_m,
    sum(coalesce(k.conso_attribuee_m, 0)) over (order by s.lundi) as cumul_attribue_m,
    k.conso_avec_actif_m,
    k.heures_actives
from semaines as s
cross join m
cross join {{ ref('stg_export') }} as e
left join conso as k on k.lundi = s.lundi
left join pages as p on p.lundi = s.lundi
left join consultations as b on b.lundi = s.lundi
left join jalons as j on j.lundi = s.lundi
)

select
    *,
    case when not en_cours then conso_attribuee_m / nullif(jalons_acceptes, 0) end as cout_par_jalon_m,
    case when not en_cours then cumul_attribue_m / nullif(jalons_cumul, 0) end as cout_par_jalon_cumul_m,
    case when not en_cours then conso_avec_actif_m / nullif(heures_actives, 0) end as intensite_m_par_h,
    -- Vue Croissance : part du total de la période déjà atteinte à la fin de chaque semaine, pour
    -- la consommation et pour les jalons, sur une même échelle de 0 à 1. Semaine en cours comprise
    -- (elle porte le total) ; NULL si le total vaut zéro.
    cumul_m / nullif(sum(conso_m) over (), 0) as part_conso_cumulee,
    jalons_cumul / nullif(sum(jalons_acceptes) over (), 0) as part_jalons_cumulee
from grille
order by debut_semaine
