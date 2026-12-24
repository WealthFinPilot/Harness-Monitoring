-- Issue des jalons acceptés depuis le début, par projet (nom actuel). Une case vide vaut zéro jalon.
with comptes as (
    select
        projet_actuel as projet,
        count(*) as jalons,
        nullif(count(*) filter (where issue = 'premier_coup'), 0) as premier_coup,
        nullif(count(*) filter (where issue = 'apres_correction'), 0) as apres_correction,
        nullif(count(*) filter (where issue = 'tranche'), 0) as tranche,
        nullif(count(*) filter (where issue = 'sans_evaluateur'), 0) as sans_evaluateur
    from {{ ref('fait_contrats') }}
    where issue is not null
    group by projet_actuel
)

select row_number() over (order by jalons desc, projet) as rang, *
from comptes
order by rang
