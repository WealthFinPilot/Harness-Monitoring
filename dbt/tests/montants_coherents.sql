-- Les montants détaillés (sous-agents, efforts du fil principal, modèles par rôle) font le montant
-- de la session, à l'arrondi à 6 décimales près de chaque ligne. Un écart signale un export
-- incohérent. Rend les sessions en écart.
with details as (
    select session, 'sous_agents' as source, usd from {{ ref('stg_sous_agents') }}
    union all
    select session, 'efforts', usd from {{ ref('stg_efforts') }}
    union all
    select session, 'modeles ' || role, usd from {{ ref('stg_modeles') }}
),

sommes as (
    select session, source, sum(usd) as usd, count(*) as lignes from details group by all
),

attendus as (
    select session, 'sous_agents' as source, usd_sous_agents as usd from {{ ref('stg_sessions') }}
    union all
    select session, 'efforts', usd_principal from {{ ref('stg_sessions') }}
    union all
    select session, 'modeles sous-agent', usd_sous_agents from {{ ref('stg_sessions') }}
    union all
    select session, 'modeles interne', usd_interne from {{ ref('stg_sessions') }}
)

select a.session, a.source, a.usd as attendu, s.usd as somme
from attendus as a
left join sommes as s on s.session = a.session and s.source = a.source
where abs(a.usd - coalesce(s.usd, 0)) > 0.000001 * (1 + coalesce(s.lignes, 0))
