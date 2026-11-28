-- Une ligne par déclenchement de hook (bloque, demande, signale). Pas de clé naturelle : deux
-- lignes identiques le même jour sont deux déclenchements. Projet « ? » et session vide quand le
-- hook n'a pas pu les rattacher. Hors des marts du jalon 1 (page barrières plus tard).
select
    jour,
    strftime(jour, '%G-W%V') as semaine_iso,
    hook,
    decision,
    outil,
    agent,
    projet,
    session
from {{ source('brut', 'barrieres') }}
