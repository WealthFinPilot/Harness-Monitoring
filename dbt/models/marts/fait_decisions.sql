-- Décisions de decisions.csv. La Synthèse affiche celles du dernier mois clos s'il y en a, sinon
-- celles du mois en cours (partiel). Une ligne de ce fichier est une proposition : « proposée »
-- n'est écrit que pour elle.
with compte as (
    select count(*) filter (where d.mois = m.mois_clos) as closes
    from {{ ref('stg_decisions') }} as d
    cross join {{ ref('dim_maintenant') }} as m
)

select
    d.mois,
    d.rang,
    d.regle,
    d.action,
    d.preuve,
    d.effet,
    d.regle || ' · proposée, contrôle à la revue du ' || strftime(d.controle, '%Y-%m-%d') as entete,
    d.rang || '. ' || d.action as titre,
    'Preuve' || chr(160) || ': ' || d.preuve as texte_preuve,
    'Attendu' || chr(160) || ': ' || d.effet as texte_effet,
    d.mois = case when c.closes > 0 then m.mois_clos else m.mois_courant end as affichee
from {{ ref('stg_decisions') }} as d
cross join {{ ref('dim_maintenant') }} as m
cross join compte as c
order by d.mois, d.rang
