-- Un passage de l'évaluateur par ligne, pour le décompte des passages, leur coût et leur
-- répartition par projet. Le projet est celui du contrat (jointure sur `contrat`), jamais celui
-- de la session : une évaluation peut être lancée depuis la session d'un autre projet. Un
-- passage sans contrat nommé garde un projet NULL, compté et non rattaché.
select
    e.session,
    e.contrat,
    c.projet,
    e.passage,
    e.verdict,
    e.cout_m,
    e.jour
from {{ ref('stg_evaluations') }} as e
left join {{ ref('stg_contrats') }} as c using (contrat)
-- Tri explicite : le Parquet est versionné ; sans ordre fixé, chaque exécution
-- réécrirait un fichier au contenu identique mais aux octets différents.
order by e.contrat nulls last, e.passage nulls last, e.session, e.jour, e.verdict, e.cout_m
