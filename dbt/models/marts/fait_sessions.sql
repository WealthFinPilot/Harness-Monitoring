-- Une ligne par session, montants en dollars. `hors_jalon` : aucune session_contrat. `est_outillage`
-- suit le projet de la SESSION : c'est lui qui décide du poste, comme dans la page du harness.
with effort_fort as (
    select session, sum(usd) as usd
    from {{ ref('stg_efforts') }}
    where effort in ('xhigh', 'max')
    group by session
),

rattachees as (
    select distinct session from {{ ref('stg_sessions_contrats') }}
)

select
    s.session,
    s.agent_code,
    s.projet,
    p.projet_actuel,
    p.est_outillage,
    s.jour,
    s.mois,
    s.semaine_iso,
    s.debut_semaine,
    cast(s.usd_principal as double) as usd_principal,
    cast(s.usd_sous_agents as double) as usd_sous_agents,
    cast(s.usd_interne as double) as usd_interne,
    cast(s.usd_total as double) as usd_total,
    s.interventions,
    s.appels_conduite,
    s.contexte_somme,
    s.prefixe,
    coalesce(cast(e.usd as double), 0) as usd_effort_fort,
    r.session is null as hors_jalon
from {{ ref('stg_sessions') }} as s
join {{ ref('dim_projet') }} as p on p.projet = s.projet
left join effort_fort as e on e.session = s.session
left join rattachees as r on r.session = s.session
order by s.jour, s.session
