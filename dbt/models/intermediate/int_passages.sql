-- Passages de l'évaluateur rattachés au contrat actuel : ceux faits sous l'ancien nom d'un projet
-- renommé comptent pour le contrat qui l'a repris (`successeur`). `nom_actuel` sert au tri : les
-- passages sous l'ancien nom précèdent les autres. Un passage sans verdict ne dit rien.
select
    coalesce(c.successeur, e.contrat) as contrat,
    c.successeur is null as nom_actuel,
    e.jour,
    e.passage,
    e.verdict
from {{ ref('stg_evaluations') }} as e
join {{ ref('stg_contrats') }} as c on c.contrat = e.contrat
where e.verdict is not null
