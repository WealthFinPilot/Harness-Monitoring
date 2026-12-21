-- Une ligne par session. Ajoute ce que tous les marts partagent : l'agent de code (dimension
-- posée pour une comparaison future ; une seule valeur au jalon 1), la semaine ISO, et les coûts
-- convertis en millions d'équivalents tokens d'entrée (l'export les donne en tokens bruts).
-- Coût total = principal + sous-agents : les deux sont disjoints dans le journal du harness.
select
    session,
    'claude-code' as agent_code,
    projet,
    jour,
    -- %G-W%V : année et numéro de semaine ISO (semaine du lundi, la semaine 1 contient le
    -- premier jeudi) ; date_trunc('week') rend ce lundi, qui sert de clé de tri.
    strftime(jour, '%G-W%V') as semaine_iso,
    cast(date_trunc('week', jour) as date) as debut_semaine,
    duree_min,
    -- Minutes de travail de Claude : somme des écarts d'au plus 10 min entre messages du fil
    -- principal (exporteur). Vide si l'export ne l'a pas calculé : jamais lu comme un zéro.
    actif_min,
    prompts,
    appels_api,
    jetons_bruts,
    cast(cout_principal as double) / 1e6 as cout_principal_m,
    cast(cout_sous_agents as double) / 1e6 as cout_sous_agents_m,
    cast(cout_principal + cout_sous_agents as double) / 1e6 as cout_total_m
from {{ source('brut', 'sessions') }}
