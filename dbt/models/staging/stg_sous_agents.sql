-- Une ligne par session et type de sous-agent ; coût en millions d'équivalents tokens d'entrée.
select
    session,
    type as type_sous_agent,
    lancements,
    cast(cout as double) / 1e6 as cout_m,
    appels_api,
    jetons_bruts
from {{ source('brut', 'sous_agents') }}
