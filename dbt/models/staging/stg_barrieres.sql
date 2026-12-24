-- Une ligne par déclenchement de hook (bloque, demande, signale), identifié par `evenement` :
-- deux lignes identiques le même jour sont deux déclenchements. `reponse` n'existe que pour une
-- demande (acceptée, refusée, inconnue). `categorie` dit quelle règle a déclenché, pas si le
-- déclenchement était fondé.
select
    evenement,
    jour,
    strftime(jour, '%G-W%V') as semaine_iso,
    hook,
    decision,
    categorie,
    outil,
    agent,
    projet,
    session,
    reponse
from {{ source('brut', 'barrieres') }}
