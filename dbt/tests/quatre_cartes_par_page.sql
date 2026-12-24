-- Synthèse, Vue d'ensemble et Contrôle portent chacune quatre cartes remplies.
with pages (page) as (values ('synthese'), ('vue'), ('controle'))
select p.page, count(c.rang) as cartes
from pages as p
left join {{ ref('fait_cartes') }} as c
    on c.page = p.page and c.titre is not null and c.valeur is not null and c.badge is not null
group by p.page
having count(c.rang) <> 4
