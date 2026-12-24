-- Décisions de decisions.csv. La Synthèse affiche celles du dernier mois clos s'il y en a, sinon
-- celles du mois en cours (partiel). Une ligne de ce fichier est une proposition : « proposée »
-- n'est écrit que pour elle. Les colonnes de l'export restent brutes ; titre et textes y posent le
-- vocabulaire du rapport (macro vocabulaire) et une phrase « en clair » par règle (seed).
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
    'Décision proposée (règle ' || d.regle || ') · effet à vérifier le ' || strftime(d.controle, '%Y-%m-%d') as entete,
    d.rang || '. ' || {{ vocabulaire("coalesce(h.libelle || substr(d.action, length(h.hook) + 1), d.action)") }} as titre,
    x.en_clair,
    'Preuve' || chr(160) || ': ' || {{ vocabulaire('d.preuve') }} as texte_preuve,
    'Attendu' || chr(160) || ': ' || {{ vocabulaire('d.effet') }} as texte_effet,
    d.mois = case when c.closes > 0 then m.mois_clos else m.mois_courant end as affichee
from {{ ref('stg_decisions') }} as d
cross join {{ ref('dim_maintenant') }} as m
cross join compte as c
left join {{ ref('libelles_regles') }} as x on x.regle = d.regle
-- L'action qui vise un garde-fou commence par le nom du hook : « confirmer-push : … ».
left join {{ ref('libelles_hooks') }} as h on starts_with(d.action, h.hook || ' :')
order by d.mois, d.rang
