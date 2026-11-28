-- Dans chaque contrat, les rangs connus vont de 1 à n sans trou : un trou trahirait un passage
-- perdu entre l'export et la base, et fausserait le verdict « premier » ou « dernier ».
select contrat, min(passage) as premier, max(passage) as dernier, count(passage) as rangs
from {{ ref('stg_evaluations') }}
where contrat is not null and passage is not null
group by contrat
having min(passage) <> 1 or max(passage) <> count(passage)
