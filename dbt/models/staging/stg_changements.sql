-- Une ligne par objet du harness changé par un commit (export v4). `jour` est celui du commit, en
-- UTC : l'installation suit ou précède de peu. `identifiant` est NULL quand l'exporteur l'a retiré
-- parce qu'il contenait un nom de projet réel : le changement existe, son nom n'est pas publié.
select
    changement,
    jour,
    objet,
    identifiant,
    nature,
    decision
from {{ source('brut', 'changements') }}
