-- Séries hebdomadaires des mini-courbes de la synthèse et des pages thème : une ligne par série
-- et par semaine ISO, de la première semaine mesurée à la semaine de Maintenant. Une semaine
-- que la mesure ne couvre pas entièrement (début de collecte, semaine de Maintenant) est
-- marquée partielle : le rapport la trace en tirets, jamais comme une semaine pleine.
--
-- Séries : consommation (M), sessions, part des sous-agents dans la consommation, projets
-- nécessaires pour atteindre 80 % de la consommation de la semaine, et demandes de
-- confirmation pour 10 sessions (depuis le début de la collecte des barrières).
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

cadre as (
    -- Bornes de chaque semaine rognées à la mesure : du premier jour mesuré à Maintenant.
    select
        s.lundi,
        strftime(s.lundi, '%G-W%V') as semaine_iso,
        greatest(s.lundi, m.periode_debut) as debut,
        least(cast(s.lundi + interval 6 day as date), m.maintenant) as fin,
        greatest(s.lundi, m.barrieres_depuis) as debut_barrieres,
        s.lundi < m.periode_debut or s.lundi + interval 6 day >= m.maintenant as partielle,
        s.lundi < m.barrieres_depuis or s.lundi + interval 6 day >= m.maintenant as partielle_barrieres,
        s.lundi + interval 6 day >= m.barrieres_depuis as collecte_barrieres
    from semaines as s
    cross join m
),

sessions as (
    select
        c.lundi,
        count(s.session) as sessions,
        coalesce(sum(s.cout_total_m), 0) as conso_m,
        coalesce(sum(s.cout_sous_agents_m), 0) as conso_sous_agents_m
    from cadre as c
    left join {{ ref('fait_cout_sessions') }} as s on s.jour between c.debut and c.fin
    group by c.lundi
),

par_projet as (
    -- Un projet renommé compte pour un seul, sous son nom actuel.
    select c.lundi, d.projet_actuel as projet, sum(s.cout_total_m) as v
    from cadre as c
    inner join {{ ref('fait_cout_sessions') }} as s on s.jour between c.debut and c.fin
    inner join {{ ref('dim_projet') }} as d on d.projet = s.projet
    group by c.lundi, d.projet_actuel
),

projets_80 as (
    -- Même règle que le Pareto : un projet compte s'il faut l'ajouter pour atteindre 80 %.
    select lundi, count(*) filter (where cumul_avant < 0.8) as projets
    from (
        select
            lundi,
            (sum(v) over (partition by lundi order by v desc, projet
                          rows between unbounded preceding and current row) - v)
                / sum(v) over (partition by lundi) as cumul_avant
        from par_projet
    )
    group by lundi
),

barrieres as (
    -- Sessions et demandes comptées depuis le début de la collecte des barrières seulement.
    select
        c.lundi,
        (select count(*) from {{ ref('fait_cout_sessions') }} as s
         where s.jour between c.debut_barrieres and c.fin) as sessions_exposees,
        (select count(*) from {{ ref('fait_barrieres') }} as b
         where b.decision = 'demande' and b.jour between c.debut_barrieres and c.fin) as demandes
    from cadre as c
    where c.collecte_barrieres
)

select c.semaine_iso, c.lundi as debut_semaine, 'consommation' as serie, s.conso_m as valeur, c.partielle
from cadre as c join sessions as s using (lundi)
union all
select c.semaine_iso, c.lundi, 'sessions', s.sessions, c.partielle
from cadre as c join sessions as s using (lundi)
union all
select c.semaine_iso, c.lundi, 'part_sous_agents',
       case when s.conso_m > 0 then s.conso_sous_agents_m / s.conso_m end, c.partielle
from cadre as c join sessions as s using (lundi)
union all
select c.semaine_iso, c.lundi, 'projets_80', coalesce(p.projets, 0), c.partielle
from cadre as c left join projets_80 as p using (lundi)
union all
select c.semaine_iso, c.lundi, 'demandes_pour_10_sessions',
       case when b.sessions_exposees > 0 then 10.0 * b.demandes / b.sessions_exposees end,
       c.partielle_barrieres
from cadre as c join barrieres as b using (lundi)
order by serie, debut_semaine
