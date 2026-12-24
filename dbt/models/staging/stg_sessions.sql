-- Une ligne par session. Ajoute ce que les marts partagent : l'agent de code (dimension posée pour
-- une comparaison future ; une seule valeur), le mois, la semaine ISO et le montant total.
-- Montants en dollars, équivalents au tarif de l'API, en décimal exact : les trois parts (fil
-- principal, sous-agents, appels internes) sont disjointes.
select
    session,
    'claude-code' as agent_code,
    projet,
    jour,
    strftime(jour, '%Y-%m') as mois,
    -- %G-W%V : année et numéro de semaine ISO (semaine du lundi, la semaine 1 contient le
    -- premier jeudi) ; date_trunc('week') rend ce lundi, qui sert de clé de tri.
    strftime(jour, '%G-W%V') as semaine_iso,
    cast(date_trunc('week', jour) as date) as debut_semaine,
    duree_min,
    -- Minutes de travail de Claude : vide si l'export ne l'a pas calculé, jamais lu comme zéro.
    actif_min,
    prompts,
    appels_api,
    jetons_bruts,
    nature,
    usd_principal,
    usd_sous_agents,
    usd_interne,
    usd_principal + usd_sous_agents + usd_interne as usd_total,
    interventions,
    -- Conduite : appels du fil principal mesurés, somme de leur contexte, préfixe du premier.
    appels_conduite,
    contexte_somme,
    prefixe
from {{ source('brut', 'sessions') }}
