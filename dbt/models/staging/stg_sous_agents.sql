-- Une ligne par session et type de sous-agent ; montant en dollars (équivalent API).
select
    session,
    type as type_sous_agent,
    lancements,
    usd,
    appels_api,
    jetons_bruts,
    relances
from {{ source('brut', 'sous_agents') }}
