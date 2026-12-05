-- Cas de référence des feux (seed cas_feux) passés par les MÊMES macros que le mart de synthèse.
-- Le test cas_feux_conformes compare le feu obtenu au feu attendu ; tests/test_feux.py compare
-- les probabilités à un calcul Python exact (math.comb), à 1e−9 près. Table de vérification :
-- jamais écrite en Parquet, jamais lue par le rapport.
with constantes as (
    select
        max(case when cle = 'alerte_orange' then valeur end) as orange,
        max(case when cle = 'alerte_rouge' then valeur end) as rouge
    from {{ ref('reglage_feux') }}
),

probabilites as (
    select
        c.*,
        case
            when c.loi = 'binomiale' and c.sens = 'bilateral'
                then least({{ binomiale_inf('c.x', 'c.n', 'c.cible') }},
                           {{ binomiale_sup('c.x', 'c.n', 'c.cible') }})
            when c.loi = 'binomiale' and c.sens = 'inferieur'
                then {{ binomiale_inf('c.x', 'c.n', 'c.cible') }}
            when c.loi = 'poisson' and c.sens = 'superieur'
                then {{ poisson_sup('c.x', 'c.cible') }}
        end as probabilite
    from {{ ref('cas_feux') }} as c
)

select
    p.cas,
    p.loi,
    p.sens,
    p.x,
    p.n,
    p.cible,
    p.probabilite,
    case
        when p.loi = 'ratio' then {{ feu_ratio('p.x', 'p.n', 'p.cible') }}
        else {{ feu_probabilite('p.probabilite', 'k.orange', 'k.rouge') }}
    end as feu,
    p.feu_attendu
from probabilites as p
cross join constantes as k
order by p.cas
