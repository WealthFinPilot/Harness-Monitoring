-- Une ligne par déclenchement de hook (bloque, demande, signale), identifié par `evenement`
-- (version 3 de l'export) : deux lignes identiques le même jour sont deux déclenchements, aux
-- identifiants distincts. Projet « ? » et session vide quand le hook n'a pas pu les rattacher.
-- `categorie` dit quelle règle a déclenché, pas si le déclenchement était fondé.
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
    session
from {{ source('brut', 'barrieres') }}
