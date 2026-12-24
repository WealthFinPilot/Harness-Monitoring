-- Issue des jalons acceptés (pages exclues), par mois de clôture : une ligne par mois et issue
-- présente. Les passages faits sous un ancien nom de projet comptent pour le contrat repris.
with issues (issue, issue_libelle, ordre_issue) as (
    values ('premier_coup', 'Du premier coup', 1),
           ('apres_correction', 'Après correction', 2),
           ('tranche', 'Tranché par l''auteur', 3),
           ('sans_evaluateur', 'Sans vérification', 4)
),

-- « partiel » se lit dans l'export, comme partout ailleurs ; un mois absent de la revue l'est aussi.
partiels as (
    select mois, bool_or(partiel) as partiel from {{ ref('stg_revues') }} group by mois
)

select
    c.mois_clos as mois,
    {{ majuscule(nom_mois('c.mois_clos')) }} || case when coalesce(p.partiel, true) then ' (partiel)' else '' end
        as mois_libelle,
    i.issue,
    i.issue_libelle,
    i.ordre_issue,
    count(*) as jalons
from {{ ref('fait_contrats') }} as c
join issues as i on i.issue = c.issue
left join partiels as p on p.mois = c.mois_clos
group by all
order by mois, ordre_issue
