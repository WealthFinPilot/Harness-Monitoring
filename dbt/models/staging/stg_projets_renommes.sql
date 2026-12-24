-- Projets renommés, déduits des contrats. Un projet est l'ancien nom d'un autre si TOUS ses
-- contrats sont « introuvable » et que leurs successeurs appartiennent TOUS à un même autre
-- projet. Un seul contrat qui échappe à la règle suffit à l'écarter : mieux vaut un renommage
-- manqué que deux projets additionnés à tort. Jamais vers un projet d'outillage : son coût se lit
-- à part, et un projet qui y serait fondu changerait la part de l'outillage.
-- Une ligne par ancien nom ; les pseudonymes eux-mêmes ne sont jamais réécrits.
-- Limite : un projet renommé sans avoir de contrat n'est pas détecté.
select
    c.projet,
    min(s.projet) as projet_actuel
from {{ ref('stg_contrats') }} as c
-- Jointure externe : un successeur vide ou inconnu garde sa ligne, avec s.projet à null, et fait
-- donc échouer le bool_and ci-dessous au lieu de disparaître du décompte.
left join {{ ref('stg_contrats') }} as s on s.contrat = c.successeur
group by c.projet
having
    bool_and(c.statut = 'introuvable' and s.projet is not null and s.projet <> c.projet)
    and count(distinct s.projet) = 1
    and min(s.projet) not in ('{{ var("projets_outillage") | join("', '") }}')
