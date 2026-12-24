-- Chaque rattachement session → contrat, avec le montant et les interventions qui reviennent au
-- contrat (part × total de la session). Base du coût et des gestes par jalon.
select
    l.session,
    l.contrat,
    l.part,
    s.projet as projet_session,
    s.jour,
    s.mois,
    s.semaine_iso,
    s.debut_semaine,
    cast(s.usd_total as double) * l.part as usd,
    s.interventions * l.part as interventions
from {{ ref('stg_sessions_contrats') }} as l
join {{ ref('stg_sessions') }} as s using (session)
