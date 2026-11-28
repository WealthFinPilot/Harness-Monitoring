-- Fait principal du coût : une ligne par session, coût principal, sous-agents et total en
-- millions d'équivalents tokens d'entrée. Alimente le Pareto par projet, la décomposition
-- principal / sous-agents et la tendance par semaine ISO de la page 1.
select
    session,
    agent_code,
    projet,
    jour,
    cout_principal_m,
    cout_sous_agents_m,
    cout_total_m,
    prompts,
    duree_min
from {{ ref('stg_sessions') }}
