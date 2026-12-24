-- Une ligne par hook instrumenté. Pour ceux qui demandent : réponses connues, acceptées, refusées,
-- et la proposition du script le mois en cours (règle R5). Pour les autres : déclenchements, 0
-- affiché « jamais déclenché » (collecte ouverte depuis `journalise_depuis`).
with evenements as (
    select
        hook,
        count(*) as declenchements,
        count(*) filter (where decision = 'demande') as demandes,
        count(*) filter (where reponse = 'acceptée') as acceptees,
        count(*) filter (where reponse = 'refusée') as refusees,
        count(*) filter (where reponse = 'inconnue') as inconnues
    from {{ ref('stg_barrieres') }}
    group by hook
),

propositions as (
    select
        d.action
    from {{ ref('stg_decisions') }} as d
    join {{ ref('dim_maintenant') }} as m on d.mois = m.mois_courant
    where d.regle = 'R5'
)

select
    h.hook,
    coalesce(l.libelle, h.hook) as libelle,
    h.decisions,
    list_contains(string_split(h.decisions, '|'), 'demande') as demande,
    replace(replace(replace(h.decisions, 'bloque', 'action bloquée'), 'signale', 'avertissement'), '|', ', ') as effet,
    coalesce(e.demandes, 0) as demandes,
    coalesce(e.acceptees, 0) + coalesce(e.refusees, 0) as connues,
    coalesce(e.acceptees, 0) as acceptees,
    coalesce(e.refusees, 0) as refusees,
    coalesce(e.inconnues, 0) as inconnues,
    coalesce(e.declenchements, 0) as declenchements,
    case when coalesce(e.declenchements, 0) = 0 then 'jamais déclenché'
         else {{ fr('e.declenchements') }} end as declenchements_texte,
    h.journalise_depuis,
    -- L'action d'une proposition commence par le nom du hook : « confirmer-push : journaliser… ».
    coalesce(
        case when p.action like h.hook || ' : journaliser%' then 'noter sans demander'
             else p.action end,
        '—') as proposition
from {{ ref('stg_hooks') }} as h
left join {{ ref('libelles_hooks') }} as l on l.hook = h.hook
left join evenements as e on e.hook = h.hook
left join propositions as p on starts_with(p.action, h.hook || ' :')
order by demande desc, demandes desc, h.hook
