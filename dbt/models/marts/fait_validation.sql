-- Comment les livrables ont été validés, une ligne par mois de clôture (pages du site exclues).
-- Le taux suivi : livrables validés par l'agent de revue, du premier coup ou après correction,
-- sans arbitrage de l'auteur, parmi les livrables vérifiés. Ceux clos sans vérification sont
-- comptés à part, jamais dans le taux.
--
-- `mini` et `maxi` : nombre de validations sans arbitrage compatible avec l'objectif à cet
-- effectif (loi binomiale exacte), comme les limites d'une carte de contrôle. Peu de livrables
-- donnent des bornes larges.
with comptes as (
    select
        mois_clos as mois,
        count(*) filter (where issue = 'premier_coup') as premier_coup,
        count(*) filter (where issue = 'apres_correction') as apres_correction,
        count(*) filter (where issue = 'tranche') as tranche,
        count(*) filter (where issue = 'sans_evaluateur') as sans_verification
    from {{ ref('fait_contrats') }}
    where issue is not null
    group by mois_clos
),

mesure as (
    select
        *,
        premier_coup + apres_correction as k,
        premier_coup + apres_correction + tranche as n
    from comptes
),

jugee as (
    select
        x.*,
        r.cible_sans_arbitrage as cible,
        {{ feu_bilateral('x.k', 'x.n', 'r.cible_sans_arbitrage', 'r.alerte_orange', 'r.alerte_rouge') }} as feu,
        -- Tous les résultats possibles, de 0 à n, dont aucune des deux queues n'est improbable.
        list_filter(range(0, x.n + 1), lambda i:
            {{ binomiale_inf('i', 'x.n', 'r.cible_sans_arbitrage') }} >= r.alerte_orange
            and {{ binomiale_sup('i', 'x.n', 'r.cible_sans_arbitrage') }} >= r.alerte_orange) as attendus
    from mesure as x
    cross join {{ ref('dim_regles') }} as r
)

select
    mois,
    {{ majuscule(nom_mois('mois')) }} as mois_libelle,
    premier_coup,
    apres_correction,
    tranche,
    sans_verification,
    k,
    n,
    k / nullif(n, 0) as taux,
    cible,
    list_min(attendus) as mini,
    list_max(attendus) as maxi,
    list_min(attendus) / nullif(n, 0) as taux_mini,
    list_max(attendus) / nullif(n, 0) as taux_maxi,
    feu
from jugee
order by mois
